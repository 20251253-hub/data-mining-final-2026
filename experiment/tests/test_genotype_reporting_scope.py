"""Regression checks for reviewed genotype reporting versus whole-study knowledge."""

from copy import deepcopy
import csv
import json
from pathlib import Path
import unittest

from skill import build_report_digest as digest_builder


ROOT = Path(__file__).resolve().parents[2]


class GenotypeReportingScopeTests(unittest.TestCase):
    def setUp(self):
        with (ROOT / 'data/curated/clinical_evidence.csv').open(encoding='utf-8-sig', newline='') as source:
            self.clinical = list(csv.DictReader(source))
        self.registry = json.loads((ROOT / 'report/solar_evidence_digest.json').read_bytes())['citation_registry']
        citations = {item['url']: item['id'] for item in self.registry}
        for row in self.clinical:
            row['citation_id'] = citations.get(row['source_url'], '')

    def test_not_reported_does_not_establish_whole_study_nonmeasurement(self):
        original = deepcopy(self.clinical)
        result = digest_builder.genotype_reporting_scope(self.clinical, self.registry)
        self.assertEqual(result.keys(), {'E01', 'E03', 'E16', 'E17'})
        for evidence_id in ('E01', 'E03', 'E17'):
            self.assertEqual(result[evidence_id]['genotype_measured'], 'not_reported')
            self.assertEqual(result[evidence_id]['whole_study_genotype_measurement'], 'unknown')
        self.assertEqual(result['E16']['genotype_measured'], 'yes')
        self.assertEqual(result['E16']['whole_study_genotype_measurement'], 'observed')
        self.assertEqual((result['E03']['pmid'], result['E03']['study_id']), ('', 'DailyMed:lorazepam_N12'))
        self.assertEqual({key: value['n'] for key, value in result.items()}, {'E01': 8, 'E03': 12, 'E16': 23, 'E17': 60})
        self.assertEqual(self.clinical, original)
        self.assertEqual(digest_builder.figure3_source_scope(self.clinical)['E03']['whole_study_measurement'], 'unknown')

    def test_expected_reporting_status_and_source_facts_are_checked(self):
        mutations = {
            'genotype_measured': 'no', 'review_scope': 'abstract_checked', 'source_locator': 'SPL section 7.3',
            'source_url': 'https://example.org/other-label', 'pmid': '7955810',
            'independence_group': 'PMID:7955810', 'n': '8', 'citation_id': '1',
        }
        for key, value in mutations.items():
            rows = deepcopy(self.clinical)
            next(row for row in rows if row['evidence_id'] == 'E03')[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'E03'):
                digest_builder.genotype_reporting_scope(rows, self.registry)
        rows = deepcopy(self.clinical)
        next(row for row in rows if row['evidence_id'] == 'E16')['genotype_measured'] = 'not_reported'
        with self.assertRaisesRegex(ValueError, 'E16'):
            digest_builder.genotype_reporting_scope(rows, self.registry)

    def test_missing_duplicate_and_wrong_citation_mappings_are_rejected(self):
        original = next(row for row in self.clinical if row['evidence_id'] == 'E17')
        for rows in ([row for row in self.clinical if row is not original], [*self.clinical, dict(original)]):
            with self.assertRaisesRegex(ValueError, 'unique clinical rows'):
                digest_builder.genotype_reporting_scope(rows, self.registry)
        for key, value in (('pmid', '12698310'), ('url', 'https://pubmed.ncbi.nlm.nih.gov/12698310/')):
            registry = deepcopy(self.registry)
            next(row for row in registry if row['id'] == '2')[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'E17 citation'):
                digest_builder.genotype_reporting_scope(self.clinical, registry)
