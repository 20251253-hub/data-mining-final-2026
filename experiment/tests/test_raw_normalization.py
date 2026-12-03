"""Make sure lineage verification rejects altered tables and altered raw input."""

import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('raw_audit', ROOT/'experiment/verify_raw_normalization.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RawNormalizationTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.omx/tmp').mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix='raw-audit-test-', dir=ROOT/'.omx/tmp')
        self.addCleanup(self.temporary.cleanup)
        self.source = Path(self.temporary.name)
        for rel in (*module.INPUT_CODE, module.LEDGER):
            target = self.source/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT/rel, target)
        shutil.copytree(ROOT/'data/raw/public', self.source/'data/raw/public')
        (self.source/'data/processed').mkdir()
        for path in (ROOT/'data/processed').glob('public_*.csv'):
            shutil.copyfile(path, self.source/'data/processed'/path.name)

    def test_modified_normalized_value_is_rejected(self):
        path = self.source/'data/processed/public_pubchem.csv'
        original = path.read_bytes()
        self.assertIn(b'3016,diazepam,', original)
        path.write_bytes(original.replace(b'3016,diazepam,', b'3017,diazepam,', 1))
        result = module.audit(self.source)
        self.assertFalse(result['pass'])
        failed = [row['path'] for row in result['tables'] if not row['pass']]
        self.assertEqual(failed, ['data/processed/public_pubchem.csv'])
        self.assertEqual(path.read_bytes(), original.replace(b'3016,diazepam,', b'3017,diazepam,', 1))

    def test_changed_cached_response_is_rejected(self):
        ledger = [json.loads(line) for line in (self.source/module.LEDGER).read_text(encoding='utf-8').splitlines()]
        record = next(row for row in ledger if row.get('source') == 'pubchem' and row.get('label') == 'properties')
        path = self.source/record['raw_path']
        path.write_bytes(path.read_bytes() + b' ')
        result = module.audit(self.source)
        self.assertFalse(result['pass'])
        self.assertTrue(any('integrity check failed' in gap['detail'] for gap in result['gaps']))


if __name__ == '__main__':
    unittest.main()
