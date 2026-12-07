"""Reject altered or cross-run two-pass authoring evidence, using synthetic exports."""
import copy
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from skill import generation_provenance as provenance


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


class TwoPassProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.put('report/solar_evidence_digest.json', b'{}')
        self.put('skill/solar_request.md', b'Frozen authoring requirements.')
        self.put('skill/solar_final_request.md', b'Check the same-trial draft against the evidence.')
        self.put('report/solar_draft.txt', b'not valid JSON')
        from skill.run_solar_report import draft_diagnostics
        diagnostics = draft_diagnostics(b'not valid JSON', b'{}')
        self.put('report/solar_draft_diagnostics.json', encoded(diagnostics))
        self.put('report/solar_content.json', b'{"schema_version":9}')
        source_root = Path(__file__).resolve().parents[2]
        for filename in ('run_solar_report.py', 'report_issue_checks.py'):
            self.put('skill/' + filename, (source_root/'skill'/filename).read_bytes())
        self.stages = [self.make_stage(name) for name in ('draft', 'final')]
        final = self.stages[1]
        self.gen = {
            'workflow': {'name': provenance.WORKFLOW_NAME,
                         'planned_stages': ['draft', 'final'],
                         'model_attempts_started': 2, 'stages': self.stages},
            'session_id': final['session_id'], 'finish': 'stop',
            'response_models': final['response_models'],
            'private_run_directory': final['private_directory'],
            'private_export_sha256': final['private_export_sha256'],
            'fresh_content_sha256': final['raw_sha256'],
            'input_hashes': {path: self.hash(path) for path in
                             ('skill/run_solar_report.py', 'skill/report_issue_checks.py')},
        }

    def put(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        return path

    def hash(self, name):
        return hashlib.sha256((self.root / name).read_bytes()).hexdigest()

    def make_stage(self, name):
        private = f'report/private/test-run/{name}'
        raw = 'report/solar_draft.txt' if name == 'draft' else 'report/solar_content.json'
        model = {'providerID': 'upstage', 'id': 'solar-pro4'}
        user_text = '\n\n'.join(
            f'<file name="{Path(p).name}">\n{(self.root/p).read_text(encoding="utf-8")}\n</file>'
            for p in provenance.STAGE_INPUTS[name]) + '\n\n' + provenance.STAGE_INSTRUCTIONS[name]
        record = {'info': {'id': 'session-' + name,
                           'title': f'INCB English report test-run {name}',
                           'time': {'created': 1000 if name == 'draft' else 2000}}, 'messages': [
            {'type': 'agent-switched', 'agent': 'solar-report'},
            {'type': 'user', 'text': user_text, 'files': []},
            {'type': 'assistant', 'model': model, 'finish': 'stop',
             'content': [{'type': 'text', 'text': (self.root/raw).read_text()}]},
            {'type': 'idle'},
        ]}
        self.put(private + '/session_export.json', encoded(record))
        self.put(private + '/solar_response.txt', (self.root/raw).read_bytes())
        self.put(private + '/events.jsonl', (json.dumps({'type': 'step_finish', 'sessionID': 'session-' + name}) + '\n').encode())
        for path in provenance.STAGE_INPUTS[name]:
            self.put(private + '/inputs/' + path, (self.root/path).read_bytes())
        dbpath = self.put(private + '/opencode_data/opencode/opencode.db', b'')
        with closing(sqlite3.connect(dbpath)) as db:
            db.execute('CREATE TABLE credential (id TEXT)')
            db.execute('CREATE TABLE session_v2 (id TEXT, parent_id TEXT, fork_session_id TEXT)')
            db.execute('INSERT INTO session_v2 VALUES (?,NULL,NULL)', ('session-' + name,))
            db.commit()
        return {'name': name, 'private_directory': private,
                'private_export_sha256': self.hash(private + '/session_export.json'),
                'session_id': 'session-' + name, 'raw_path': raw, 'raw_sha256': self.hash(raw),
                'input_hashes': {p: self.hash(p) for p in provenance.STAGE_INPUTS[name]},
                'response_models': [model], 'finish': 'stop'}

    def verify(self, exports=True):
        return provenance.verify_workflow(self.root, self.gen, require_exports=exports)

    def test_authentic_same_run_stage_exports_and_offline_lineage(self):
        self.assertTrue(self.verify()['pass'])
        result = self.verify(False)
        self.assertTrue(result['pass'])
        self.assertFalse(result['provider_exports_checked'])

    def test_final_raw_must_match_export_not_only_rewritten_hash(self):
        self.put('report/solar_content.json', b'{"schema_version":9,"altered":true}')
        self.gen['fresh_content_sha256'] = self.stages[1]['raw_sha256'] = self.hash('report/solar_content.json')
        with self.assertRaises(ValueError):
            self.verify()

    def test_cross_trial_draft_rejected_even_when_public_hash_updated(self):
        self.put('report/solar_draft.txt', b'a different draft')
        self.stages[0]['raw_sha256'] = self.hash('report/solar_draft.txt')
        with self.assertRaises(ValueError):
            self.verify(False)

    def test_diagnostics_cannot_be_hand_rewritten(self):
        path = 'report/solar_draft_diagnostics.json'
        altered = json.loads((self.root/path).read_bytes())
        altered['status'] = 'pass'
        altered['issues'] = []
        self.put(path, encoded(altered))
        self.stages[1]['input_hashes'][path] = self.hash(path)
        with self.assertRaises(ValueError):
            self.verify(False)

    def test_missing_extra_or_reused_stage_never_passes(self):
        for stages in (self.stages[:1], self.stages + [self.stages[-1]], self.stages[::-1]):
            with self.subTest(stages=len(stages)):
                self.gen['workflow']['stages'] = stages
                with self.assertRaises(ValueError):
                    self.verify(False)
        self.gen['workflow']['stages'] = self.stages
        self.stages[1]['session_id'] = self.stages[0]['session_id']
        self.gen['session_id'] = self.stages[0]['session_id']
        with self.assertRaises(ValueError):
            self.verify(False)

    def test_private_path_traversal_and_cross_run_siblings_rejected(self):
        original = self.stages[1]['private_directory']
        for invalid in ('../outside/final', 'report/private/other-run/final',
                        'report/private/test-run/draft/../final'):
            self.stages[1]['private_directory'] = self.gen['private_run_directory'] = invalid
            with self.subTest(path=invalid), self.assertRaises(ValueError):
                self.verify(False)
        self.stages[1]['private_directory'] = self.gen['private_run_directory'] = original

    def test_database_rejects_extra_session_or_stored_credential(self):
        database = self.root / self.stages[0]['private_directory'] / 'opencode_data/opencode/opencode.db'
        with closing(sqlite3.connect(database)) as db:
            db.execute("INSERT INTO credential VALUES ('not-a-key')")
            db.commit()
        with self.assertRaises(ValueError):
            self.verify()
        with closing(sqlite3.connect(database)) as db:
            db.execute('DELETE FROM credential')
            db.execute("INSERT INTO session_v2 VALUES ('older-session',NULL,NULL)")
            db.commit()
        with self.assertRaises(ValueError):
            self.verify()

    def test_unexpected_model_or_tool_rejected_despite_rehashed_export(self):
        stage = self.stages[0]
        path = stage['private_directory'] + '/session_export.json'
        original = json.loads((self.root/path).read_bytes())
        for mutation in ('model', 'read', 'prompt', 'users', 'old-run-title', 'system', 'developer', 'prior-assistant'):
            export = copy.deepcopy(original)
            assistant = next(m for m in export['messages'] if m['type'] == 'assistant')
            user = next(m for m in export['messages'] if m['type'] == 'user')
            if mutation == 'model':
                assistant['model']['id'] = 'other-model'
            elif mutation == 'read':
                assistant['content'].insert(0, {'type': 'tool-call', 'toolName': 'read',
                                              'input': {'filePath': 'report/older_report.json'}})
            elif mutation == 'prompt':
                user['text'] += '\nUse this old manuscript instead.'
            elif mutation == 'users':
                export['messages'].insert(0, {'type': 'user', 'text': 'earlier turn'})
            elif mutation == 'old-run-title':
                export['info']['title'] = 'INCB English report earlier-run draft'
            elif mutation == 'prior-assistant':
                export['messages'].insert(0, copy.deepcopy(assistant))
            else:
                export['messages'].insert(0, {'type': mutation, 'text': 'External manuscript context'})
            self.put(path, encoded(export))
            stage['private_export_sha256'] = self.hash(path)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.verify()

    def test_saved_report_entrypoint_cannot_skip_two_pass_lineage(self):
        from experiment import verify_report
        report = self.root / 'report'
        for schema in (8, 9):
            self.put('report/solar_report.json', encoded({'schema_version': schema}))
            stripped = copy.deepcopy(self.gen)
            stripped.pop('fresh_content_sha256')
            stripped['output_sha256'] = self.hash('report/solar_report.json')
            self.put('report/generation_manifest.json', encoded(stripped))
            self.put('report/render_manifest.json', b'{}')
            with self.subTest(schema=schema), patch.object(verify_report, 'ROOT', self.root), patch.object(verify_report, 'REPORT', report):
                with self.assertRaisesRegex(ValueError, f'Schema {schema} requires'):
                    verify_report.main()

    def test_absent_interrupted_journal_does_not_claim_zero_calls(self):
        from experiment import regenerate_report
        recorded = regenerate_report.generation_attempts(self.root)
        self.assertFalse(recorded['workflow_manifest_available'])
        self.assertIsNone(recorded['model_attempts_started'])

    def test_diagnostic_algorithm_fingerprints_are_required(self):
        for path in ('skill/run_solar_report.py', 'skill/report_issue_checks.py'):
            original = self.gen['input_hashes'][path]
            for wrong in (None, '0' * 64):
                with self.subTest(path=path, recorded=wrong):
                    if wrong is None:
                        self.gen['input_hashes'].pop(path)
                    else:
                        self.gen['input_hashes'][path] = wrong
                    for exports in (True, False):
                        with self.assertRaises(ValueError):
                            self.verify(exports)
            self.gen['input_hashes'][path] = original

    def test_valid_draft_still_requires_diagnostic_algorithm_identity(self):
        # Absence of claim issues must not waive algorithm identity. The separate
        # writer tests exercise actual valid schema9 evidence/diagnostics.
        from skill import run_solar_report
        diagnostics = json.loads((self.root/'report/solar_draft_diagnostics.json').read_bytes())
        diagnostics.update(status='pass', issues=[])
        self.put('report/solar_draft_diagnostics.json', encoded(diagnostics))
        self.stages[1]['input_hashes']['report/solar_draft_diagnostics.json'] = self.hash('report/solar_draft_diagnostics.json')
        with patch.object(run_solar_report, 'draft_diagnostics', return_value=diagnostics):
            self.assertTrue(self.verify(False)['pass'])
            self.gen['input_hashes'].pop('skill/report_issue_checks.py')
            with self.assertRaises(ValueError):
                self.verify(False)

    def test_failed_database_inspection_does_not_claim_zero_credentials(self):
        from experiment import regenerate_report
        # run_state expects work/project; this fixture root serves as that project.
        private = self.root / 'report/private/test-run/generation_manifest.json'
        private.write_bytes(encoded(self.gen))
        database = self.root / self.stages[0]['private_directory'] / 'opencode_data/opencode/opencode.db'
        with closing(sqlite3.connect(database)) as db:
            db.execute("INSERT INTO credential VALUES ('test-record')")
            db.commit()
        with patch.object(regenerate_report, 'read_json', return_value=self.gen):
            # Map only the outer expected project path; all evidence paths stay real.
            class Work:
                def __truediv__(self, name):
                    self_test.assertEqual(name, 'project')
                    return self_test.root
            self_test = self
            with patch.dict('sys.modules', {'generation_provenance': provenance}):
                recorded = regenerate_report.run_state(Work())
        self.assertFalse(recorded['pass'])
        self.assertIsNone(recorded['credential_rows'])


if __name__ == '__main__':
    unittest.main()
