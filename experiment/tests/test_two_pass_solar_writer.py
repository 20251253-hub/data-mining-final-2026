"""The writer accepts correct authored caption forms and binds evidence meaning."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from experiment.tests.test_clinical_context_v9 import fixture_digest, synthetic_content
from skill import compose_report_v7, compose_report_v8, generation_provenance, run_solar_report


def legacy_fixture():
    digest = fixture_digest()
    content = synthetic_content(7, digest)
    row = next(row for row in content['sections'][1]['table']['rows'] if row['source'] == 'CPIC')
    row['connection'] = 'Recorded drug–gene pairs and linked guideline evidence where available'
    return content, digest


class TwoPassSolarWriterTests(unittest.TestCase):
    def test_adapter_preserves_numbered_caption_and_verified_suffix(self):
        legacy, digest = legacy_fixture()
        baseline = compose_report_v7.compose(legacy, digest)
        candidate = deepcopy(legacy)
        candidate['schema_version'] = 8
        prefixes = ('Figure 1  ', 'Figure 2: ', 'Figure 3. ')
        for section, prefix in zip(candidate['sections'][1:4], prefixes, strict=True):
            item = section['figures'][0]
            item['caption'] = prefix + item['caption']
        untouched = deepcopy(candidate)
        result = compose_report_v8.compose(candidate, digest)
        rendered = lambda doc: [block['caption'] for section in doc['sections']
                                for block in section['blocks'] if block['type'] == 'figure']
        expected = [prefix + caption.split('. ', 1)[1]
                    for prefix, caption in zip(prefixes, rendered(baseline)[:3], strict=True)]
        self.assertEqual(rendered(result), expected + rendered(baseline)[3:])
        self.assertEqual(candidate, untouched)

    def test_invalid_explicit_labels_do_not_get_rewritten_as_unlabeled(self):
        for caption in ('Figure 2. Description', 'Figure 1:', 'Figure 1. [1]',
                        'Figure 1. Figure 1 shows data', 'Figure 1a shows data'):
            with self.subTest(caption=caption), self.assertRaises(ValueError):
                compose_report_v8.figure_caption_body(caption, 1)
        self.assertEqual(compose_report_v8.figure_caption_body('Figure 1 shows data', 1), 'shows data')
        self.assertIsNone(compose_report_v8.figure_caption_body('Selected compound identifiers', 1))

    def test_rendered_complete_numbered_caption_is_not_double_numbered(self):
        content, digest = legacy_fixture()
        doc = compose_report_v7.compose(content, digest)
        doc['schema_version'] = 8
        figure = next(b for b in doc['sections'][1]['blocks'] if b['type'] == 'figure')
        figure['caption'] = 'Figure 1 shows ' + figure['caption'].removeprefix('Figure 1. ')
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_fresh_cpic_membership_does_not_confirm_actionability(self):
        content, digest = legacy_fixture()
        candidate = deepcopy(content)
        row = next(row for row in candidate['sections'][1]['table']['rows'] if row['source'] == 'CPIC')
        candidate['schema_version'] = 8
        for statement in ('Drug-gene pair records confirm guideline scope and actionability',
                          'Drug-gene pairs confirm guideline scope and actionability.',
                          'Whether CPIC pairs confirm actionability is clear.',
                          'Whether CPIC pairs confirm actionability is unresolved. CPIC pairs confirm actionability.'):
            with self.subTest(statement=statement):
                row['connection'] = statement
                doc = compose_report_v8.compose(candidate, digest)
                with self.assertRaisesRegex(ValueError, 'CPIC pair'):
                    run_solar_report.validate_fresh_response(candidate, doc)

    def test_cpic_denial_and_applicable_guideline_are_allowed(self):
        content, digest = legacy_fixture()
        content['schema_version'] = 8
        row = next(row for row in content['sections'][1]['table']['rows'] if row['source'] == 'CPIC')
        for statement in ('CPIC pair records do not establish clinical actionability.',
                          'The guideline supports a fluvoxamine CYP2D6 recommendation.',
                          'It is incorrect to claim that CPIC pair records confirm actionability.',
                          'Whether CPIC pairs confirm actionability is unresolved.'):
            with self.subTest(statement=statement):
                row['connection'] = statement
                doc = compose_report_v8.compose(content, digest)
                run_solar_report.validate_fresh_response(content, doc)

    def test_draft_diagnostics_bind_verified_inputs_and_leave_raw_untouched(self):
        digest = fixture_digest()
        content = synthetic_content(9, digest)
        frozen = run_solar_report.json_bytes(digest)
        for raw, status in ((b'{broken', 'invalid_json'), (b'{}', 'invalid_report'),
                            (run_solar_report.json_bytes(synthetic_content(8, digest)), 'invalid_report'),
                            (run_solar_report.json_bytes(content), 'pass')):
            with self.subTest(status=status):
                result = run_solar_report.draft_diagnostics(raw, frozen)
                self.assertEqual(result['status'], status)
                self.assertEqual(result['draft_sha256'], hashlib.sha256(raw).hexdigest())
                self.assertEqual(result['digest_sha256'], hashlib.sha256(frozen).hexdigest())
                self.assertEqual(run_solar_report.json_bytes(result),
                                 run_solar_report.json_bytes(run_solar_report.draft_diagnostics(raw, frozen)))

    def test_authenticated_invalid_draft_still_runs_one_final_stage(self):
        malformed = b'```json\n{}'
        frozen = b'{}'
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'report').mkdir()
            save_manifest = Mock()

            def staged_response(cli, run, name, timeout, workflow, save):
                if name == 'draft':
                    return malformed, {}
                self.assertEqual((root / 'report/solar_draft.txt').read_bytes(), malformed)
                diagnostics = (root / 'report/solar_draft_diagnostics.json').read_bytes()
                self.assertEqual(json.loads(diagnostics), run_solar_report.draft_diagnostics(malformed, frozen))
                return b'final', {'tokens': 1}

            with patch.object(run_solar_report, 'ROOT', root), patch.object(
                    run_solar_report, 'run_solar_stage', side_effect=staged_response) as stage:
                final = run_solar_report.draft_then_final('cli', root, 10, {}, frozen, save_manifest)
            self.assertEqual(final, (b'final', {'tokens': 1}))
            self.assertEqual([call.args[2] for call in stage.call_args_list], ['draft', 'final'])

    def test_failed_authentication_stops_before_draft_promotion_or_final(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'report').mkdir()
            with patch.object(run_solar_report, 'ROOT', root), patch.object(
                    run_solar_report, 'run_solar_stage', side_effect=ValueError('Provider mismatch')) as stage:
                with self.assertRaisesRegex(ValueError, 'Provider mismatch'):
                    run_solar_report.draft_then_final('cli', root, 10, {}, b'{}', Mock())
            self.assertEqual([call.args[2] for call in stage.call_args_list], ['draft'])
            self.assertEqual(list((root / 'report').iterdir()), [])

    def test_real_stage_launcher_isolates_runs_signals_and_keeps_exact_snapshots(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            run = root / 'report/private/test'
            run.mkdir(parents=True)
            (root / 'skill').mkdir()
            for relative in generation_provenance.STAGE_INPUTS['final'][:-2]:
                (root / relative).write_bytes(b'{}')
            workflow = {'stages': [], 'model_attempts_started': 0}
            calls = []
            recorded = []

            def shell(command, **kwargs):
                data_home = Path(kwargs['env']['XDG_DATA_HOME'])
                name = data_home.parent.name
                session = f'ses_{name}'
                calls.append((command, kwargs['env']))
                if command[1] == 'run':
                    self.assertEqual(recorded[-1]['stages'][-1]['status'], 'started')
                    kwargs['stdout'].write(json.dumps({'sessionID': session}).encode() + b'\n')
                    return SimpleNamespace(returncode=0)
                self.assertEqual(command, ['cli', 'session', 'export', session, '--standalone'])
                self.assertEqual(kwargs['env'], calls[-2][1])
                export = {'info': {'id': session}, 'messages': [
                    {'type': 'assistant', 'finish': 'stop', 'model': {'providerID': 'upstage', 'id': 'solar-pro4'},
                     'content': [{'type': 'text', 'text': '{broken' if name == 'draft' else '{}'}]},
                ]}
                return SimpleNamespace(returncode=0, stdout=json.dumps(export).encode(), stderr=b'')

            with patch.object(run_solar_report, 'ROOT', root), patch.object(
                    run_solar_report.subprocess, 'run', side_effect=shell), patch.object(
                    generation_provenance, 'verify_private_stage') as verify:
                draft_and_final = run_solar_report.draft_then_final(
                    'cli', run, 10, workflow, b'{}', lambda: recorded.append(deepcopy(workflow)),
                )
            self.assertEqual(draft_and_final, (b'{}', {'id': 'ses_final'}))
            self.assertEqual(workflow['model_attempts_started'], 2)
            self.assertEqual(verify.call_count, 2)
            self.assertEqual([stage['status'] for stage in workflow['stages']], ['verified', 'verified'])
            self.assertEqual(len(recorded), 4)
            self.assertNotEqual(calls[0][1]['XDG_DATA_HOME'], calls[2][1]['XDG_DATA_HOME'])
            for authoring, stage in zip(calls[::2], workflow['stages'], strict=True):
                command, env = authoring
                name = stage['name']
                self.assertEqual(command[-1], generation_provenance.STAGE_INSTRUCTIONS[name])
                self.assertEqual(command.count('--file'), len(generation_provenance.STAGE_INPUTS[name]))
                for kind in ('config', 'data', 'cache', 'state'):
                    self.assertEqual(Path(env[f'XDG_{kind.upper()}_HOME']), run / name / f'opencode_{kind}')
                for relative in generation_provenance.STAGE_INPUTS[name]:
                    snapshot = run / name / 'inputs' / relative
                    self.assertEqual(snapshot.read_bytes(), (root / relative).read_bytes())
