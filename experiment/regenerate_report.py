"""Build a new Solar Pro4 report from a clean copy of the public data and code."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
OPENCODE_VERSION = "2.1.0"
PDF_PREFLIGHT_TEXT = "Report PDF preflight text"
PUBLIC_CODE = (
    "requirements.txt", "opencode.json",
    "experiment/analyze.py", "experiment/verify.py", "experiment/run.py", "experiment/regenerate_report.py",
    "experiment/visualization_v2/run.py", "experiment/visualization_v2/build_lineage.py",
    "experiment/visualization_v2/build_sensitivity.py", "experiment/render_report.py",
    "experiment/export_report_pdf.ps1", "experiment/verify_report.py",
    "skill/SKILL.md", "skill/report_brief.md", "skill/visualization_revision_brief.md",
    "skill/compose_report.py", "skill/compose_report_v5.py", "skill/compose_report_v6.py",
    "skill/compose_report_v7.py",
    "skill/fresh_review_contract.json",
    "skill/prepare_solar_input.py", "skill/build_report_digest.py",
    "skill/run_solar_report.py", "skill/solar_request.md",
)
PUBLIC_DATA = (
    ("data/curated", ("*.csv",)),
    ("data/processed", ("*.csv",)),
    ("data/provenance", ("*.csv", "*.json", "*.jsonl")),
    ("data/raw/public", ("**/*.json",)),
)
NETWORK_GUARD = """from socket import socket, AF_INET, AF_INET6

def deny_inet(original):
    def guarded(sock, address):
        if sock.family in (AF_INET, AF_INET6):
            raise RuntimeError("INET connection blocked during local processing")
        return original(sock, address)
    return guarded

socket.connect = deny_inet(socket.connect)
socket.connect_ex = deny_inet(socket.connect_ex)
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def copy_inputs(source, project):
    """Copy a fixed source list. Generated outputs and historical report prose are absent."""
    rels = {Path(name) for name in PUBLIC_CODE}
    for folder, patterns in PUBLIC_DATA:
        folder_path = source / folder
        paths = {p for pattern in patterns for p in folder_path.glob(pattern)}
        if not paths:
            raise ValueError(f"No frozen input files found in {folder}.")
        rels.update(p.relative_to(source) for p in paths)
    input_hashes = {}
    project.mkdir()
    for rel in sorted(rels):
        path = source / rel
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or redirected public input: {rel.as_posix()}")
        target = project / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        input_hashes[rel.as_posix()] = sha(target)
    (project / "report").mkdir()
    return input_hashes


def run_step(label, args, cwd, env, logs, timeout):
    print(f"Running {label}", flush=True)
    start = time.monotonic()
    stdout = logs / f"{label}.stdout.txt"
    stderr = logs / f"{label}.stderr.txt"
    timed_out = False
    with stdout.open("wb") as out, stderr.open("wb") as err:
        with subprocess.Popen(args, cwd=cwd, env=env, stdout=out, stderr=err) as process:
            while True:
                elapsed = time.monotonic() - start
                if elapsed >= timeout:
                    timed_out = True
                    process.kill()
                    code = process.wait(timeout=10)
                    break
                try:
                    code = process.wait(timeout=min(15, timeout - elapsed))
                    break
                except subprocess.TimeoutExpired:
                    print(f"{label} still running ({round(time.monotonic() - start)} s)", flush=True)
    print(f"{label} exited {code}", flush=True)
    return {
        "name": label, "exit_code": code, "timed_out": timed_out,
        "seconds": round(time.monotonic() - start, 1),
        "stdout": f"logs/{stdout.name}", "stderr": f"logs/{stderr.name}",
    }


def positive_timeout(value):
    parsed = int(value)
    if not 30 <= parsed <= 1800:
        raise argparse.ArgumentTypeError("timeout must be 30 to 1800 seconds")
    return parsed


def safe_output_parent(source, candidate):
    candidate = candidate.resolve()
    if candidate.is_relative_to(source) or candidate.is_relative_to(ROOT):
        raise ValueError("Use a work root outside the source repository.")
    for ancestor in (candidate, *candidate.parents):
        if any((ancestor / part).exists() for part in (".git", "opencode.json", "opencode.jsonc", ".opencode", "AGENTS.md")):
            raise ValueError("The work root has an ancestor repository or project instructions. Select a neutral work root.")
    return candidate


def recorded_path(project, value):
    if not value or not isinstance(value, str) or value.startswith("data:"):
        return None
    if value.startswith("file:"):
        value = unquote(urlsplit(value).path)
        if os.name == "nt" and re.match(r"^/[a-zA-Z]:/", value):
            value = value[1:]
    path = Path(value)
    if not path.is_absolute():
        path = project / path
    path = path.resolve()
    if not path.is_relative_to(project):
        raise ValueError("OpenCode attachment or read path is outside the clean project.")
    return path.relative_to(project).as_posix()


def run_state(work):
    path = work / "opencode_data/opencode/opencode.db"
    if not path.is_file():
        return {"database_created": False, "pass": False}
    if path.resolve() != path or not path.is_relative_to(work):
        raise ValueError("OpenCode database is outside the fresh work directory.")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        credentials = db.execute("SELECT COUNT(*) FROM credential").fetchone()[0]
        sessions = db.execute("SELECT COUNT(*) FROM session_v2").fetchone()[0]
    return {
        "database_created": True, "database_in_fresh_work_directory": path.relative_to(work).as_posix(),
        "read_only_counts": True, "credential_rows": credentials, "session_rows": sessions,
        "pass": credentials == 0 and sessions == 1,
    }


def output_gate(project, model_started):
    generation = read_json(project / "report/generation_manifest.json")
    private_export = (project / generation["private_run_directory"] / "session_export.json").resolve()
    if not private_export.is_relative_to(project / "report/private"):
        raise ValueError("OpenCode session export is outside the new run's report directory.")
    if sha(private_export) != generation.get("private_export_sha256"):
        raise ValueError("OpenCode session export differs from the recorded generation.")
    session = read_json(private_export)
    messages = session["messages"]
    callers = [item for item in messages if (item.get("type") or item.get("role")) == "user"]
    if len(callers) != 1:
        raise ValueError("Expected exactly one user message in the new standalone session.")
    actual_model = generation.get("response_models") or []
    if (generation.get("finish") != "stop" or not actual_model
            or any(m.get("providerID") != "upstage" or m.get("id") != "solar-pro4" for m in actual_model)):
        raise ValueError("A finished Solar Pro4 report is required.")
    if sha(project / "report/solar_report.json") != generation.get("output_sha256"):
        raise ValueError("Composed report bytes differ from the recorded output.")
    for key in ("revision_sha256", "visualization_revision_sha256", "correction_sha256"):
        if generation.get(key):
            raise ValueError("An earlier manuscript is recorded in this fresh generation.")
    assistants = [msg for msg in messages if (msg.get("type") or msg.get("role")) == "assistant"]
    if not assistants or assistants[-1].get("finish") != "stop":
        raise ValueError("The exported standalone session has no complete assistant response.")
    if [msg.get("model") for msg in assistants] != actual_model:
        raise ValueError("Recorded model attribution differs from the exported session.")
    response = "".join(part["text"] for part in assistants[-1].get("content", [])
                       if part.get("type") == "text").encode("utf-8")
    raw_source = project / "report/solar_content.json"
    if (not response or raw_source.read_bytes() != response
            or sha(raw_source) != generation.get("fresh_content_sha256")
            or (private_export.parent / "solar_response.txt").read_bytes() != response):
        raise ValueError("Saved Solar content is not byte-identical to the exported assistant response.")
    sys.path.insert(0, str(ROOT / "skill"))
    original_bytecode_setting = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        from compose_report_v7 import FRESH_SCHEMA_VERSION, composition_matches
    finally:
        sys.dont_write_bytecode = original_bytecode_setting
        sys.path.pop(0)
    if read_json(raw_source).get("schema_version") != FRESH_SCHEMA_VERSION:
        raise ValueError("The report response does not use the current fresh composition schema.")
    if not composition_matches(project, generation):
        raise ValueError("The composition wrapper or its frozen dependency differs from the recorded generation.")
    step_finishes = []
    for line in (private_export.parent / "events.jsonl").read_text(encoding="utf-8-sig").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "step_finish":
            part = event.get("part", {})
            step_finishes.append({"disposition": part.get("reason"), "tokens": part.get("tokens")})
    # Keep only attachment identities and tool names in the public-facing summary.
    user_parts = callers[0].get("content", []) + callers[0].get("files", [])
    expected_paths = ["report/solar_evidence_digest.json", "skill/solar_request.md"]
    attachment_paths = []
    inline_paths = []
    user_text = callers[0].get("text", "")
    inline_names = re.findall(r'^<file name="([^"]+)">\r?\n', user_text, re.MULTILINE)
    if any(name not in {Path(p).name for p in expected_paths} for name in inline_names):
        raise ValueError("OpenCode inlined an unexpected attachment.")
    for path in expected_paths:
        name = Path(path).name
        if name not in inline_names:
            continue
        contents = (private_export.parent / "inputs" / path).read_bytes().decode("utf-8")
        wrapped = f'<file name="{name}">\n{contents}\n</file>'
        if inline_names.count(name) != 1 or user_text.count(wrapped) != 1:
            raise ValueError(f"Inlined attachment differs from the generation input: {path}.")
        inline_paths.append(path)
    for item in user_parts:
        if item.get("type") != "file":
            continue
        pos = item.get("path") or item.get("filePath") or item.get("url")
        path = recorded_path(project, pos)
        if not path:
            # A data URI may carry the filename separately from its payload.
            name = item.get("filename") or item.get("name")
            path = next((p for p in expected_paths if Path(p).name == name), None)
        if path not in expected_paths:
            raise ValueError("OpenCode attached a file outside the supplied digest and request.")
        attachment_paths.append(path)
    tool_calls = [
        part
        for message in messages if (message.get("type") or message.get("role")) == "assistant"
        for part in message.get("content", []) if part.get("type") in ("tool-call", "tool_use", "tool")
    ]
    reads = []
    for call in tool_calls:
        if (call.get("toolName") or call.get("name") or call.get("tool")) != "read":
            raise ValueError("Unexpected tool name in the new generation session.")
        tool_input = call.get("input") or call.get("state", {}).get("input", {})
        value = (tool_input.get("filePath") or tool_input.get("path")) if isinstance(tool_input, dict) else None
        read_path = recorded_path(project, value)
        if read_path not in expected_paths:
            raise ValueError("OpenCode read a file outside the supplied digest and request.")
        reads.append(read_path)
    if inline_paths != expected_paths:
        raise ValueError("OpenCode export must contain both exact inline input bodies.")
    for name in expected_paths:
        snapshot = private_export.parent / "inputs" / name
        current = project / name
        if sha(snapshot) != sha(current):
            raise ValueError(f"Generation input snapshot mismatch for {name}.")
    return {
        "finished_model": "upstage/solar-pro4", "finish": generation["finish"],
        "opencode_version": generation["opencode_version"],
        "provider_session_id": generation.get("session_id"),
        "exported_assistant_finishes": [msg.get("finish") for msg in assistants],
        "exported_synthetic_messages": sum(msg.get("type") == "synthetic" for msg in messages),
        "observed_provider_step_finish_events": step_finishes,
        "single_user_turn": True, "recorded_attachment_paths": attachment_paths,
        "exact_inline_attachment_paths": inline_paths, "recorded_read_paths": reads,
        "generation_input_sha256": {name: sha(project / name) for name in expected_paths},
        "solar_content_sha256": generation["fresh_content_sha256"],
        "solar_content_matches_export_bytes": True,
        "composed_report_sha256": generation["output_sha256"],
        "composition_script_sha256": generation["fresh_composition_script_sha256"],
        "composition_dependency_sha256": generation["fresh_composition_dependency_sha256"],
        "tokens": generation.get("tokens"), "reported_cost_usd": generation.get("reported_cost_usd"),
        "generation_log": "logs/solar_generation.stdout.txt", "model_run_started_unix": model_started,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT, help="Public project directory. No Git checkout is required.")
    parser.add_argument("--work-root", type=Path, default=Path(tempfile.gettempdir()),
                        help="Parent for a new isolated run directory outside the repository.")
    parser.add_argument("--venv-from", type=Path, metavar="EARLIER_RUN",
                        help="Reuse only the tested Python venv from an earlier harness run.")
    parser.add_argument("--generate", action="store_true",
                        help="Start one fresh OpenCode session for Solar Pro4, then render and verify.")
    parser.add_argument("--model-timeout", type=positive_timeout, default=1500,
                        help="Maximum seconds for the standalone generation session (default: 1500).")
    args = parser.parse_args()
    source = args.source.resolve()
    try:
        work_root = safe_output_parent(source, args.work_root)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    work_root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="incb_fresh_solar_", dir=work_root)).resolve()
    project = work / "project"
    logs = work / "logs"
    logs.mkdir()
    evidence = work / "fresh_generation_validation.json"
    print(f"Fresh-run workspace: {work}", flush=True)
    validation = {
        "pass": False, "status": "started", "steps": [], "model_attempts_started": 0,
        "logical_standalone_invocations": 0,
        "method": "Clean public inputs, isolated Python venv, and one optional fresh OpenCode session.",
        "limits": [
            "Same machine and installed Windows, Python, OpenCode, PowerShell and Chrome/Edge.",
            "Standalone OpenCode uses a fresh config/data/cache/state directory. Only the provider key is passed in memory.",
            "Direct Python dependencies are pinned. The installed full package set is recorded.",
            "OpenCode can automatically continue within the fresh session. Each run uses one new user prompt.",
            "The run measures operational regeneration. Scientific reproducibility requires an independent review.",
        ],
    }
    try:
        validation["copied_input_sha256"] = copy_inputs(source, project)
        if any((project / name).exists() for name in (".git", ".omx", "experiment/results", "experiment/figures",
                                                       "experiment/visualization_v2/output", "data/source", "data/raw/support")):
            raise ValueError("The clean input workspace contains historical or generated artifacts.")
        if any((project / "report").iterdir()):
            raise ValueError("The report directory must start empty.")
        validation["empty_report_before_processing"] = True
        validation["no_saved_results_figures_or_prose_copied"] = True
        base_env = {
            k: v for k, v in os.environ.items()
            if not k.upper().startswith(("PYTHON", "PIP_", "OPENCODE_"))
        }
        upstage_key = base_env.pop("UPSTAGE_API_KEY", "")
        if args.generate and not upstage_key:
            raise RuntimeError("UPSTAGE_API_KEY must be set in the calling process to use a fresh OpenCode data directory.")
        base_env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        install_env = dict(base_env, PIP_CONFIG_FILE=os.devnull)
        venv = work / "venv"
        if args.venv_from:
            earlier = args.venv_from.resolve()
            previous = read_json(earlier / "fresh_generation_validation.json")
            if (previous.get("system_site_packages_enabled") is not False
                    or not any(s["name"] == "install_pinned_requirements" and s["exit_code"] == 0
                               for s in previous.get("steps", []))):
                raise ValueError("The earlier run must have installed the pinned requirements successfully.")
            venv = earlier / "venv"
        validation["fresh_venv_installed_this_run"] = args.venv_from is None
        interpreter = str(venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
        guard = work / "python_network_guard"
        guard.mkdir()
        (guard / "sitecustomize.py").write_text(NETWORK_GUARD, encoding="utf-8")
        venv_env = dict(base_env, PATH=str(Path(interpreter).parent) + os.pathsep + base_env.get("PATH", ""),
                        PYTHONPATH=str(guard), MPLCONFIGDIR=str(work / "matplotlib"))

        def run(label, *command, env=venv_env, timeout=240):
            step = run_step(label, command, project, env, logs, timeout)
            validation["steps"].append(step)
            if step["exit_code"] or step["timed_out"]:
                raise RuntimeError(f"{label} failed. See {step['stdout']} and {step['stderr']}.")

        if not args.venv_from:
            run("create_venv", sys.executable, "-I", "-m", "venv", str(venv), env=install_env, timeout=180)
        config = (venv / "pyvenv.cfg").read_text(encoding="utf-8")
        if "include-system-site-packages = false" not in config.lower():
            raise ValueError("The new venv is configured to include system site-packages.")
        if not args.venv_from:
            run("install_pinned_requirements", interpreter, "-I", "-m", "pip", "install",
                "--disable-pip-version-check", "--no-input", "--no-cache-dir",
                "--index-url", "https://pypi.org/simple", "--only-binary=:all:", "-r", "requirements.txt",
                env=install_env, timeout=600)
        run("installed_versions", interpreter, "-I", "-m", "pip", "--disable-pip-version-check", "freeze", "--all",
            env=install_env)
        versions = (logs / "installed_versions.stdout.txt").read_text(encoding="utf-8").splitlines()
        pins = [line.strip() for line in (project / "requirements.txt").read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.lstrip().startswith("#")]
        installed = {version.casefold() for version in versions}
        if not pins or any(pin.casefold() not in installed for pin in pins):
            raise ValueError("The isolated environment does not contain all required exact pins.")
        validation["pinned_dependencies_installed"] = len(pins)
        validation["installed_packages_log"] = "logs/installed_versions.stdout.txt"
        validation["system_site_packages_enabled"] = False
        run("python_network_guard", interpreter, "-c",
            "import socket, sys; sys.exit(socket.socket.connect.__module__ != 'sitecustomize' "
            "or socket.socket.connect_ex.__module__ != 'sitecustomize')")
        powershell = None
        if os.name == "nt" or args.generate:
            powershell = shutil.which("powershell", path=venv_env["PATH"])
            if not powershell:
                raise RuntimeError("Report export requires Windows PowerShell and locally installed Chrome or Edge.")
            exporter = (powershell, "-NoProfile", "-NonInteractive", "-File", "experiment/export_report_pdf.ps1")
            preflight = work / "pdf_preflight"
            preflight.mkdir()
            preflight_html = preflight / "smoke.html"
            preflight_pdf = preflight / "smoke.pdf"
            preflight_html.write_text(
                f'<!doctype html><html lang="en"><meta charset="utf-8"><p>{PDF_PREFLIGHT_TEXT}</p></html>\n',
                encoding="utf-8",
            )
            run("pdf_export_preflight", *exporter, "-HtmlPath", str(preflight_html),
                "-OutputPath", str(preflight_pdf), timeout=90)
            run("pdf_text_preflight", interpreter, "-c",
                "import sys, unicodedata; from pypdf import PdfReader; pages = PdfReader(sys.argv[1]).pages; "
                "text = unicodedata.normalize('NFKC', pages[0].extract_text()) if len(pages) == 1 else ''; "
                "sys.exit(0 if sys.argv[2] in ' '.join(text.split()) "
                "else 'Expected rendered text on one PDF page.')",
                str(preflight_pdf), PDF_PREFLIGHT_TEXT)
            export = read_json(preflight / "export_manifest.json")
            if export["pages"] != 1 or export["sha256"] != sha(preflight_pdf):
                raise ValueError("The PDF preflight export manifest is inconsistent.")
            validation["pdf_renderer_preflight"] = {
                "pass": True, "renderer": export["renderer"], "pages": 1, "sha256": export["sha256"],
                "path": preflight_pdf.relative_to(work).as_posix(), "text_verified": True,
            }
        else:
            validation["pdf_renderer_preflight"] = {"skipped": "Windows PDF export is unavailable on this host."}
        if args.generate:
            run("opencode_version_preflight", interpreter, "-c",
                "import subprocess; from skill.run_solar_report import cli_path; "
                "subprocess.run([cli_path(), '--version'], check=True, timeout=20)", timeout=30)
            version = (logs / "opencode_version_preflight.stdout.txt").read_text(encoding="utf-8").strip()
            validation["preflight_opencode_version"] = version
            if version not in {OPENCODE_VERSION, f"opencode v{OPENCODE_VERSION}"}:
                raise ValueError(f"Expected OpenCode {OPENCODE_VERSION}. Found {version!r}.")
        run("analysis", interpreter, "experiment/run.py")
        analysis = read_json(project / "experiment/results/verification.json")
        if not analysis.get("pass") or not analysis.get("offline_replay", {}).get("performed"):
            raise ValueError("Offline analysis checks did not pass.")
        validation["analysis_checks"] = len(analysis["checks"])
        run("figures", interpreter, "experiment/visualization_v2/run.py")
        figures = read_json(project / "experiment/visualization_v2/output/validation.json")
        if not figures.get("pass"):
            raise ValueError("New figure validation did not pass.")
        validation["new_figure_checks"] = len(figures["checks"])
        run("build_digest", interpreter, "skill/build_report_digest.py")
        digest = project / "report/solar_evidence_digest.json"
        validation["fresh_digest_sha256"] = sha(digest)
        if any((project / "report" / p).exists() for p in ("solar_report.json", "generation_manifest.json", "private")):
            raise ValueError("A report or session already exists before the fresh model call.")
        if args.generate:
            model_env = dict(venv_env, UPSTAGE_API_KEY=upstage_key, XDG_CONFIG_HOME=str(work / "opencode_config"),
                             XDG_DATA_HOME=str(work / "opencode_data"),
                             XDG_CACHE_HOME=str(work / "opencode_cache"), XDG_STATE_HOME=str(work / "opencode_state"))
            validation["standalone_fresh_request"] = True
            validation["isolated_opencode_config_data_cache_and_state"] = True
            validation["provider_authentication"] = "UPSTAGE_API_KEY in the child process environment only."
            validation["model_attempts_started"] = 1
            validation["logical_standalone_invocations"] = 1
            model_started = time.time()
            try:
                run("solar_generation", interpreter, "skill/run_solar_report.py", "--timeout", str(args.model_timeout),
                    env=model_env, timeout=args.model_timeout + 135)
            finally:
                validation["opencode_state_verification"] = run_state(work)
            if not validation["opencode_state_verification"]["pass"]:
                raise ValueError("The fresh OpenCode database must contain one session and no credential rows.")
            validation.update(output_gate(project, model_started))
            run("render", interpreter, "experiment/render_report.py", "--html-output", "report/final_report_print.html")
            run("export_pdf", *exporter)
            run("verify_report", interpreter, "experiment/verify_report.py")
            report = read_json(project / "report/report_validation.json")
            if not report.get("pass"):
                raise ValueError("Report verification records a failure.")
            validation["report_checks"] = len(report["checks"])
            validation["pdf_pages"] = report["pdf_pages"]
            validation["report_artifact_sha256"] = report["files"]
        validation["status"] = "generated_pending_scientific_review" if args.generate else "inputs_rebuilt_no_model_call"
        validation["pass"] = True
    except (KeyError, OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        validation["status"] = "failed"
        validation["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        evidence.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not validation["pass"]:
        parser.exit(1, f"Fresh run failed: {validation['error']} Evidence: {evidence}\n")
    print(f"Fresh run checks passed. Evidence: {evidence}", flush=True)


if __name__ == "__main__":
    main()
