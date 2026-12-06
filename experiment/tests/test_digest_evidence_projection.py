"""Keep model-facing facts separate from stored drafting directions."""

import csv
import hashlib
import json
from pathlib import Path
import unittest

from skill.build_report_digest import build_digest


ROOT = Path(__file__).resolve().parents[2]


def source_rows(relative_path):
    with (ROOT / relative_path).open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))


class DigestEvidenceProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.digest = build_digest()

    def assert_source_bound(self, path):
        digest = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        self.assertEqual(self.digest['source_hashes'][path], digest)

    def test_measurement_and_ratio_projection_keeps_source_values_and_abstract_scope(self):
        paths = {
            'clinical_measurements': 'data/curated/clinical_measurements.csv',
            'clinical_measurement_ratios': 'experiment/results/tables/clinical_measurement_ratios.csv',
        }
        for name, path in paths.items():
            with self.subTest(table=name):
                self.assert_source_bound(path)
                original = source_rows(path)
                projected = self.digest['tables'][name]
                self.assertEqual([row['measure_id'] for row in projected], ['M01', 'M02'])
                self.assertEqual(
                    [{key: value for key, value in row.items() if key != 'uncertainty'} for row in projected],
                    [{key: value for key, value in row.items() if key != 'uncertainty'} for row in original],
                )
                for stored, sent in zip(original, projected, strict=True):
                    self.assertIn('do not invent error bars', stored['uncertainty'])
                    self.assertNotIn('invent', sent['uncertainty'])
                    self.assertIn('included abstract', sent['uncertainty'])
                    self.assertIn('Confidence intervals and standard deviations', sent['uncertainty'])

    def test_source_bound_scope_facts_distinguish_four_analytical_units(self):
        scope = self.digest['analysis_scope_facts']
        self.assertEqual(set(scope), {
            'identity_correspondence', 'strict_assay_eligibility', 'screened_target_coverage', 'clinical_claim_support',
        })
        self.assertEqual(len({fact['unit'] for fact in scope.values()}), 4)
        for fact in scope.values():
            self.assertTrue(fact['check'] and fact['scope_limit'])
            self.assertTrue(fact['source_tables'])
            for path in fact['source_tables']:
                self.assert_source_bound(path)
                self.assertTrue(source_rows(path))
        self.assertIn('individually assayed', scope['strict_assay_eligibility']['unit'])
        self.assertIn('source exclusion was not tested', scope['identity_correspondence']['scope_limit'])
        self.assertIn('inactive records', scope['screened_target_coverage']['scope_limit'])
        self.assertIn('no new effect estimate', scope['clinical_claim_support']['scope_limit'])

    def test_selected_clinical_limitations_keep_evidence_boundaries(self):
        path = 'data/curated/clinical_evidence.csv'
        self.assert_source_bound(path)
        stored = {row['evidence_id']: row for row in source_rows(path)}
        sent = {row['evidence_id']: row for row in self.digest['clinical_evidence']}
        for evidence_id in ('E13', 'E17'):
            with self.subTest(evidence_id=evidence_id):
                self.assertEqual(sent[evidence_id]['source_locator'], stored[evidence_id]['source_locator'])
                self.assertEqual(sent[evidence_id]['review_scope'], stored[evidence_id]['review_scope'])
                self.assertEqual(sent[evidence_id]['finding'], stored[evidence_id]['finding'])
        self.assertIn('do not establish human exposure', sent['E13']['limitation'])
        self.assertNotIn('must not be extrapolated', sent['E13']['limitation'])
        self.assertIn('different participants', sent['E17']['limitation'])
        self.assertIn('abstract does not report clinical outcomes by genotype', sent['E17']['limitation'])
        self.assertNotIn('Do not pool', sent['E17']['limitation'])
        projected_ids = set()
        for evidence_id, row in stored.items():
            actual = sent[evidence_id]
            self.assertEqual(actual['source_locator'], row['source_locator'])
            self.assertEqual(actual['review_scope'], row['review_scope'])
            if actual['comparison_design'] != row['comparison_design']:
                projected_ids.add(evidence_id)
                self.assertEqual(actual['comparison_design'], '')
        self.assertEqual(projected_ids, {f'E{i:02}' for i in range(6, 16)})
        self.assertNotIn('See source_locator', json.dumps(sent))

    def test_figure_layout_instruction_stays_in_its_original_manifest(self):
        path = 'experiment/visualization_v2/output/sensitivity_manifest.json'
        self.assert_source_bound(path)
        stored = json.loads((ROOT / path).read_bytes())
        sent = next(
            figure['manifest'] for figure in self.digest['additional_figures']
            if figure['path'].endswith('07_data_selection_sensitivity.png')
        )
        self.assertIn('report_layout_note', stored['rendering'])
        self.assertNotIn('report_layout_note', sent['rendering'])
        self.assertTrue(any('Each context count belongs to one profile' in text for text in sent['transformations']))
        self.assertTrue(any('sums its per-drug record counts' in text for text in sent['transformations']))
        self.assertTrue(any('labels the minimum for each pair' in text for text in sent['transformations']))
        for instruction in ('never sum', 'Show every', 'Sum per-drug'):
            self.assertFalse(any(instruction in text for text in sent['transformations']))
        self.assertEqual(stored['input_sha256'], sent['input_sha256'])
        self.assertEqual(stored['output_sha256'], sent['output_sha256'])
