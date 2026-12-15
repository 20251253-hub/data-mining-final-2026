"""Regression checks for mandatory visible facts and composition provenance."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from experiment import regenerate_report
from skill import build_report_digest, compose_report, compose_report_v5, compose_report_v6, compose_report_v7, compose_report_v8, compose_report_v9, run_solar_report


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
FORMS = [
    {'source_molecule': source, 'parent_molecule': parent, 'drug': drug, 'form': form,
     'activity_records': count, 'identity_status': 'exact_full_inchikey_match'}
    for source, parent, drug, form, count in (
        ('CHEMBL12', 'CHEMBL12', 'diazepam', 'captured form', 397),
        ('CHEMBL580', 'CHEMBL580', 'lorazepam', 'captured form', 276),
        ('CHEMBL814', 'CHEMBL814', 'fluvoxamine', 'free form', 93),
        ('CHEMBL1409', 'CHEMBL814', 'fluvoxamine', 'maleate', 54),
    )
]


def normalize_legacy_captions(content):
    figures = [figure for section in content['sections'] for figure in section['figures']]
    for number, figure in enumerate(figures, 1):
        body = compose_report_v9.figure_caption_body(figure['caption'], number)
        if body is not None:
            # These fixtures exercise older composers, whose first label must be the outer one.
            figure['caption'] = f'Figure {number}. {body}'


class ReportFactsTests(unittest.TestCase):
    def setUp(self):
        report = ROOT / 'report'
        self.content = json.loads((report / 'solar_content.json').read_bytes())
        self.digest = json.loads((report / 'solar_evidence_digest.json').read_bytes())
        original_schema = self.content.get('schema_version')
        if original_schema in (7, 8, 9):
            sections = self.content['sections']
            for number, title in compose_report_v7.TABLE_TITLES.items():
                sections[number - 1]['table']['caption'] = title
            measures = compose_report.source_measures(compose_report.classroom_list_counts())
            for row in sections[1]['table']['rows']:
                row['measures'] = [{'count': count, 'unit': unit} for count, unit in measures[row['source']]]
            sections[5]['paragraphs'].append({'text': 'Fixture reproducibility.', 'citation_ids': []})
        if original_schema in (8, 9):
            normalize_legacy_captions(self.content)
        if original_schema == 9:
            for row in self.content['sections'][3]['table']['rows']:
                row['population'] = 'Synthetic population fixture'
        self.digest['report_facts'] = deepcopy(FACTS)
        self.digest['tables']['chembl_form_coverage'] = deepcopy(FORMS)
        self.content.update(schema_version=5, facts=deepcopy(FACTS))
        self.content['sections'][0]['table']['note'] = 'Yellow List: 197 rows. Green List: 176 rows.'
        ot = next(r for r in self.content['sections'][1]['table']['rows'] if r['source'] == 'Open Targets')
        ot['measures'] = [{'count': 302, 'unit': 'OCD evidence records'}]
        e01 = next(r for r in self.content['sections'][3]['table']['rows'] if r['evidence_id'] == 'E01')
        e01['population'] = '8 healthy volunteers'
        self.content['sections'][5]['paragraphs'][-1]['text'] = (
            'Solar Pro4 authored the English report. Use python experiment/run.py '
            'and python experiment/visualization_v2/run.py to reproduce the Python analysis.')
        for paragraph in self.content['sections'][3]['paragraphs']:
            paragraph['text'] = paragraph['text'].replace('the lorazepam label', 'the fluvoxamine label')

    def test_only_specified_fact_locations_change_from_core_composition(self):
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
            (1, 'table', 'rows', 'ChEMBL', 1, 'fluvoxamine 147 pooled (93 free form + 54 maleate)'),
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

    def test_correct_compact_trial_o_list_counts_preserve_surrounding_text(self):
        original = ('Identity lookup 2026-11-30 UTC. Six purposively selected INCB anchors from '
                    '373 list rows (197 Yellow, 176 Green); rows are not unique compounds.')
        candidate = deepcopy(self.content)
        candidate['sections'][0]['table']['note'] = original
        doc = compose_report_v5.compose(candidate, self.digest)
        table = next(b for b in doc['sections'][0]['blocks'] if b['type'] == 'table')
        self.assertEqual(candidate['sections'][0]['table']['note'], original)
        self.assertEqual(table['note'], original.replace(
            '(197 Yellow, 176 Green)', '(Yellow List: 197 rows; Green List: 176 rows)'))

    def test_compact_list_metadata_never_masks_wrong_missing_or_duplicate_values(self):
        cases = (
            '(176 Yellow, 197 Green)', '(176 Green, 197 Yellow)', '(197 Yellow, 176 Yellow)',
            '(197 Yellow)', '(197 Yellow, 176 Green) and (197 Yellow, 176 Green)',
            '(197 Yellow, 176 Green) and (198 Yellow)',
            '(0197 Yellow, 176 Green)',
            '(197 Yellow, 176 Green). Yellow List: 197 rows.',
            '(176 Green, 197 Yellow). Yellow List: 197 rows. Green List: 176 rows.',
        )
        for annotation in cases:
            with self.subTest(annotation=annotation):
                candidate = deepcopy(self.content)
                candidate['sections'][0]['table']['note'] = '373 list rows ' + annotation
                with self.assertRaisesRegex(ValueError, 'Table 1 note'):
                    compose_report_v5.compose(candidate, self.digest)

    def test_form_coverage_is_bound_to_the_molecules_and_the_activity_audit(self):
        digest = build_report_digest.build_digest()
        self.assertEqual(digest['tables']['chembl_form_coverage'], FORMS)
        self.assertIn('data/processed/public_molecules.csv', digest['source_hashes'])

    def test_form_coverage_rejects_tampered_source_parent_identity_and_count(self):
        coverage = deepcopy(self.digest['tables']['source_form_coverage'])
        activity = deepcopy(self.digest['tables']['activity_filter_audit'])
        molecules = [
            {'molecule_chembl_id': r['source_molecule'], 'chembl_parent_chembl_id': r['parent_molecule'],
             'pref_name': (r['drug'] + (' maleate' if r['form'] == 'maleate' else '')).upper(),
             'identity_status': r['identity_status']}
            for r in FORMS
        ]
        self.assertEqual(build_report_digest.chembl_form_coverage(molecules, coverage, activity, 820), FORMS)
        for target, key, bad in (
            (0, 'chembl_parent_chembl_id', 'CHEMBL580'),
            (0, 'identity_status', 'inexact'),
            (0, 'molecule_chembl_id', 'CHEMBL580'),
            (1, 'activity_records', '396'),
            (2, 'all_human_target_BF_records', '398'),
        ):
            with self.subTest(key=key):
                inputs = deepcopy([molecules, coverage, activity])
                inputs[target][0][key] = bad
                with self.assertRaisesRegex(ValueError, 'ChEMBL'):
                    build_report_digest.chembl_form_coverage(*inputs, 820)

    def test_fresh_o_ac50_exclusivity_variant_but_not_profile_specific_controls(self):
        wrong = 'The only comparable context appeared only when AC50 values were allowed.'
        for sentence, accepted in (
            (wrong, False),
            ('The AC50 profile has one comparable context; the flagged profile has another.', True),
            ('The only comparable context in the AC50 profile occurred when AC50 was allowed.', True),
            ('Comparing the strict and AC50-inclusive profiles, the only comparable context appeared '
             'only when AC50 values were allowed; the flagged profile had a different context.', True),
            ('Comparing the strict, AC50-inclusive, and flagged profiles, the only comparable context appeared '
             'only when AC50 values were allowed.', False),
            ('It would be incorrect to say that ' + wrong[0].lower() + wrong[1:], True),
            ('The wording "' + wrong.rstrip('.') + '" ignores the separate flagged profile.', True),
        ):
            with self.subTest(sentence=sentence):
                candidate = deepcopy(self.content)
                candidate['abstract'] += ' ' + sentence
                composed = compose_report_v5.compose(candidate, self.digest)
                if accepted:
                    run_solar_report.validate_fresh_response(candidate, composed)
                else:
                    with self.assertRaisesRegex(ValueError, 'AC50-inclusive profile'):
                        run_solar_report.validate_fresh_response(candidate, composed)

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

    def test_redundant_verified_open_targets_measure_keeps_only_one_display(self):
        with_extra = deepcopy(self.content)
        row = next(r for r in with_extra['sections'][1]['table']['rows'] if r['source'] == 'Open Targets')
        row['measures'].append({'count': 12, 'unit': 'queried Ensembl IDs'})
        snapshot = deepcopy(with_extra)
        self.assertEqual(compose_report_v5.compose(with_extra, self.digest),
                         compose_report_v5.compose(self.content, self.digest))
        self.assertEqual(with_extra, snapshot)

    def test_other_open_targets_measure_variants_stay_invalid(self):
        correct = {'count': 12, 'unit': 'queried Ensembl IDs'}
        cases = (
            [{'count': 11, 'unit': correct['unit']}],
            [{'count': 12.0, 'unit': correct['unit']}],
            [{'count': 12, 'unit': 'returned Ensembl IDs'}],
            [{**correct, 'extra': True}],
            [correct, correct],
        )
        for extras in cases:
            with self.subTest(extras=extras):
                content = deepcopy(self.content)
                row = next(r for r in content['sections'][1]['table']['rows'] if r['source'] == 'Open Targets')
                row['measures'].extend(extras)
                with self.assertRaisesRegex(ValueError, 'Table 2'):
                    compose_report_v5.compose(content, self.digest)
        content = deepcopy(self.content)
        row = next(r for r in content['sections'][1]['table']['rows'] if r['source'] == 'Open Targets')
        row['measures'] = [correct]
        with self.assertRaisesRegex(ValueError, 'Table 2 Open Targets'):
            compose_report_v5.compose(content, self.digest)

    def test_e01_does_not_repeat_the_exact_comparison_design(self):
        content = deepcopy(self.content)
        e01 = next(r for r in content['sections'][3]['table']['rows'] if r['evidence_id'] == 'E01')
        exact_design = FACTS['e01_design']['comparison_design']
        e01['population'] = '8 healthy volunteers; ' + exact_design.lower().replace('control versus', 'control  versus').rstrip('.')
        with_design = compose_report_v5.compose(content, self.digest)
        t3 = next(b for b in with_design['sections'][3]['blocks'] if b['type'] == 'table')
        self.assertEqual(next(r[1] for r in t3['rows'] if r[0].startswith('E01;')), e01['population'])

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
        self.assertIn('skill/compose_report_v6.py', regenerate_report.PUBLIC_CODE)
        self.assertIn('skill/compose_report_v7.py', regenerate_report.PUBLIC_CODE)
        self.assertIn('skill/compose_report.py', regenerate_report.PUBLIC_CODE)

    def test_schema_seven_rejects_internal_project_keys_in_visible_fields(self):
        content, digest = self.schema_seven_fixture()
        doc = compose_report_v7.compose(content, digest)
        run_solar_report.validate_fresh_response(content, doc)
        for place in ('title', 'heading', 'column', 'row', 'caption', 'note'):
            with self.subTest(place=place):
                bad = deepcopy(doc)
                source_table = next(b for b in bad['sections'][1]['blocks'] if b['type'] == 'table')
                if place == 'row':
                    source_table['rows'][2][2] += ' (chembl_form_coverage)'
                elif place == 'column':
                    source_table['columns'][2] += ' figure3_source_scope'
                elif place in ('note', 'caption'):
                    source_table[place] = source_table.get(place, 'Source scope') + ' report_facts'
                elif place == 'heading':
                    bad['sections'][5]['heading'] += ' design_notes'
                else:
                    bad['title'] += ' report_facts'
                with self.assertRaisesRegex(ValueError, 'internal project field'):
                    run_solar_report.validate_fresh_response(content, bad)

    def schema_seven_fixture(self):
        content, digest = self.schema_six_fixture()
        content['schema_version'] = 7
        sections = content['sections']
        sections[5]['paragraphs'].pop()
        for index in (0, 1, 3):
            sections[index]['table'].pop('caption')
        for row in sections[1]['table']['rows']:
            row.pop('measures')
        # Adapt the previous saved manuscript only in this synthetic fixture.
        linkage = sections[1]['paragraphs'][0]
        linkage['text'] = linkage['text'].replace('protein_disease_identifier_links', 'identifier-link results')
        return content, digest

    def test_schema_seven_renders_verified_metadata_without_mutating_research(self):
        content, digest = self.schema_seven_fixture()
        content['sections'][0]['table']['caption'] = '  '
        content['sections'][4]['paragraphs'][0]['text'] += (
            ' The clinical_precedence channel in MONDO_0008114 supplies association evidence.')
        snapshot = deepcopy(content)
        doc = compose_report_v7.compose(content, digest)
        self.assertEqual(content, snapshot)
        run_solar_report.validate_fresh_response(content, doc)
        tables = [b for section in doc['sections'] for b in section['blocks'] if b['type'] == 'table']
        self.assertEqual(len(tables), 3)
        for index, (table, title) in enumerate(zip(tables, compose_report_v7.TABLE_TITLES.values(), strict=True), 1):
            self.assertTrue(table['caption'].startswith(f'Table {index}. {title}'))
            self.assertEqual(table['caption'].count(f'Table {index}.'), 1)
        baseline_content, _ = self.schema_six_fixture()
        baseline = compose_report_v6.compose(baseline_content, digest)
        baseline_t2 = next(b for b in baseline['sections'][1]['blocks'] if b['type'] == 'table')
        self.assertEqual(tables[1]['rows'], baseline_t2['rows'])
        self.assertEqual(len(tables[1]['rows']), 10)
        footer = doc['sections'][5]['blocks'][-1]['text']
        self.assertTrue(footer.startswith(compose_report_v7.PROVENANCE_FOOTER))
        self.assertTrue(all(footer.count(command) == 1 for command in compose_report_v6.OFFLINE_REPORT_COMMANDS))
        self.assertIn(content['sections'][5]['paragraphs'][0]['text'], doc['sections'][5]['blocks'][0]['text'])

    def test_schema_seven_rejects_competing_authored_metadata(self):
        content, digest = self.schema_seven_fixture()
        for change, expected in (
            ('authored_footer', 'one authored scientific synthesis'),
            ('table_title', 'omit authored table captions'),
            ('extra_measures', 'omit authored measures'),
            ('missing_source', 'one role row for each source'),
            ('duplicate_source', 'unknown or duplicated'),
            ('wrong_source', 'unknown or duplicated'),
        ):
            with self.subTest(change=change):
                bad = deepcopy(content)
                sections = bad['sections']
                rows = sections[1]['table']['rows']
                if change == 'authored_footer':
                    sections[5]['paragraphs'].append({
                        'text': 'The structured observation design is manuscript content, not a reproduction command.',
                        'citation_ids': [],
                    })
                elif change == 'table_title':
                    sections[3]['table']['caption'] = 'A model-authored table title'
                elif change == 'extra_measures':
                    next(r for r in rows if r['source'] == 'ChEMBL')['measures'] = [
                        {'count': count, 'unit': 'records'} for count in (820, 397, 276, 93, 54, 147)]
                elif change == 'missing_source':
                    rows.pop()
                elif change == 'duplicate_source':
                    rows[0]['source'] = rows[1]['source']
                else:
                    rows[0]['source'] = 'Unverified database'
                with self.assertRaisesRegex(ValueError, expected):
                    compose_report_v7.compose(bad, digest)

    def test_schema_seven_rejects_extra_fields_in_composer_owned_locations(self):
        content, digest = self.schema_seven_fixture()
        for location, message in (
            ('table title', 'table fields'),
            ('section reproducibility', 'Section 6 fields'),
            ('synthesis note', 'synthesis paragraph fields'),
        ):
            with self.subTest(location=location):
                candidate = deepcopy(content)
                if location == 'table title':
                    candidate['sections'][3]['table']['title'] = 'Substantive model-authored title'
                elif location == 'section reproducibility':
                    candidate['sections'][5]['reproducibility'] = 'Substantive model-authored footer'
                else:
                    candidate['sections'][5]['paragraphs'][0]['note'] = 'Substantive model-authored footnote'
                with self.assertRaisesRegex(ValueError, message):
                    compose_report_v7.compose(candidate, digest)

    def test_scope_facts_distinguish_strict_contexts_and_full_screen_coverage(self):
        scope = build_report_digest.build_digest()['analysis_scope_facts']
        assay = scope['strict_assay_eligibility']['input_population']
        coverage = scope['screened_target_coverage']['input_population']
        self.assertEqual(assay, {'human_target_activity_records': 820, 'strict_eligible_records': 50,
                                  'aligned_individual_assay_contexts': 0})
        self.assertEqual(coverage, {'source_database': 'ChEMBL', 'human_target_activity_records': 820, 'inactive_records_included': True,
                                     'source_exclusions': 127})
        self.assertEqual(scope['screened_target_coverage']['exclusion_group'], {
            'unit': 'within-ChEMBL study/document group', 'key_precedence': ['PMID', 'DOI', 'ChEMBL document ID'],
        })
        self.assertEqual(scope['screened_target_coverage']['outcome_unit'], 'shared screened target IDs for each drug pair')

    def test_scope_facts_reject_inconsistent_source_population(self):
        digest = build_report_digest.build_digest()
        tables = digest['tables']
        profile_counts = {r['profile']: r['matched_contexts'] for r in tables['profile_context_counts']}
        exclusions = compose_report.read_rows('experiment/results/tables/leave_one_source_group_out.csv')
        summary = digest['analysis_summary']
        audit = tables['activity_filter_audit']
        profiles = tables['quantitative_filter_sensitivity']
        bad_exclusions = deepcopy(exclusions)
        bad_exclusions[0]['scope'] = 'quantitative_eligible'
        with self.assertRaisesRegex(ValueError, 'all screened activity records'):
            build_report_digest.analysis_scope_facts(summary, audit, profiles, profile_counts, bad_exclusions)
        bad_exclusions = deepcopy(exclusions)
        bad_exclusions[0]['excluded_source_group'] = 'DATABASE:PubChem'
        with self.assertRaisesRegex(ValueError, 'PMID, DOI or ChEMBL document'):
            build_report_digest.analysis_scope_facts(summary, audit, profiles, profile_counts, bad_exclusions)
        with self.assertRaisesRegex(ValueError, 'audit populations disagree'):
            build_report_digest.analysis_scope_facts(summary, audit, profiles,
                                                     dict(profile_counts, strict_primary='1'), exclusions)

    def test_fresh_source_removal_scope_rejects_conflation_not_static_overlap(self):
        content, digest = self.schema_seven_fixture()
        cases = (
            ('The source dependence of shared screened targets under the strict filter guided follow-up feasibility.', False),
            ('Under the strict filter, removing PMID 37468498 reduced shared screened targets.', False),
            ('Shared screened-target overlap under the strict filter depended on source-group removal.', False),
            ('Under the strict filter, static shared target overlap can be summarized without a source-removal analysis.', True),
            ('Source dependence of shared screened targets was not evaluated under the strict filter.', True),
            ('The source dependence of shared screened targets under the strict filter was not evaluated.', True),
            ('The source dependence of shared screened targets under the strict filter was not assessed.', True),
            ('Source dependence of shared screened targets under the strict filter was not tested.', True),
            ('The source dependence of shared screened targets under the strict filter was established; '
             'the clinical effect was not evaluated.', False),
            ('The source dependence of shared screened targets under the strict filter was not assessed; '
             'source dependence of shared screened targets under the strict filter was established.', False),
            ('It would be incorrect to conclude that source dependence of shared screened targets under the strict filter guided follow-up.', True),
            ('Strict filtering retained 50 records. Source removal in all 820 records changed shared screened targets.', True),
            ('Under the strict filter there were zero contexts, whereas source removal across all records changed target coverage.', True),
        )
        for sentence, accepted in cases:
            with self.subTest(sentence=sentence):
                copy = deepcopy(content)
                copy['sections'][5]['paragraphs'][0]['text'] += ' ' + sentence
                doc = compose_report_v7.compose(copy, digest)
                if accepted:
                    run_solar_report.validate_fresh_response(copy, doc)
                else:
                    with self.assertRaisesRegex(ValueError, 'all screened activity records'):
                        run_solar_report.validate_fresh_response(copy, doc)

    def test_fresh_scope_rejects_actual_writing_instruction_echoes(self):
        content, digest = self.schema_seven_fixture()
        cases = (
            (3, 'figure', 'The source-reviewed scope and availability of incidence estimates are shown as verified-range statements.'),
            (4, 'paragraph', 'These are two different relation types and should not be presented as a single pharmacogenetic finding.'),
            (2, 'paragraph', 'Clinical values and the next design belong to Sections 4 and 6.'),
        )
        for section, kind, sentence in cases:
            with self.subTest(sentence=sentence):
                copy = deepcopy(content)
                item = copy['sections'][section]['figures' if kind == 'figure' else 'paragraphs'][-1]
                item['caption' if kind == 'figure' else 'text'] += ' ' + sentence
                with self.assertRaisesRegex(ValueError, 'drafting instructions'):
                    run_solar_report.validate_fresh_response(copy, compose_report_v7.compose(copy, digest))
        content['sections'][3]['figures'][0]['caption'] += (
            ' The reported means are shown on the left. The label describes a separate comparison.')
        content['sections'][4]['paragraphs'][-1]['text'] += (
            ' CYP2C19 genotyping and pharmacological CYP3A4 inhibition represent distinct types of evidence.')
        run_solar_report.validate_fresh_response(content, compose_report_v7.compose(content, digest))

    def test_fresh_rejects_ambiguous_label_owner_and_internal_link_table_name(self):
        content, digest = self.schema_seven_fixture()
        for sentence, expected in (
            ('The lorazepam label description [15] reported no significant PK interaction.', 'fluvoxamine product label'),
            ('A separate lorazepam label study reported no significant PK interaction.', 'fluvoxamine product label'),
            ('The protein-disease linkage uses the table protein_disease_identifier_links [18,20].', 'internal project field'),
            ('The lorazepam study described in the fluvoxamine label [15] reported no significant PK interaction.', None),
            ('The separate Lorazepam label-described comparator study reported no significant PK interaction.', None),
        ):
            with self.subTest(sentence=sentence):
                copy = deepcopy(content)
                copy['sections'][3]['paragraphs'][0]['text'] += ' ' + sentence
                doc = compose_report_v7.compose(copy, digest)
                if expected:
                    with self.assertRaisesRegex(ValueError, expected):
                        run_solar_report.validate_fresh_response(copy, doc)
                else:
                    run_solar_report.validate_fresh_response(copy, doc)

    def schema_six_fixture(self):
        content = deepcopy(self.content)
        content['schema_version'] = 6
        content['sections'][5]['paragraphs'][-1]['text'] = (
            'Solar Pro4 authored the English report from the fixed inputs. Python reproduced analysis and figures separately.')
        digest = deepcopy(self.digest)
        digest['figure3_source_scope'] = build_report_digest.figure3_source_scope(digest['clinical_evidence'])
        return content, digest

    def test_schema_six_adds_verified_entries_without_editing_the_raw_response(self):
        content, digest = self.schema_six_fixture()
        snapshot = deepcopy(content)
        doc = compose_report_v6.compose(content, digest)
        self.assertEqual(content, snapshot)
        report_text = doc['sections'][5]['blocks'][-1]['text']
        self.assertIn(content['sections'][5]['paragraphs'][-1]['text'], report_text)
        for command in compose_report_v6.OFFLINE_REPORT_COMMANDS:
            self.assertEqual(report_text.count(command), 1)
        caption = next(b['caption'] for b in doc['sections'][3]['blocks'] if b['type'] == 'figure')
        self.assertIn('Neither reviewed extract supplies a clinical harm incidence estimate.', caption)
        self.assertIn('E01 abstract [1]', caption)
        self.assertIn('E03 fluvoxamine label section 7.2 [15]', caption)
        run_solar_report.validate_fresh_response(content, doc)

    def test_schema_six_conflicting_or_misplaced_shell_instructions_reject(self):
        content, digest = self.schema_six_fixture()
        for field, sentence in (
            ('final', ' Run python experiment/run.py.'),
            ('final', ' (Run python  experiment/run.py.)'),
            ('final', ' Run python visualization_v2/run.py.'),
            ('final', ' Run python experiment/run.py and python visualization_v2/run.py.'),
            ('final', ' Run python experiment/run.py --alternate.'),
            ('final', ' Run python experiment/run.py 123.'),
            ('final', ' Offline reproduction does not use python experiment/run.py or python experiment/visualization_v2/run.py.'),
            ('final', ' Run python experiment/run.py.bak.'),
            ('final', ' Run python experiment/run.py/sub.'),
            ('final', ' Run python -m experiment.run.'),
            ('abstract', ' Run python experiment/visualization_v2/run.py.'),
            ('abstract', ' See visualization_v2/run.py.'),
        ):
            with self.subTest(sentence=sentence):
                candidate = deepcopy(content)
                if field == 'final':
                    candidate['sections'][5]['paragraphs'][-1]['text'] += sentence
                else:
                    candidate['abstract'] += sentence
                with self.assertRaisesRegex(ValueError, 'canonical offline commands'):
                    compose_report_v6.compose(candidate, digest)

    def test_schema_six_rejects_false_or_incomplete_source_metadata(self):
        content, digest = self.schema_six_fixture()
        for key, value in (
            ('whole_study_measurement', 'not_measured'),
            ('review_scope', 'full_text_checked'),
            ('clinical_harm_incidence_estimate_available_in_reviewed_source', True),
            ('clinical_harm_incidence_estimate_available_in_reviewed_source', 0),
        ):
            with self.subTest(key=key, value=value):
                bad = deepcopy(digest)
                bad['figure3_source_scope']['E03'][key] = value
                with self.assertRaisesRegex(ValueError, 'scope disagrees'):
                    compose_report_v6.compose(content, bad)
        del digest['figure3_source_scope']['E01']
        with self.assertRaisesRegex(ValueError, 'requires verified'):
            compose_report_v6.compose(content, digest)

    def test_figure_three_scope_uses_explicit_source_limitations(self):
        actual = build_report_digest.build_digest()
        self.assertEqual(actual['figure3_source_scope']['E01']['review_scope'], 'abstract_checked')
        self.assertEqual(actual['figure3_source_scope']['E03']['whole_study_measurement'], 'unknown')
        for evidence_id, key, value in (
            ('E01', 'limitation', 'Sample size is small.'),
            ('E03', 'finding', 'A quantitative clinical harm incidence estimate is reported.'),
            ('E03', 'endpoint', 'Clinical harm incidence'),
            ('E03', 'source_url', 'https://example.org/other-label'),
        ):
            with self.subTest(evidence_id=evidence_id, key=key):
                clinical = deepcopy(actual['clinical_evidence'])
                next(r for r in clinical if r['evidence_id'] == evidence_id)[key] = value
                with self.assertRaisesRegex(ValueError, 'source provenance changed'):
                    build_report_digest.figure3_source_scope(clinical)

    def test_schema_six_rejects_actual_unmeasured_harm_claim(self):
        content, digest = self.schema_six_fixture()
        for sentence, accepted in (
            ('The two studies are not head-to-head; no clinical harm incidence was measured.', False),
            ('No clinical harm incidence was assessed.', False),
            ('Clinical harm incidence was not assessed in either study.', False),
            ('These studies did not assess harm incidence.', False),
            ('No clinical harm was observed.', False),
            ('Clinical harm incidence was zero.', False),
            ('The included abstract and label report no clinical harm incidence estimate.', True),
            ('The sources do not establish whether clinical harm incidence was measured.', True),
            ('The included evidence cannot establish whether no clinical harm incidence was measured.', True),
            ('It would be incorrect to conclude that no clinical harm incidence was measured.', True),
            ('The wording "no clinical harm incidence was measured" exceeds the sources.', True),
            ('Our public-data analysis did not measure clinical harm.', True),
            ('Clinical harm incidence was not measured in this public-data analysis.', True),
            ('No significant PK interaction was reported.', True),
        ):
            with self.subTest(sentence=sentence):
                copy = deepcopy(content)
                copy['sections'][3]['figures'][0]['caption'] += ' ' + sentence
                doc = compose_report_v6.compose(copy, digest)
                if accepted:
                    run_solar_report.validate_fresh_response(copy, doc)
                else:
                    with self.assertRaisesRegex(ValueError, 'reviewed sources'):
                        run_solar_report.validate_fresh_response(copy, doc)

    def test_fresh_l_linkage_scope_variant_and_k_endpoint_split_are_rejected(self):
        mistakes = [
            (5, 'paragraphs', 'text',
             'Identifier correspondence confirmed INCB-to-PubChem and PubChem-to-ChEMBL record matching for the selected anchors [16,17]; the patterns were useful.',
             'limited ChEMBL'),
            (4, 'figures', 'caption',
             'Pair PK and pair cognition come from separate studies and are not head-to-head comparisons.',
             'same study'),
        ]
        for section, kind, field, sentence, error in mistakes:
            with self.subTest(sentence=sentence):
                content = deepcopy(self.content)
                content['sections'][section][kind][0][field] += ' ' + sentence
                with self.assertRaisesRegex(ValueError, error):
                    run_solar_report.validate_fresh_response(content, compose_report_v5.compose(content, self.digest))

    def test_separate_study_controls_preserve_scoped_and_nonasserted_claims(self):
        controls = (
            'E01 diazepam PK and E03 lorazepam cognition come from separate studies [1,15].',
            'It would be incorrect to say that pair PK and pair cognition come from separate studies.',
            'The wording "pair PK and pair cognition come from separate studies" overlooks E03 [15].',
            'E03 reported PK and cognition in one study [15]. E17 assessed PK and psychomotor performance together [2].',
            'INCB-to-PubChem and PubChem-to-ChEMBL record matching for diazepam and lorazepam supports correspondence.',
            'We cannot confirm INCB-to-PubChem and PubChem-to-ChEMBL record matching for the selected anchors [16,17].',
        )
        for sentence in controls:
            with self.subTest(sentence=sentence):
                content = deepcopy(self.content)
                content['sections'][4]['figures'][1]['caption'] += ' ' + sentence
                run_solar_report.validate_fresh_response(content, compose_report_v5.compose(content, self.digest))

    def test_fresh_validity_policy_rejects_actual_abstract_wording(self):
        cases = (
            "A strict filter (Ki/Kd/IC50/EC50, exact equality, positive nM values, validated flags only) retained 50 records.",
            "The strict filter (Ki, Kd, IC50, EC50, '=', positive nM, validated flags only, duplicates excluded) retained 50 records.",
        )
        for sentence in cases:
            with self.subTest(sentence=sentence):
                content = deepcopy(self.content)
                content['abstract'] += ' ' + sentence
                with self.assertRaisesRegex(ValueError, 'blank or Manually validated'):
                    run_solar_report.validate_fresh_response(content, compose_report_v5.compose(content, self.digest))

    def test_fresh_editorial_leak_rejects_actual_first_paragraph_wording(self):
        content = deepcopy(self.content)
        content['sections'][0]['paragraphs'][0]['text'] += (
            ' The first paragraph does not claim within-pair genotype evidence for the two core combinations; '
            'diazepam [4] and lorazepam [6] pharmacogenetic evidence with different partners is described in Section 5, '
            'and [6] is not diazepam evidence.'
        )
        with self.assertRaisesRegex(ValueError, 'drafting instructions'):
            run_solar_report.validate_fresh_response(content, compose_report_v5.compose(content, self.digest))

    def test_fresh_validity_and_drafting_guards_preserve_valid_controls(self):
        cases = (
            'The strict filter accepted blank or Manually validated validity status.',
            'The strict filter accepted blank or manually validated flags only.',
            'The strict filter accepted blank validity status or  manually validated flags only.',
            'The filter did not require validated flags only.',
            'The wording "validated flags only" would exclude the blank records.',
            'The draft phrase "the first paragraph does not claim within-pair genotype evidence" is quoted.',
        )
        for sentence in cases:
            with self.subTest(sentence=sentence):
                content = deepcopy(self.content)
                content['sections'][2]['figures'][0]['caption'] += ' ' + sentence
                run_solar_report.validate_fresh_response(content, compose_report_v5.compose(content, self.digest))

    def test_output_gate_does_not_create_bytecode_in_downloaded_source(self):
        # Exercise the real import in fresh isolated Python using synthetic run metadata.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ('experiment/regenerate_report.py', 'skill/generation_provenance.py',
                        'skill/compose_report_v9.py', 'skill/report_issue_checks.py',
                        'skill/compose_report_v8.py', 'skill/compose_report_v7.py', 'skill/compose_report_v6.py',
                        'skill/compose_report_v5.py', 'skill/compose_report.py'):
                target = root / rel
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(ROOT / rel, target)
            project = root / 'staged'
            private = project / 'report/private/test'
            private.mkdir(parents=True)
            model = {'providerID': 'upstage', 'id': 'solar-pro4'}
            raw = '{"schema_version":7}'
            (project / 'report/solar_content.json').write_bytes(raw.encode())
            (project / 'report/solar_report.json').write_bytes(b'{}')
            (private / 'solar_response.txt').write_bytes(raw.encode())
            (private / 'session_export.json').write_text(json.dumps({'messages': [
                {'type': 'user'},
                {'type': 'assistant', 'model': model, 'finish': 'stop', 'content': [{'type': 'text', 'text': raw}]},
            ]}), encoding='utf-8')
            manifest = {
                'private_run_directory': 'report/private/test', 'finish': 'stop', 'response_models': [model],
                'private_export_sha256': regenerate_report.sha(private / 'session_export.json'),
                'output_sha256': regenerate_report.sha(project / 'report/solar_report.json'),
                'fresh_content_sha256': regenerate_report.sha(project / 'report/solar_content.json'),
            }
            for file in (root / 'skill').iterdir():
                target = project / 'skill' / file.name
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(file, target)
            # Omit the recorded composer hashes to finish at the first gate after import.
            (project / 'report/generation_manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            code = (
                'import importlib.util, sys\n'
                'from pathlib import Path\n'
                'spec = importlib.util.spec_from_file_location("fresh", "experiment/regenerate_report.py")\n'
                'module = importlib.util.module_from_spec(spec)\n'
                'sys.dont_write_bytecode = True\n'
                'spec.loader.exec_module(module)\n'
                'sys.dont_write_bytecode = False\n'
                'try:\n'
                '    module.output_gate((Path.cwd() / "staged").resolve(), 0)\n'
                'except ValueError as exc:\n'
                '    assert str(exc).startswith("The composition wrapper"), str(exc)\n'
                'else:\n'
                '    raise AssertionError("Expected the hash gate to fail")\n'
                'assert sys.dont_write_bytecode is False\n'
            )
            proc = subprocess.run([sys.executable, '-I', '-c', code], cwd=root, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(list((root / 'skill').rglob('*.pyc')), [])
            manifest['response_models'] = [{'providerID': 'upstage', 'id': 'wrong-model'}]
            (project / 'report/generation_manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'finished Solar Pro4 report'):
                regenerate_report.output_gate(project.resolve(), 0)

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

    def test_schema_six_binds_the_adapter_and_both_frozen_composers(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            relatives = ('skill/compose_report_v6.py', 'skill/compose_report_v5.py', 'skill/compose_report.py')
            (root / 'skill').mkdir()
            for rel in relatives:
                (root / rel).write_bytes(rel.encode())
            manifest = compose_report_v6.composition_manifest(root)
            self.assertEqual(set(manifest['fresh_composition_dependency_sha256']), set(relatives[1:]))
            self.assertTrue(compose_report_v6.composition_matches(root, manifest))
            for rel in relatives:
                with self.subTest(file=rel):
                    (root / rel).write_bytes(b'altered')
                    self.assertFalse(compose_report_v6.composition_matches(root, manifest))
                    (root / rel).write_bytes(rel.encode())

    def test_schema_seven_binds_the_adapter_and_all_frozen_composers(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            relatives = (compose_report_v7.COMPOSER_PATH, *compose_report_v7.COMPOSER_DEPENDENCIES)
            (root / 'skill').mkdir()
            for rel in relatives:
                (root / rel).write_bytes(rel.encode())
            manifest = compose_report_v7.composition_manifest(root)
            self.assertEqual(len(manifest['fresh_composition_dependency_sha256']), 3)
            self.assertTrue(compose_report_v7.composition_matches(root, manifest))
            for rel in relatives:
                with self.subTest(file=rel):
                    (root / rel).write_bytes(b'altered')
                    self.assertFalse(compose_report_v7.composition_matches(root, manifest))
                    (root / rel).write_bytes(rel.encode())
