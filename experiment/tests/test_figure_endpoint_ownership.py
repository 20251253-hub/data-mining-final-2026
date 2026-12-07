"""Source-bound clinical endpoint joins for the two affected report figures."""

from copy import deepcopy
import csv
import json
from pathlib import Path
import unittest

from experiment import analyze
from skill import build_report_digest as digest_builder


ROOT = Path(__file__).resolve().parents[2]


def csv_rows(relative):
    with (ROOT / relative).open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))


class FigureEndpointOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.clinical = csv_rows('data/curated/clinical_evidence.csv')
        self.measures = csv_rows('data/curated/clinical_measurements.csv')
        self.ratios = csv_rows('experiment/results/tables/clinical_measurement_ratios.csv')
        digest = json.loads((ROOT / 'report/solar_evidence_digest.json').read_bytes())
        self.registry = digest['citation_registry']
        citations = {item['url']: item['id'] for item in self.registry}
        for row in self.clinical:
            row['citation_id'] = citations.get(row['source_url'], '')

    def project(self, **changes):
        ownership = analyze.alprazolam_endpoint_ownership(self.clinical)
        inputs = {'clinical': self.clinical, 'measurements': self.measures, 'ratios': self.ratios,
                  'registry': self.registry, 'alprazolam': ownership,
                  'matrix': [analyze.alprazolam_matrix_row(ownership)]}
        return digest_builder.figure_endpoint_ownership(**(inputs | changes))

    def test_numeric_panel_uses_only_e01_and_e03_is_qualitative(self):
        fig3, fig5 = (self.project()[digest_builder.REPORT_FIGURES[i]] for i in (2, 4))
        self.assertEqual([(row['measure_id'], row['evidence_id'], row['study_id'])
                          for row in fig3['ratio_endpoints']], [('M01', 'E01', 'PMID:7955810'),
                                                                ('M02', 'E01', 'PMID:7955810')])
        self.assertEqual(fig3['qualitative_comparator']['study_id'], 'DailyMed:lorazepam_N12')
        self.assertFalse(fig3['qualitative_comparator']['underlying_publication_identified'])
        self.assertEqual(fig5['endpoints'], {'pair_pk': ['E16', 'E17'], 'psychomotor': ['E17'],
                                              'genotype_pk_variability': ['E16']})
        self.assertNotEqual(fig5['studies']['E16']['study_id'], fig5['studies']['E17']['study_id'])

    def test_alprazolam_ownership_rejects_changed_source_and_sample_cardinality(self):
        for key, value in [('endpoint', 'drug concentration'), ('pmid', '12698310'),
                           ('independence_group', 'PMID:12698310'), ('n', '23'),
                           ('source_url', 'https://example.com/unrelated')]:
            changed = deepcopy(self.clinical)
            next(row for row in changed if row['evidence_id'] == 'E17')[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                analyze.alprazolam_endpoint_ownership(changed)
        e17 = next(row for row in self.clinical if row['evidence_id'] == 'E17')
        for changed in ([row for row in self.clinical if row is not e17], [*self.clinical, dict(e17)]):
            with self.assertRaises(ValueError):
                analyze.alprazolam_endpoint_ownership(changed)

    def test_numeric_ownership_rejects_measurement_mutations(self):
        for key, value in [('measure_id', 'M02'), ('evidence_id', 'E03'), ('study_id', 'DailyMed:lorazepam_N12'),
                           ('endpoint', 'separate outcome'), ('ratio_of_reported_means', '0.4')]:
            changed = deepcopy(self.ratios)
            changed[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.project(ratios=changed)

    def test_digest_rejects_endpoint_matrix_or_citation_reassignments(self):
        ownership = analyze.alprazolam_endpoint_ownership(self.clinical)
        incorrect = deepcopy(ownership)
        incorrect['endpoints']['psychomotor'] = ['E16']
        with self.assertRaises(ValueError):
            self.project(alprazolam=incorrect)
        row = analyze.alprazolam_matrix_row(ownership)
        self.assertIn('E16', row['direct_pair_PK'])
        self.assertIn('E17', row['direct_pair_PK'])
        self.assertIn('E17', row['direct_pair_cognition'])
        with self.assertRaises(ValueError):
            self.project(matrix=[{**row, 'direct_pair_cognition': 'psychomotor_change_separate_study'}])
        changed = deepcopy(self.clinical)
        next(row for row in changed if row['evidence_id'] == 'E17')['citation_id'] = '5'
        with self.assertRaises(ValueError):
            self.project(clinical=changed)
