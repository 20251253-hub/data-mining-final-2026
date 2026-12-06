"""Regression checks for mandatory visible facts and composition provenance."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiment import regenerate_report
from skill import compose_report, compose_report_v5, run_solar_report


ROOT = Path(__file__).resolve().parents[2]
FACTS = {
    'ot_ids': {'queried': 12, 'matched': 11, 'no_return': 1},
    'strict_filter': {
        'endpoints': ['Ki', 'Kd', 'IC50', 'EC50'], 'relation': '=', 'unit': 'nM',
        'positive_only': True, 'allowed_validity': ['', 'Manually validated'],
        'exclude_potential_duplicates': True,
    },
    'e01_design': {'evidence_id': 'E01', 'comparison_design':
        'Within-person control versus single diazepam administration during repeated fluvoxamine treatment.'},
    'identity_scope': {
        'incb_pubchem': ['alprazolam', 'codeine', 'diazepam', 'lorazepam', 'methadone', 'methylphenidate'],
        'chembl': ['diazepam', 'fluvoxamine', 'lorazepam'], 'external_partner': 'fluvoxamine',
    },
}


class ReportFactsTests(unittest.TestCase):
    def setUp(self):
        report = ROOT / 'report'
        self.content = json.loads((report / 'solar_content.json').read_bytes())
        self.digest = json.loads((report / 'solar_evidence_digest.json').read_bytes())
        self.digest['report_facts'] = deepcopy(FACTS)
        self.content.update(schema_version=5, facts=deepcopy(FACTS))
        for paragraph in self.content['sections'][3]['paragraphs']:
            paragraph['text'] = paragraph['text'].replace('the lorazepam label', 'the fluvoxamine label')

    def test_only_four_fact_locations_change_from_core_composition(self):
        baseline = deepcopy(self.content)
        baseline.pop('facts')
        baseline['schema_version'] = 4
        registry = {row['id']: row for row in self.digest['citation_registry']}
        original = compose_report.compose(baseline, registry)
        snapshot = deepcopy(self.content)
        doc = compose_report_v5.compose(self.content, self.digest)
        self.assertEqual(snapshot, self.content)
        run_solar_report.validate_fresh_response(self.content, doc)
        expected = deepcopy(original)
        expected['schema_version'] = 5
        for index, kind, field, row_name, column, fragment in (
            (1, 'table', 'rows', 'Open Targets', 1, '12 queried Ensembl IDs'),
            (2, 'figure', 'caption', None, None, 'Manually validated'),
            (3, 'table', 'rows', 'E01;', 1, FACTS['e01_design']['comparison_design']),
            (5, 'paragraph', 'text', None, None, 'ChEMBL: diazepam, fluvoxamine, lorazepam'),
        ):
            block = next(b for b in doc['sections'][index]['blocks'] if b['type'] == kind)
            previous = next(b for b in expected['sections'][index]['blocks'] if b['type'] == kind)
            if row_name is None:
                self.assertIn(fragment, block[field])
                self.assertIn(previous[field], block[field])
                previous[field] = block[field]
            else:
                new_row = next(row for row in block[field] if row[0].startswith(row_name))
                old_row = next(row for row in previous[field] if row[0].startswith(row_name))
                self.assertIn(fragment, new_row[column])
                self.assertIn(old_row[column], new_row[column])
                old_row[column] = new_row[column]
        self.assertEqual(doc, expected)

    def test_fact_mutations_fail_at_owning_boundary(self):
        cases = (
            ('ot_ids', 'queried', 11),
            ('ot_ids', 'matched', 12),
            ('ot_ids', 'no_return', True),
            ('strict_filter', 'relation', None),
            ('strict_filter', 'allowed_validity', ['Manually validated']),
            ('strict_filter', 'unit', 'uM'),
            ('strict_filter', 'exclude_potential_duplicates', 1),
            ('e01_design', 'comparison_design', None),
            ('e01_design', 'comparison_design', 'Parallel groups.'),
            ('identity_scope', 'chembl', ['diazepam', 'lorazepam', 'alprazolam']),
            ('identity_scope', 'chembl', ['diazepam', 'fluvoxamine', 'lorazepam', 'lorazepam']),
        )
        compose_report_v5.compose(self.content, self.digest)
        for group, key, value in cases:
            with self.subTest(group=group, key=key, value=value):
                modified = deepcopy(self.content)
                if value is None:
                    modified['facts'][group].pop(key)
                else:
                    modified['facts'][group][key] = value
                with self.assertRaisesRegex(ValueError, group):
                    compose_report_v5.compose(modified, self.digest)

    def test_canonical_render_for_correct_reordered_entities(self):
        reordered = deepcopy(self.content)
        reordered['facts']['identity_scope']['chembl'].reverse()
        self.assertEqual(compose_report_v5.compose(reordered, self.digest),
                         compose_report_v5.compose(self.content, self.digest))

    def test_fresh_observed_contradictions_are_rejected_individually(self):
        cases = (
            (1, 'The linkage of 11 proteins and the return of 12 queried IDs are not the same denominator.',
             'Open Targets'),
            (3, 'The lorazepam label description reports no significant PK interaction [15].',
             'fluvoxamine product label'),
            (5, 'Identifier correspondence confirmed record matching across INCB, PubChem, and ChEMBL for the selected anchors.',
             'limited ChEMBL'),
        )
        run_solar_report.validate_fresh_response(self.content, compose_report_v5.compose(self.content, self.digest))
        for section, mistake, error in cases:
            with self.subTest(mistake=mistake):
                content = deepcopy(self.content)
                content['sections'][section]['paragraphs'][0]['text'] += ' ' + mistake
                doc = compose_report_v5.compose(content, self.digest)
                with self.assertRaisesRegex(ValueError, error):
                    run_solar_report.validate_fresh_response(content, doc)

    def test_fresh_contradiction_controls_preserve_specific_or_negated_claims(self):
        cases = (
            (1, 'Open Targets returned 11 matches for 12 queried IDs. It did not return 12 queried IDs.'),
            (3, 'The fluvoxamine label describes the lorazepam study [15].'),
            (3, 'It would be incorrect to say the lorazepam label description reports E03 [15].'),
            (5, 'Record matching across INCB, PubChem and ChEMBL for diazepam and lorazepam supports correspondence.'),
            (5, 'We cannot establish matching across INCB, PubChem, and ChEMBL for the selected anchors.'),
        )
        for section, sentence in cases:
            with self.subTest(sentence=sentence):
                content = deepcopy(self.content)
                content['sections'][section]['paragraphs'][0]['text'] += ' ' + sentence
                run_solar_report.validate_fresh_response(content, compose_report_v5.compose(content, self.digest))

    def test_wrapper_and_core_are_both_mandatory_staged_inputs(self):
        self.assertIn('skill/compose_report_v5.py', regenerate_report.PUBLIC_CODE)
        self.assertIn('skill/compose_report.py', regenerate_report.PUBLIC_CODE)

    def test_wrapper_and_core_hashes_each_reject_tampering(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = [root / 'skill' / name for name in ('compose_report_v5.py', 'compose_report.py')]
            paths[0].parent.mkdir()
            for path in paths:
                path.write_bytes(path.name.encode())
            manifest = compose_report_v5.composition_manifest(root)
            self.assertTrue(compose_report_v5.composition_matches(root, manifest))
            for path in paths:
                with self.subTest(path=path.name):
                    original = path.read_bytes()
                    path.write_bytes(b'tampered')
                    self.assertFalse(compose_report_v5.composition_matches(root, manifest))
                    path.write_bytes(original)
            manifest.pop('fresh_composition_dependency_sha256')
            self.assertFalse(compose_report_v5.composition_matches(root, manifest))
