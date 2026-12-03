"""Replay the saved report from a disposable copy of the public project files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_PATHS = (
    ".gitattributes", ".gitignore", "README.md", "REPRODUCING.md", "PROJECT_SCHEDULE.md", "requirements.txt",
    "opencode.json", "data", "experiment", "skill", "report",
)
EXCLUDED_FOLDERS = ("data/source/", "data/raw/support/", "report/private/", "report/review_pages/")
EXCLUDED_FILES = (
    "report/solar_input_bundle.json", "report/solar_response_private.json",
    "report/reproduction_validation.json",
)
RESULTS = Path("experiment/results")
REPORT = Path("report")
BUNDLE = REPORT / "solar_input_bundle.json"
MANIFEST = REPORT / "reproduction_validation.json"
PLOT_DIR = Path("experiment/figures")
PLOT_V2_DIR = Path("experiment/visualization_v2/output")
PLOT_V2_STEMS = ("07_data_selection_sensitivity", "08_evidence_lineage")
NETWORK_GUARD = """from socket import socket, AF_INET, AF_INET6

def deny_inet(original):
    def guarded(sock, address):
        if sock.family in (AF_INET, AF_INET6):
            raise RuntimeError("INET connection blocked by independent replay")
        return original(sock, address)
    return guarded

socket.connect = deny_inet(socket.connect)
socket.connect_ex = deny_inet(socket.connect_ex)
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_bytes())


def copy_public_files(destination):
    command = [
        "git", "-c", f"safe.directory={ROOT.as_posix()}", "ls-files",
        "--cached", "--others", "--exclude-standard", "-z", "--", *PUBLIC_PATHS,
    ]
    logged = subprocess.run(command, cwd=ROOT, capture_output=True, check=True, timeout=30)
    candidates = set(logged.stdout.decode("utf-8").split("\0")) - {""}
    count = 0
    for name in sorted(candidates):
        rel = Path(name)
        if (name.casefold().startswith(EXCLUDED_FOLDERS) or name.casefold() in EXCLUDED_FILES
                or "__pycache__" in rel.parts or rel.suffix == ".pyc"
                or any(part == ".env" or part.startswith(".env.") for part in rel.parts)):
            continue
        source = ROOT / rel
        target = destination / rel
        if (rel.is_absolute() or not source.resolve().is_relative_to(ROOT)
                or source.resolve() != source or not target.resolve().is_relative_to(destination)):
            raise ValueError(f"Redirected or invalid public path: {name}")
        if not source.is_file():
            raise ValueError(f"Listed public file is absent: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        count += 1
    return count


def run_step(label, args, cwd, env, logs, timeout=240):
    print(f"Running {label}", flush=True)
    begin = time.monotonic()
    stdout = logs / f"{label}.stdout.txt"
    stderr = logs / f"{label}.stderr.txt"
    with stdout.open("wb") as out, stderr.open("wb") as err:
        with subprocess.Popen(args, cwd=cwd, env=env, stdout=out, stderr=err) as process:
            while True:
                elapsed = time.monotonic() - begin
                if elapsed >= timeout:
                    process.kill()
                    process.wait(timeout=10)
                    raise RuntimeError(f"{label} exceeded its {timeout}-second timeout.")
                try:
                    code = process.wait(timeout=min(15, timeout - elapsed))
                    break
                except subprocess.TimeoutExpired:
                    print(f"{label} still running ({round(time.monotonic() - begin)} s)", flush=True)
    print(f"{label} exited {code}", flush=True)
    return {
        "name": label, "exit_code": code, "seconds": round(time.monotonic() - begin, 1),
        "stdout": stdout.relative_to(cwd).as_posix(), "stderr": stderr.relative_to(cwd).as_posix(),
    }


def files_matching(root, folder, suffix):
    return {p.relative_to(root).as_posix() for p in (root / folder).glob(f"*{suffix}") if p.is_file()}


def plot_paths(root):
    paths = files_matching(root, PLOT_DIR, ".png") | files_matching(root, PLOT_DIR, ".pdf")
    return paths | {(PLOT_V2_DIR / f"{name}{suffix}").as_posix()
                    for name in PLOT_V2_STEMS for suffix in (".png", ".pdf")}


def page_text(pdf):
    return [page.extract_text() or "" for page in PdfReader(pdf).pages]


def page_text_sha(pages):
    return hashlib.sha256(json.dumps(pages, ensure_ascii=False).encode("utf-8")).hexdigest()


def hashes(root, paths):
    return {name: sha(root / name) for name in sorted(paths)}


def check_hashes(saved, current, group):
    delta = [name for name in sorted(saved.keys() | current.keys()) if saved.get(name) != current.get(name)]
    if delta:
        raise ValueError(f"{group} differs for {', '.join(delta)}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    powershell = shutil.which("powershell") if os.name == "nt" else None
    if not powershell:
        parser.exit(1, "Saved report replay requires Windows PowerShell and local Chrome or Edge.\n")
    temp_root = (ROOT / ".omx/tmp").resolve()
    if not temp_root.is_relative_to(ROOT):
        parser.exit(1, "Replay output directory must stay inside the project.\n")
    temp_root.mkdir(parents=True, exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="report_reproduction_", dir=temp_root)).resolve()
    logs = destination / ".replay_logs"
    logs.mkdir()
    relative = destination.relative_to(ROOT).as_posix()
    print(f"Public copy and logs: {relative}", flush=True)
    validation = {
        "pass": False,
        "replay_directory": relative,
        "steps": [],
        "limits": [
            "Verified in this installed Windows, Python and Chromium environment.",
            "Generated PDF page text and count are compared. Browser PDF bytes may differ.",
            "The replay does not call a report model. Python INET connections are blocked.",
        ],
    }
    try:
        validation["public_files_copied"] = copy_public_files(destination)
        if any((destination / path).exists() for path in (*EXCLUDED_FOLDERS, *EXCLUDED_FILES)):
            raise ValueError("Private files or a transient bundle are present in the copied workspace.")
        guard = logs / "python_network_guard"
        guard.mkdir()
        (guard / "sitecustomize.py").write_text(NETWORK_GUARD, encoding="utf-8")
        env = dict(os.environ, PYTHONPATH=str(guard), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")

        def run(label, *arguments):
            result = run_step(label, arguments, destination, env, logs)
            validation["steps"].append(result)
            if result["exit_code"] != 0:
                raise RuntimeError(f"{label} failed with exit code {result['exit_code']}.")

        # Check the guard without opening a socket or attempting a connection.
        run("network_guard", sys.executable, "-c",
            "import socket, sys; sys.exit(socket.socket.connect.__module__ != 'sitecustomize' "
            "or socket.socket.connect_ex.__module__ != 'sitecustomize')")
        saved_csvs = hashes(destination, files_matching(destination, RESULTS / "tables", ".csv"))
        saved_summary = sha(destination / RESULTS / "analysis_summary.json")
        saved_plots = hashes(destination, plot_paths(destination))
        if not saved_csvs or sum(name.endswith(".png") for name in saved_plots) != 8 or len(saved_plots) != 16:
            raise ValueError("Published baselines must include analysis tables and eight plots in both formats.")
        source_sha = sha(destination / REPORT / "solar_report.json")
        saved_docx = sha(destination / REPORT / "final_report.docx")
        saved_pdf = page_text(destination / REPORT / "final_report.pdf")

        run("verify_saved_without_bundle", sys.executable, "experiment/verify_report.py")
        run("analysis", sys.executable, "experiment/run.py")
        analysis = load_json(destination / RESULTS / "verification.json")
        if not analysis.get("pass") or not analysis.get("offline_replay", {}).get("performed"):
            raise ValueError("Offline analysis validation did not pass.")
        check_hashes(saved_csvs, hashes(destination, files_matching(destination, RESULTS / "tables", ".csv")),
                     "Analysis CSV")
        if sha(destination / RESULTS / "analysis_summary.json") != saved_summary:
            raise ValueError("Analysis summary differs after replay.")
        run("figures_v2", sys.executable, "experiment/visualization_v2/run.py")
        figures = load_json(destination / PLOT_V2_DIR / "validation.json")
        if not figures.get("pass"):
            raise ValueError("Additional figure verification did not pass.")
        check_hashes(saved_plots, hashes(destination, plot_paths(destination)), "Figure")
        run("render", sys.executable, "experiment/render_report.py", "--html-output", "report/final_report_print.html")
        run("export_pdf", powershell, "-NoProfile", "-File", "experiment/export_report_pdf.ps1")

        bundle = (destination / BUNDLE).resolve(strict=True)
        if bundle != destination / BUNDLE or bundle.parent != destination / REPORT:
            raise ValueError("Generated bundle is not the replay-owned file.")
        bundle.unlink()
        run("verify_rebuilt_without_bundle", sys.executable, "experiment/verify_report.py")
        report = load_json(destination / REPORT / "report_validation.json")
        if (not report.get("pass") or (destination / BUNDLE).exists()
                or sha(destination / REPORT / "solar_report.json") != source_sha):
            raise ValueError("Report verification, source preservation, or bundle exclusion failed.")
        if sha(destination / REPORT / "final_report.docx") != saved_docx:
            raise ValueError("Regenerated DOCX bytes differ.")
        if page_text(destination / REPORT / "final_report.pdf") != saved_pdf:
            raise ValueError("Regenerated PDF page count or extracted page text differs.")
        validation.update({
            "pass": True,
            "analysis_checks_passed": len(analysis["checks"]),
            "analysis_csv_sha256_matches": saved_csvs,
            "analysis_summary_sha256_match": saved_summary,
            "plot_sha256_matches": saved_plots,
            "report_checks_passed": len(report["checks"]),
            "solar_source_sha256": source_sha,
            "docx_sha256_match": saved_docx,
            "pdf_pages_match": len(saved_pdf),
            "pdf_page_text_sha256_match": page_text_sha(saved_pdf),
            "bundle_absent_for_both_report_verifications": True,
        })
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
        validation["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        data = (json.dumps(validation, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        result = destination / MANIFEST
        result.parent.mkdir(parents=True, exist_ok=True)
        result.write_bytes(data)
        # Publish only a successful manifest and keep all failure evidence in the copy.
        if validation["pass"]:
            staged = logs / "verified_reproduction.json"
            staged.write_bytes(data)
            os.replace(staged, ROOT / MANIFEST)
    if not validation["pass"]:
        parser.exit(1, f"Replay failed: {validation['error']} See {relative}.\n")
    print(f"Replay passed. Results: {MANIFEST.as_posix()}", flush=True)


if __name__ == "__main__":
    main()
