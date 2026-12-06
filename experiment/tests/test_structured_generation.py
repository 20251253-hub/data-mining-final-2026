"""Regression checks for structured source counts and follow-up design."""

import copy
import json
from pathlib import Path
import unittest

from skill import compose_report, run_solar_report


ROOT = Path(__file__).resolve().parents[2]


class StructuredGenerationTests(unittest.TestCase):
    V3_REPRODUCIBILITY = ('Solar Pro4 authored the manuscript. Run python experiment/run.py '
                          'and python experiment/visualization_v2/run.py.')

    @classmethod
    def setUpClass(cls):
        report = ROOT / 'report'
        cls.saved_content = json.loads((report / 'solar_content.json').read_bytes())
        cls.saved_document = json.loads((report / 'solar_report.json').read_bytes())
        digest = json.loads((report / 'solar_evidence_digest.json').read_bytes())
        cls.registry = {item['id']: item for item in digest['citation_registry']}

    def setUp(self):
        self.content = copy.deepcopy(self.saved_content)
        self.content['schema_version'] = 2
        section1, section2 = self.content['sections'][:2]
        section1['table']['note'] = 'Classroom counts (Yellow List: 197 rows; Green List: 176 rows).'
        section2['table']['columns'] = ['Source', 'Extracted information', 'Connection or use']
        section2['table']['rows'] = [
            {'source': source, 'measures': [{'count': count, 'unit': unit} for count, unit in measures],
             'connection': 'Fixture description of the connection.', 'citation_ids': identifiers}
            for source, measures, identifiers in (
                ('Classroom crosswalk', [(373, 'list rows')], ['23', '24']),
                ('PubChem', [(8, 'chemical forms')], ['16']),
                ('ChEMBL', [(820, 'human-target binding and functional records')], ['17']),
                ('UniProt', [(11, 'reviewed human proteins')], ['18']),
                ('Reactome', [(19, 'membership rows'), (16, 'distinct pathways')], ['19']),
                ('Open Targets', [(302, 'OCD evidence records')], ['20']),
                ('ClinPGx', [(3, 'drug-gene annotations')], ['21']),
                ('CPIC', [(12, 'drug-gene pair records')], ['22']),
                ('PubMed', [(14, 'publication metadata records'), (3, 'guidelines')], ['25']),
                ('DailyMed', [(4, 'curated evidence records'), (1, 'product label')], ['15']),
            )
        ]
        self.conclusion = self.content['sections'][5]
        self.conclusion.pop('design_notes', None)
        self.conclusion['paragraphs'] = [
            {'text': 'Fixture synthesis.', 'citation_ids': []},
            {'text': 'Fixture interpretation.', 'citation_ids': []},
            {'text': 'Fixture reproducibility.', 'citation_ids': []},
        ]
        self.conclusion['design'] = {
            'status': 'untested observational design',
            'population': 'psychiatric outpatients',
            'index_event': 'new clinically recorded fluvoxamine prescription',
            'group_a': 'existing diazepam users',
            'group_b': 'existing lorazepam users',
            'outcome': 'standardized psychomotor performance',
            'window_days': 14,
            'greater_deterioration_in': 'group_a',
        }

    def compose(self):
        return compose_report.compose(self.content, self.registry)

    def source_row(self, name):
        return next(row for row in self.content['sections'][1]['table']['rows'] if row['source'] == name)

    def test_saved_report_recomposes_without_changes(self):
        self.assertEqual(compose_report.compose(self.saved_content, self.registry), self.saved_document)

    def test_fresh_design_and_counts_are_visible_in_the_render_source(self):
        snapshot = copy.deepcopy(self.content)
        doc = self.compose()
        self.assertEqual(self.content, snapshot)
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        self.assertEqual(doc['schema_version'], 2)
        paragraphs = [block['text'] for block in doc['sections'][5]['blocks']]
        self.assertEqual(paragraphs[0], 'Fixture synthesis.')
        self.assertEqual(paragraphs[2:], ['Fixture interpretation.', 'Fixture reproducibility.'])
        self.assertIn('untested observational design', paragraphs[1])
        self.assertIn('Population: psychiatric outpatients.', paragraphs[1])
        self.assertIn('A, existing diazepam users; B, existing lorazepam users.', paragraphs[1])
        self.assertIn('Index event in both groups: new clinically recorded fluvoxamine prescription.', paragraphs[1])
        self.assertIn('Outcome: standardized psychomotor performance.', paragraphs[1])
        self.assertIn('first 14 days after the index event', paragraphs[1])
        self.assertIn('Predicted greater deterioration: existing diazepam users.', paragraphs[1])
        source_table = next(block for block in doc['sections'][1]['blocks'] if block['type'] == 'table')
        daily_med = next(row for row in source_table['rows'] if row[0] == 'DailyMed')
        self.assertEqual(daily_med[1], '4 curated evidence records; 1 product label')
        self.assertEqual(daily_med[2], 'Fixture description of the connection. [15]')

    def test_unknown_or_noninteger_schema_is_rejected(self):
        for value in (4, '3', 3.0, True, None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'schema_version'):
                self.content['schema_version'] = value
                self.compose()

    def test_swapped_crosswalk_counts_are_rejected(self):
        self.content['sections'][0]['table']['note'] = 'Yellow List: 176 rows; Green List: 197 rows.'
        with self.assertRaisesRegex(ValueError, 'Table 1 note'):
            self.compose()

    def test_wrong_or_mislabelled_source_units_are_rejected(self):
        row = self.source_row('DailyMed')
        for measures in (
                [{'count': 4, 'unit': 'product label'}],
                [{'count': 4, 'unit': 'curated sections'}, {'count': 1, 'unit': 'product label'}],
                [{'count': 1, 'unit': 'curated evidence records'}, {'count': 4, 'unit': 'product label'}],
        ):
            with self.subTest(measures=measures), self.assertRaisesRegex(ValueError, 'DailyMed counts or units'):
                row['measures'] = measures
                self.compose()

    def test_wrong_secondary_source_count_is_rejected(self):
        self.source_row('Reactome')['measures'][1]['count'] = 19
        with self.assertRaisesRegex(ValueError, 'Reactome counts or units'):
            self.compose()

    def test_comparator_direction_and_common_index_cannot_drift(self):
        design = self.conclusion['design']
        for key, wrong in (
                ('group_a', 'existing lorazepam users'),
                ('group_b', 'new fluvoxamine users'),
                ('index_event', 'new fluvoxamine prescription in group A only'),
                ('greater_deterioration_in', 'group_b'),
                ('window_days', '14'),
        ):
            original = design[key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                design[key] = wrong
                self.compose()
            design[key] = original

    def test_missing_or_extra_design_field_is_rejected(self):
        design = self.conclusion['design']
        design['comparison_group_c'] = design.pop('group_b')
        with self.assertRaisesRegex(ValueError, 'structured follow-up design fields'):
            self.compose()

    def use_design_notes(self):
        self.content['schema_version'] = 3
        del self.conclusion['paragraphs'][1]
        self.conclusion['paragraphs'][-1]['text'] = self.V3_REPRODUCIBILITY
        self.conclusion['design_notes'] = {
            'interpretation': 'Fixture interpretation.',
            'adjustment': 'Fixture adjustment.',
            'data_status': 'Fixture source status.',
        }

    def test_version_three_notes_are_visible_in_order_and_unchanged(self):
        self.use_design_notes()
        original = copy.deepcopy(self.content)
        doc = self.compose()
        self.assertEqual(self.content, original)
        self.assertEqual(doc['schema_version'], 3)
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        paragraphs = [block['text'] for block in doc['sections'][5]['blocks']]
        self.assertEqual(len(paragraphs), 4)
        self.assertEqual(paragraphs[0], 'Fixture synthesis.')
        self.assertIn('Predicted greater deterioration: existing diazepam users.', paragraphs[1])
        self.assertEqual(paragraphs[2], 'Fixture source status. Fixture adjustment. Fixture interpretation.')
        self.assertEqual(paragraphs[3], self.V3_REPRODUCIBILITY)

    def test_version_three_rejects_the_former_free_text_design_paragraph(self):
        self.use_design_notes()
        self.conclusion['paragraphs'].insert(1, {'text': 'Duplicate design.', 'citation_ids': []})
        with self.assertRaisesRegex(ValueError, 'exactly two paragraphs'):
            self.compose()

    def test_version_three_rejects_missing_and_extra_design_notes(self):
        self.use_design_notes()
        notes = self.conclusion['design_notes']
        for unaccepted in (None, {'adjustment': notes['adjustment']}, {**notes, 'reference': 'Fixture extra.'}):
            with self.subTest(unaccepted=unaccepted), self.assertRaisesRegex(ValueError, 'design_notes requires'):
                self.conclusion['design_notes'] = unaccepted
                self.compose()

    def test_version_three_rejects_overlong_design_notes(self):
        self.use_design_notes()
        self.conclusion['design_notes']['adjustment'] = ' '.join(['Fixture'] * 81) + '.'
        with self.assertRaisesRegex(ValueError, 'at most 85 words'):
            self.compose()

    def test_fresh_clinical_table_note_stays_empty_without_changing_replay(self):
        self.use_design_notes()
        table = self.content['sections'][3]['table']
        for note in [
            'Reported means and p-values are included without invented error bars.',
            'The four studies were reviewed at an abstract-checked scope.',
        ]:
            with self.subTest(note=note), self.assertRaisesRegex(ValueError, 'Table 3 notes must be empty'):
                table['note'] = note
                run_solar_report.validate_fresh_clinical_table_note(self.content)
        self.assertEqual(self.compose()['sections'][3]['blocks'][1]['note'], table['note'])
        table['note'] = ''
        run_solar_report.validate_fresh_clinical_table_note(self.content)
        self.assertNotIn('note', self.compose()['sections'][3]['blocks'][1])

    def test_reported_scope_cannot_be_changed_to_nonmeasurement(self):
        for phrase in ('This motivates follow-up, but the included studies do not measure clinical harm incidence.',
                       'Clinical harm incidence was not measured.'):
            with self.subTest(phrase=phrase), self.assertRaisesRegex(ValueError, 'whether it was measured'):
                run_solar_report.validate_claim_boundaries(phrase)
        run_solar_report.validate_claim_boundaries('Clinical harm incidence was not reported.')
        run_solar_report.validate_claim_boundaries('It is unclear whether clinical harm incidence was not measured.')

    def test_design_instruction_about_instructor_does_not_belong_in_report(self):
        with self.assertRaisesRegex(ValueError, 'Writing instructions leaked'):
            run_solar_report.validate_claim_boundaries('The design is not an instructor requirement.')
