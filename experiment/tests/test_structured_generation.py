"""Regression checks for structured source counts and follow-up design."""

import copy
import json
from pathlib import Path
import unittest

from experiment.verify_report import composer_identity_check
from skill import compose_report, compose_report_v5, compose_report_v6, compose_report_v7, compose_report_v8, compose_report_v9, run_solar_report
from experiment.tests.test_report_facts_v5 import normalize_legacy_captions


ROOT = Path(__file__).resolve().parents[2]


class StructuredGenerationTests(unittest.TestCase):
    V3_REPRODUCIBILITY = ('Solar Pro4 authored the manuscript. Run python experiment/run.py '
                          'and python experiment/visualization_v2/run.py.')

    @classmethod
    def setUpClass(cls):
        report = ROOT / 'report'
        cls.saved_content = json.loads((report / 'solar_content.json').read_bytes())
        cls.saved_document = json.loads((report / 'solar_report.json').read_bytes())
        cls.digest = json.loads((report / 'solar_evidence_digest.json').read_bytes())
        cls.registry = {item['id']: item for item in cls.digest['citation_registry']}

    def setUp(self):
        self.content = copy.deepcopy(self.saved_content)
        self.content['schema_version'] = 2
        if self.saved_content.get('schema_version') in (7, 8, 9):
            for number, title in compose_report_v7.TABLE_TITLES.items():
                self.content['sections'][number - 1]['table']['caption'] = title
        if self.saved_content.get('schema_version') in (4, 5, 6, 7, 8, 9):
            clinical = next(b for b in self.saved_document['sections'][3]['blocks'] if b['type'] == 'table')
            self.content['sections'][3]['table']['rows'] = copy.deepcopy(clinical['rows'])
        if self.saved_content.get('schema_version') in (8, 9):
            normalize_legacy_captions(self.content)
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
        if self.saved_content.get('schema_version') == 9:
            actual = compose_report_v9.compose(self.saved_content, self.digest)
        elif self.saved_content.get('schema_version') == 8:
            actual = compose_report_v8.compose(self.saved_content, self.digest)
        elif self.saved_content.get('schema_version') == 7:
            actual = compose_report_v7.compose(self.saved_content, self.digest)
        elif self.saved_content.get('schema_version') == 6:
            actual = compose_report_v6.compose(self.saved_content, self.digest)
        elif self.saved_content.get('schema_version') == 5:
            actual = compose_report_v5.compose(self.saved_content, self.digest)
        else:
            actual = compose_report.compose(self.saved_content, self.registry)
        self.assertEqual(actual, self.saved_document)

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
        for value in (5, '3', 3.0, True, None):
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

    def use_structured_clinical_rows(self):
        self.use_design_notes()
        self.content['schema_version'] = 4
        table = self.content['sections'][3]['table']
        table['columns'] = ['Study/source', 'Population and observed comparison',
                            'Observed finding', 'Interpretation limit']
        table['note'] = ''
        sources = {row['evidence_id']: row for row in compose_report.read_rows('data/curated/clinical_evidence.csv')}
        citations = {'E01': '1', 'E03': '15', 'E17': '2', 'E16': '5'}
        rows = []
        for evidence, citation in citations.items():
            source = sources[evidence]
            rows.append({
                'evidence_id': evidence, 'citation_id': citation,
                'review_scope': source['review_scope'], 'source_locator': source['source_locator'],
                'population': source['population'], 'observed_finding': source['finding'],
                'interpretation_limit': source['limitation'], 'measurements': [],
            })
        rows[0]['observed_finding'] = 'Active-metabolite exposure increased; parent peak difference was not significant.'
        rows[0]['measurements'] = [
            {'measure_id': 'M01', 'endpoint': 'apparent oral clearance', 'before': '0.40',
             'after': '0.14', 'unit': 'mL/min/kg', 'p': 'p<0.01'},
            {'measure_id': 'M02', 'endpoint': 'elimination half-life', 'before': '51',
             'after': '118', 'unit': 'hours', 'p': 'p<0.01'},
        ]
        table['rows'] = rows
        return rows

    def test_schema_four_clinical_table_checks_and_displays_each_row(self):
        rows = self.use_structured_clinical_rows()
        source = copy.deepcopy(self.content)
        doc = self.compose()
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        self.assertEqual(self.content, source)
        self.assertEqual(doc['schema_version'], 4)
        rendered = next(b for b in doc['sections'][3]['blocks'] if b['type'] == 'table')['rows']
        self.assertIn('PMID 7955810', rendered[0][0])
        self.assertIn('abstract checked', rendered[0][0])
        self.assertIn('[1]', rendered[0][0])
        self.assertIn('fluvoxamine label', rendered[1][0])
        self.assertIn(rows[1]['source_locator'], rendered[1][0])
        self.assertIn('[15]', rendered[1][0])
        self.assertIn('apparent oral clearance: 0.40 → 0.14 mL/min/kg (p<0.01)', rendered[0][2])
        self.assertIn('elimination half-life: 51 → 118 hours (p<0.01)', rendered[0][2])
        self.assertTrue(rendered[0][2].endswith(rows[0]['observed_finding']))
        self.assertEqual(rendered[1][1:], [rows[1]['population'], rows[1]['observed_finding'],
                                            rows[1]['interpretation_limit']])
        rows[0]['measurements'][0]['before'] = '0.4'
        self.assertIn('0.4 → 0.14', self.compose()['sections'][3]['blocks'][1]['rows'][0][2])

    def test_schema_four_clinical_table_cannot_swap_column_labels(self):
        self.use_structured_clinical_rows()
        columns = self.content['sections'][3]['table']['columns']
        columns[0], columns[2] = columns[2], columns[0]
        with self.assertRaisesRegex(ValueError, 'Table 3.*columns.*order'):
            self.compose()

    def test_schema_four_clinical_row_cannot_change_source_or_scope(self):
        for index, field, wrong, error in [
            (0, 'citation_id', '15', 'citation_id'),
            (1, 'review_scope', 'abstract_checked', 'review_scope'),
            (2, 'source_locator', 'Abstract: control versus concurrent fluvoxamine', 'source_locator'),
            (3, 'evidence_id', 'E17', 'evidence_id'),
        ]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, error):
                self.setUp()
                rows = self.use_structured_clinical_rows()
                rows[index][field] = wrong
                self.compose()

    def test_schema_four_measurement_cannot_move_directions_units_or_p_values(self):
        for index, fields, error in [
            (0, {'before': '0.14', 'after': '0.40'}, 'M01.*before'),
            (0, {'endpoint': 'elimination half-life', 'unit': 'hours'}, 'M01.*endpoint'),
            (1, {'unit': 'mL/min/kg'}, 'M02.*unit'),
            (1, {'p': 'p<0.05'}, 'M02.*p'),
            (1, {'p': ''}, 'M02.*p'),
            (1, {'measure_id': 'M01'}, 'measure_id'),
        ]:
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, error):
                self.setUp()
                rows = self.use_structured_clinical_rows()
                rows[0]['measurements'][index].update(fields)
                self.compose()

    def test_schema_four_composer_hash_cannot_use_legacy_recomposition(self):
        recorded = '1' * 64
        current = '2' * 64
        self.assertEqual(composer_identity_check(4, recorded, current),
                         ('fresh_composition_code_hash', False, None))
        self.assertEqual(composer_identity_check(4, current, current),
                         ('fresh_composition_code_hash', True, None))
        name, passed, detail = composer_identity_check(3, recorded, current)
        self.assertEqual(name, 'legacy_composer_hash_recorded')
        self.assertTrue(passed)
        self.assertFalse(detail['original_composer_verified'])
        self.assertEqual(detail['recomposition'], 'current code')
        self.assertFalse(composer_identity_check(3, None, current)[1])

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
