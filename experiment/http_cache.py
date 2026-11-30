"""Bounded JSON API client for the public evidence subset."""

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests


def write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


class RetrievalError(Exception):
    pass


class JsonCache:
    max_requests = 65
    interval_seconds = 0.4

    def __init__(self, root, *, offline):
        self.root = root
        self.offline = offline
        self.log = root / "data/provenance/public_requests.jsonl"
        history = self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []
        self.history = [json.loads(line) for line in history]
        self.network_calls = 0
        self.cache_hits = 0
        self.next_request_at = 0
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json", "User-Agent": "INCB-course-evidence-subset/1.0"})

    def record(self, base, **detail):
        entry = {**base, **detail}
        self.log.parent.mkdir(parents=True, exist_ok=True)
        with self.log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.history.append(entry)

    def get(self, source, label, url, *, params=None, body=None):
        method = "POST" if body is not None else "GET"
        spec = {"source": source, "label": label, "method": method, "url": url, "params": params, "body": body}
        request_id = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
        relative = f"data/raw/public/{source}/{label}-{request_id}.json"
        path = self.root / relative
        if path.exists():
            raw = path.read_bytes()
            original = next((item for item in reversed(self.history) if item.get("raw_path") == relative), None)
            if original is None or original["sha256"] != hashlib.sha256(raw).hexdigest():
                raise RetrievalError(f"Cache integrity check failed for {relative}")
            self.cache_hits += 1
            return json.loads(raw), request_id, relative
        if self.offline:
            raise RetrievalError(f"Missing cached response for {source}/{label} ({request_id})")

        for attempt in (1, 2):
            if len(self.history) >= self.max_requests:
                raise RetrievalError(f"Request budget ({self.max_requests}) reached")
            time.sleep(max(0, self.next_request_at - time.monotonic()))
            self.next_request_at = time.monotonic() + self.interval_seconds
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            log_entry = {**spec, "request_id": request_id, "attempt": attempt, "started_at_utc": stamp}
            self.network_calls += 1
            try:
                response = self.session.request(method, url, params=params, json=body, timeout=25, allow_redirects=False)
            except requests.RequestException as exc:
                detail = f"{type(exc).__name__}: {exc}"
                self.record(log_entry, outcome="transport_error", error=detail[:400])
                if attempt == 1:
                    self.next_request_at = max(self.next_request_at, time.monotonic() + 1)
                    continue
                raise RetrievalError(f"{source}/{label}: {detail[:400]}") from exc

            headers = {key.lower(): val for key, val in response.headers.items() if key.lower() in {
                "content-type", "date", "x-uniprot-release", "x-uniprot-release-date", "x-total-results", "retry-after"
            }}
            info = {"status_code": response.status_code, "response_headers": headers}
            try:
                payload = response.json()
            except ValueError:
                payload = None
            if response.ok and isinstance(payload, (list, dict)) and response.status_code < 300:
                raw = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
                write_text(path, raw)
                self.record(log_entry, **info, outcome="json", raw_path=relative,
                            sha256=hashlib.sha256(raw.encode()).hexdigest())
                return payload, request_id, relative

            error = json.dumps(payload, ensure_ascii=False)[:500] if payload is not None else "Non-JSON response body"
            self.record(log_entry, **info, outcome="http_or_format_error", error=error)
            if attempt == 1 and response.status_code in {408, 425, 429, 500, 502, 503, 504}:
                retry = headers.get("retry-after", "1")
                delay = int(retry) if retry.isdecimal() else 1
                if delay <= 25:
                    self.next_request_at = max(self.next_request_at, time.monotonic() + delay)
                    continue
            raise RetrievalError(f"{source}/{label}: HTTP {response.status_code}, {error}")
