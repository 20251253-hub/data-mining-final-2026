"""Build the local evidence bundle for the later Solar Pro4 report call."""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath


REQUIRED_CSVS = (
    ("data/curated/candidate_screen.csv", "rows"),
    ("data/curated/clinical_evidence.csv", "rows"),
    ("data/processed/incb_records.csv", "index"),
    ("data/processed/selected_compounds.csv", "rows"),
)
LITERATURE_METADATA = "data/processed/literature_metadata.csv"
VERIFICATION = "experiment/results/verification.json"
ANALYSIS_SUMMARY = "experiment/results/analysis_summary.json"
FIGURE_MANIFEST = "experiment/results/figure_manifest.json"
INSTRUCTIONS = ("skill/SKILL.md", "skill/report_brief.md")
OUTPUT = "report/solar_input_bundle.json"

# Only scientific artifacts and analysis code may be read from the verifier map.
# Identifier links also bind the source responses and the two public query records.
VERIFIED_PROVENANCE_PATHS = {
    "data/provenance/public_requests.jsonl",
    "data/provenance/public_retrieval_summary.json",
}
VERIFIED_PATH_TYPES = {
    "data/curated": ".csv",
    "data/processed": ".csv",
    "data/raw/public/uniprot": ".json",
    "data/raw/public/opentargets": ".json",
    "experiment/results/tables": ".csv",
    "experiment/figures": ".png",
    "experiment": ".py",
}


class InputError(Exception):
    """An input prevents deterministic construction of the bundle."""


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def relative_file(root, relative_path):
    path = root / relative_path
    if path.resolve() != path:
        raise InputError(f"Linked or redirected path is not an approved input: {relative_path}")
    return path


def list_csvs(root, directory, pattern):
    path = relative_file(root, directory)
    return sorted(file.relative_to(root).as_posix() for file in path.glob(pattern))


def read_source(root, relative_path, max_bytes):
    path = relative_file(root, relative_path)
    if not path.is_file():
        raise InputError("File missing or not a regular file")
    with path.open("rb") as source:
        raw = source.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise InputError(
            f"Input exceeds --max-source-bytes ({max_bytes}): {relative_path}"
        )
    return raw, {
        "path": relative_path,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "source_bytes": len(raw),
    }


def read_csv(root, relative_path, mode, max_bytes):
    raw, artifact = read_source(root, relative_path, max_bytes)
    stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
    reader = csv.reader(stream, strict=True)
    columns = next(reader, [])
    if not columns or any(not column.strip() for column in columns):
        raise InputError(f"Missing or blank CSV headers: {relative_path}")
    if len(set(columns)) != len(columns):
        raise InputError(f"Duplicate CSV headers: {relative_path}")
    rows = []
    count = 0
    for row in reader:
        if len(row) != len(columns):
            raise InputError(f"CSV row width differs from header: {relative_path}:{reader.line_num}")
        count += 1
        if mode == "rows":
            rows.append(row)
    artifact.update(mode=mode, columns=columns, row_count=count)
    if mode == "rows":
        artifact["rows"] = rows
    return artifact


def reject_nonfinite(value):
    raise InputError(f"Nonfinite JSON value: {value}")


def unique_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(root, relative_path, max_bytes):
    raw, artifact = read_source(root, relative_path, max_bytes)
    try:
        content = json.loads(
            raw.decode("utf-8-sig"),
            parse_constant=reject_nonfinite,
            object_pairs_hook=unique_json_keys,
        )
    except InputError as error:
        raise InputError(f"{relative_path}: {error}") from error
    if not isinstance(content, (dict, list)):
        raise InputError(f"Expected a JSON object or array: {relative_path}")
    artifact["content"] = content
    return artifact


def table_path(name):
    if not name.endswith(".csv") or any(char in name for char in "/\\:"):
        raise InputError(f"Expected a plain CSV filename for --table: {name}")
    return f"experiment/results/tables/{name}"


def figure_files(root, manifest, max_bytes):
    figures = manifest.get("figures") if isinstance(manifest, dict) else None
    if not isinstance(figures, list) or not figures:
        raise InputError(f"{FIGURE_MANIFEST} must contain a nonempty figures array")
    images = {}
    sources = set()
    for figure in figures:
        fields = ("path", "title", "source_table", "limitations")
        if not isinstance(figure, dict) or any(
            not isinstance(figure.get(field), str) or not figure[field].strip() for field in fields
        ):
            raise InputError(f"Figure requires text fields path, title, source_table, limitations: {FIGURE_MANIFEST}")
        path = figure["path"]
        parts = PurePosixPath(path)
        if (
            parts.parent.as_posix() != "experiment/figures"
            or path != parts.as_posix()
            or parts.suffix != ".png"
            or any(char in path for char in "\\:")
        ):
            raise InputError(f"Expected a PNG path under experiment/figures: {path}")
        if path in images:
            raise InputError(f"Duplicate figure path: {path}")
        source_table = figure["source_table"]
        if source_table != table_path(PurePosixPath(source_table).name):
            raise InputError(f"Expected a result table path under experiment/results/tables: {source_table}")
        try:
            raw, artifact = read_source(root, path, max_bytes)
        except (InputError, OSError) as error:
            raise InputError(f"{path}: {error}") from error
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise InputError(f"Invalid PNG signature: {path}")
        images[path] = artifact
        sources.add(source_table)
    return [images[path] for path in sorted(images)], sources


def is_verifiable_path(relative_path):
    parts = PurePosixPath(relative_path)
    return (
        relative_path == parts.as_posix()
        and not any(char in relative_path for char in "\\:")
        and (
            relative_path in (ANALYSIS_SUMMARY, FIGURE_MANIFEST)
            or relative_path in VERIFIED_PROVENANCE_PATHS
            or VERIFIED_PATH_TYPES.get(parts.parent.as_posix()) == parts.suffix
        )
    )


def verification_issues(root, recorded, artifacts, max_bytes):
    if not isinstance(recorded, dict) or not recorded:
        return [f"{VERIFICATION} must contain a nonempty verified_artifacts object"]

    issues = []
    included = {
        artifact["path"]: artifact["sha256"]
        for artifact in artifacts
        if artifact["path"] != VERIFICATION
    }
    for relative_path in sorted(included.keys() - recorded.keys()):
        issues.append(f"Missing from verified_artifacts: {relative_path}")

    for relative_path, digest in sorted(recorded.items()):
        if not is_verifiable_path(relative_path):
            issues.append(f"Path outside the approved verified_artifacts inputs: {relative_path}")
            continue
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            issues.append(f"Invalid SHA-256 in verified_artifacts: {relative_path}")
            continue
        actual = included.get(relative_path)
        if actual is None:
            try:
                _, artifact = read_source(root, relative_path, max_bytes)
                actual = artifact["sha256"]
            except (InputError, OSError, ValueError) as error:
                issues.append(f"Could not check verified artifact {relative_path}: {error}")
                continue
        if actual != digest:
            issues.append(f"SHA-256 differs from verified_artifacts: {relative_path}")
    return issues


def gather(root, args):
    issues = []
    artifacts = []

    def load(relative_path, mode=None):
        try:
            artifact = (
                read_json(root, relative_path, args.max_source_bytes)
                if mode is None
                else read_csv(root, relative_path, mode, args.max_source_bytes)
            )
        except (InputError, OSError, UnicodeError, csv.Error, ValueError) as error:
            issues.append(f"{relative_path}: {error}")
            return None
        artifacts.append(artifact)
        return artifact

    verification = load(VERIFICATION)
    recorded = None
    if verification is not None:
        result = verification["content"]
        if not isinstance(result, dict) or result.get("pass") is not True:
            issues.append(f"{VERIFICATION} must contain the JSON boolean pass=true")
        if isinstance(result, dict):
            recorded = result.get("verified_artifacts")
    if issues and not args.draft:
        raise InputError("\n".join(issues))

    for relative_path, mode in REQUIRED_CSVS:
        artifact = load(relative_path, mode)
        if artifact is not None and artifact["row_count"] == 0:
            issues.append(f"Required CSV has no data rows: {relative_path}")
    if (root / LITERATURE_METADATA).exists():
        load(LITERATURE_METADATA, "rows")
    public_paths = list_csvs(root, "data/processed", "public_*.csv")
    if not public_paths:
        issues.append("Required inputs missing: data/processed/public_*.csv")
    for relative_path in public_paths:
        load(relative_path, "index")

    analysis = load(ANALYSIS_SUMMARY)
    if analysis is not None and not analysis["content"]:
        issues.append(f"Required JSON has no entries: {ANALYSIS_SUMMARY}")
    figure_manifest = load(FIGURE_MANIFEST)
    figures, figure_tables = [], set()
    if figure_manifest is not None:
        try:
            figures, figure_tables = figure_files(root, figure_manifest["content"], args.max_source_bytes)
        except (InputError, OSError) as error:
            issues.append(str(error))

    instructions = []
    for relative_path in INSTRUCTIONS:
        try:
            raw, artifact = read_source(root, relative_path, args.max_source_bytes)
            artifact["text"] = raw.decode("utf-8-sig")
            instructions.append(artifact)
        except (InputError, OSError, UnicodeError) as error:
            issues.append(f"{relative_path}: {error}")

    available_tables = list_csvs(root, "experiment/results/tables", "*.csv")
    selected = {table_path(name) for name in args.table} if args.table else set(available_tables)
    chosen_tables = sorted(selected | figure_tables)
    if not chosen_tables:
        issues.append("Required inputs missing: experiment/results/tables/*.csv")
    for relative_path in chosen_tables:
        load(relative_path, "rows")
    if verification is not None:
        issues.extend(verification_issues(root, recorded, artifacts + figures, args.max_source_bytes))
    if issues and not args.draft:
        raise InputError("\n".join(issues))

    return {
        "schema_version": 1,
        "status": "NOT_REPORT_READY" if args.draft else "REPORT_READY",
        "issues": issues,
        "excluded_result_tables": sorted(set(available_tables) - set(chosen_tables)),
        "artifacts": sorted(artifacts, key=lambda artifact: artifact["path"]),
        "instructions": instructions,
        "figure_files": figures,
    }


def write_bundle(output, serialized):
    output.parent.mkdir(exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(serialized)
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--draft", action="store_true", help="Allow missing inputs and label the bundle NOT_REPORT_READY.")
    parser.add_argument("--table", action="append", default=[], metavar="FILENAME", help="Include the named result table. Repeat to select multiple tables. Default: all result tables.")
    parser.add_argument("--max-source-bytes", type=positive_int, default=2_000_000, help="Maximum bytes read per artifact (default: %(default)s).")
    parser.add_argument("--max-bundle-bytes", type=positive_int, default=350_000, help="Maximum UTF-8 bytes in the emitted JSON (default: %(default)s).")
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            raise InputError(f"Root is not a directory: {root}")
        bundle = gather(root, args)
        serialized = (
            json.dumps(bundle, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode("utf-8")
        if len(serialized) > args.max_bundle_bytes:
            raise InputError(
                f"Bundle requires {len(serialized)} bytes, exceeding --max-bundle-bytes "
                f"({args.max_bundle_bytes}). Select complete tables with --table or increase "
                "the limit after checking the model context budget."
            )
        output = relative_file(root, OUTPUT)
        write_bundle(output, serialized)
    except (InputError, OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{bundle['status']} {OUTPUT} ({len(serialized)} bytes)")
    for issue in bundle["issues"]:
        print(f"- {issue}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
