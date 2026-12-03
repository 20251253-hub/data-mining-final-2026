"""Rebuild the twelve public API CSVs from cached JSON in an empty workspace.

This audits raw-to-normalized lineage. It does not re-extract the classroom
workbook or independently adjudicate the literature-derived curated tables.
"""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
INPUT_CODE = ("experiment/acquire_public.py", "experiment/http_cache.py")
LEDGER = "data/provenance/public_requests.jsonl"
GUARD = """import runpy, socket, sys
def reject(*args, **kwargs):
    raise RuntimeError('Network disabled for raw normalization audit')
socket.create_connection = reject
socket.socket.connect = reject
socket.socket.connect_ex = reject
sys.path.insert(0, 'experiment')
sys.argv = ['experiment/acquire_public.py', '--offline']
runpy.run_path('experiment/acquire_public.py', run_name='__main__')
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(source):
    """Compare fresh normalization with submitted tables without changing either."""
    source = Path(source).resolve()
    expected = sorted((source / 'data/processed').glob('public_*.csv'))
    if len(expected) != 12:
        raise ValueError('Expected all twelve public API CSVs for this frozen dataset.')
    inputs = [Path(rel) for rel in (*INPUT_CODE, LEDGER)]
    inputs += [p.relative_to(source) for p in
               sorted((source / 'data/raw/public').rglob('*.json'))]
    if not any(p.parts[:3] == ('data', 'raw', 'public') for p in inputs):
        raise ValueError('No public raw JSON responses found.')
    hashes = {rel.as_posix(): sha(source / rel) for rel in inputs}
    scratch_parent = source / '.omx/tmp'
    scratch_parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='raw-normalization-', dir=scratch_parent) as directory:
        scratch = Path(directory)
        for rel in inputs:
            target = scratch / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / rel, target)
        completed = subprocess.run([sys.executable, '-c', GUARD], cwd=scratch,
                                   text=True, capture_output=True, timeout=120)
        checks = []
        for original in expected:
            rel = original.relative_to(source)
            rebuilt = scratch / rel
            checks.append({
                'path': rel.as_posix(), 'submitted_sha256': sha(original),
                'rebuilt_sha256': sha(rebuilt) if rebuilt.exists() else None,
                'pass': rebuilt.exists() and sha(original) == sha(rebuilt),
            })
        summary_path = scratch / 'data/provenance/public_retrieval_summary.json'
        summary = json.loads(summary_path.read_bytes()) if summary_path.exists() else {}
    return {
        'pass': completed.returncode == 0 and all(row['pass'] for row in checks)
                and summary.get('gaps') == [],
        'scope': 'Twelve public API tables only; no curated literature or workbook extraction',
        'copied_processed_tables': False, 'python_network_disabled': True,
        'process_exit_code': completed.returncode, 'stdout': completed.stdout,
        'stderr': completed.stderr, 'normalized_rows': summary.get('normalized_total'),
        'gaps': summary.get('gaps'), 'input_sha256': hashes, 'tables': checks,
    }


def main():
    result = audit(ROOT)
    output = ROOT / 'experiment/results/raw_normalization_validation.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'pass': result['pass'], 'tables': len(result['tables']),
                      'normalized_rows': result['normalized_rows'],
                      'gaps': result['gaps']}))
    return 0 if result['pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
