"""Fixed schema-9 controls for the known AB/AC failure families."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from skill import compose_report, compose_report_v5, compose_report_v6, compose_report_v7, compose_report_v8
from skill import compose_report_v9, report_issue_checks, run_solar_report


ROOT = Path(__file__).resolve().parents[2]


def fixture_digest():
    return json.loads((ROOT / 'report/solar_evidence_digest.json').read_bytes())


def synthetic_content(version, digest=None):
    """Explicit test manuscript with no dependency on the saved Solar response."""
    evidence = fixture_digest() if digest is None else digest
    source_ids = ('23,24', '16', '17', '18', '19', '20', '21', '22', '25', '15')
    sources = compose_report.source_measures(compose_report.classroom_list_counts())
    sources_rows = [{'source': source, 'connection': 'Selected records and stable identifiers.',
                     'citation_ids': citations.split(',')}
                    for source, citations in zip(sources, source_ids, strict=True)]
    clinical_rows = []
    for study in ('E01', 'E03', 'E17', 'E16'):
        source = next(row for row in evidence['clinical_evidence'] if row['evidence_id'] == study)
        found = [row for row in evidence['tables']['clinical_measurements'] if row['evidence_id'] == study]
        row = {key: source[key] for key in ('evidence_id', 'citation_id', 'review_scope', 'source_locator')}
        row.update(observed_finding='Additional source-specific evidence was reviewed.',
                   interpretation_limit='The estimate is limited to the observed comparison.',
                   measurements=[{target: measure[key] for target, key in (
                       ('measure_id', 'measure_id'), ('endpoint', 'endpoint'), ('before', 'baseline'),
                       ('after', 'coadministration'), ('unit', 'units'), ('p', 'published_p'),
                   )} for measure in found])
        if version < 9:
            row['population'] = f"{source['n']} {source['population']}"
        clinical_rows.append(row)

    def paragraph(text, ids):
        return {'text': text, 'citation_ids': ids.split(',') if ids else []}

    def figure(caption, ids):
        return {'caption': caption, 'citation_ids': ids.split(',')}

    def table(columns, rows, note='', ids=()):
        return {'columns': list(columns), 'rows': rows, 'note': note, 'citation_ids': list(ids)}

    sections = [
        {'heading': 'Question and candidates', 'paragraphs': [paragraph(
            'The candidate comparison uses distinct types of published observations.', '1,15,2,5,3,12,14,13,7')],
         'table': table(('Substance', 'IDS'), [['diazepam', 'PD 006']],
                        'Yellow List: 197 rows. Green List: 176 rows.', ('23', '24')), 'figures': []},
        {'heading': 'Source linkage', 'paragraphs': [paragraph('Stable identifiers link records.', '16,17,18,19,20')],
         'table': table(('Source', 'Extracted information', 'Connection/use'), sources_rows),
         'figures': [figure('Identifier and evidence links.', '16,17')]},
        {'heading': 'Assay sensitivity', 'paragraphs': [paragraph('The full assay screen supplies coverage records.', '17')],
         'table': None, 'figures': [figure('Separate filter and source-removal panels.', '17')]},
        {'heading': 'Human evidence', 'paragraphs': [paragraph('The human studies are separate.', '1,15')],
         'table': table(compose_report.CLINICAL_TABLE_COLUMNS, clinical_rows),
         'figures': [figure('Results from distinct included human observations.', '1,15')]},
        {'heading': 'Psychiatric and genetic evidence', 'paragraphs': [paragraph(
            'Diazepam with diltiazem used CYP2C19 genotyping and pharmacological CYP3A4 inhibition [4]. '
            'Lorazepam clearance was examined with UGT2B15 genotype and other partners [6]. '
            'A guideline covers fluvoxamine and CYP2D6 [10].', '20')], 'table': None,
         'figures': [figure('Association channel scores.', '20'), figure('Study and endpoint coverage.', '4,6,10')]},
        {'heading': 'Conclusion', 'paragraphs': [paragraph('This is a source-bounded follow-up hypothesis.', '1,15')],
         'table': None, 'figures': [], 'design': deepcopy(compose_report.DESIGN_FIELDS),
         'design_notes': {'data_status': 'No individual cohort data were collected.',
                          'adjustment': 'An analysis would account for baseline differences.',
                          'interpretation': 'A precise opposite result would weaken the hypothesis.'}},
    ]
    if version == 5:
        for number, title in compose_report_v7.TABLE_TITLES.items():
            sections[number - 1]['table']['caption'] = title
        for row in sources_rows:
            row['measures'] = [{'count': count, 'unit': unit} for count, unit in sources[row['source']]]
        replay = ' and '.join(compose_report_v6.OFFLINE_REPORT_COMMANDS)
        sections[5]['paragraphs'].append(paragraph(f'Solar Pro4 authored this report. Replay with {replay}.', ''))
    return {'schema_version': version, 'title': 'Test manuscript', 'abstract_heading': 'Abstract',
            'abstract': 'A synthetic fixture for verified structured composition.',
            'facts': deepcopy(evidence['report_facts']), 'sections': sections, 'references_heading': 'References'}


class ClinicalContextV9Tests(unittest.TestCase):
    def test_diagnostics_preserve_all_known_issues_before_composition(self):
        evidence = (ROOT / 'report/solar_evidence_digest.json').read_bytes()
        content = {'schema_version': 9, 'sections': [{}, {}, {'figures': [{
            'caption': 'Record counts measure screening coverage and source dependence.',
        }]}, {'table': {'rows': [{
            'evidence_id': 'E01',
            'observed_finding': 'Clearance decreased from 0.40 to 0.14 mL/min/kg; elimination half-life increased from 51 to 118 hours.',
        }]}}, {}, {'paragraphs': [{'text': '50 of 820 quantitative-eligible records remained.'}]}]}
        result = run_solar_report.draft_diagnostics(json.dumps(content).encode(), evidence)
        self.assertEqual(result['status'], 'invalid_report')
        self.assertEqual([item['path'] for item in result['issues'] if item['phase'] == 'claim'], [
            'sections[2].figures[0].caption', 'sections[3].table.rows[0].observed_finding',
            'sections[5].paragraphs[0].text',
        ])
        self.assertTrue(any(item['phase'] == 'compose' for item in result['issues']))

    def test_correct_outer_label_permits_different_figure_cross_reference(self):
        evidence = fixture_digest()
        target = 'Figure 1: Figure 2. The parent-assay profiles are shown separately.'
        for version, module in ((8, compose_report_v8), (9, compose_report_v9)):
            candidate = synthetic_content(version, evidence)
            figure = candidate['sections'][1]['figures'][0]
            figure['caption'] = target
            if version == 8:
                with self.assertRaisesRegex(ValueError, 'repeats'):
                    module.compose(candidate, evidence)
            else:
                output = module.compose(candidate, evidence)
                block = next(b for b in output['sections'][1]['blocks'] if b['type'] == 'figure')
                self.assertEqual(block['caption'], target + ' [16, 17]')
                run_solar_report.validate_document(output, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_inner_panel_reference_is_not_a_duplicate_whole_figure_label(self):
        evidence = fixture_digest()
        target = 'Figure 1. Figure 1A shows the identity mapping.'
        self.assertEqual(compose_report_v9.figure_caption_body(target, 1), 'Figure 1A shows the identity mapping.')
        candidate = synthetic_content(9, evidence)
        candidate['sections'][1]['figures'][0]['caption'] = target
        doc = compose_report_v9.compose(candidate, evidence)
        block = next(b for b in doc['sections'][1]['blocks'] if b['type'] == 'figure')
        self.assertEqual(block['caption'], target + ' [16, 17]')
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        for invalid in ('Figure 1a shows the identity mapping.', 'Figure 1. Figure 1 shows the identity mapping.'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                compose_report_v9.figure_caption_body(invalid, 1)

    def test_version_corpus_preserves_source_bound_context_and_authored_text(self):
        evidence = fixture_digest()
        contexts = compose_report_v9.clinical_contexts(evidence)
        for version, module in ((5, compose_report_v5), (8, compose_report_v8), (9, compose_report_v9)):
            with self.subTest(version=version):
                candidate = synthetic_content(version, evidence)
                snapshot = deepcopy(candidate)
                doc = module.compose(candidate, evidence)
                self.assertEqual(candidate, snapshot)
                self.assertEqual(doc['schema_version'], version)
                rows = next(b['rows'] for b in doc['sections'][3]['blocks'] if b['type'] == 'table')
                if version == 9:
                    self.assertEqual({r[0].split(';')[0]: r[1] for r in rows},
                                     {key: item['population'] for key, item in contexts.items()})
                    self.assertIn('not fully stated', contexts['E03']['population'])
                    self.assertIn('not established as randomized', contexts['E16']['population'])
                    self.assertEqual(rows[0][1].count('Within-person'), 1)
                self.assertIn(candidate['sections'][3]['table']['rows'][0]['observed_finding'], rows[0][2])

    def test_population_aliases_and_mutated_source_metadata_reject(self):
        evidence = fixture_digest()
        for key in ('population', 'sample_size', 'comparison_design', 'context'):
            candidate = synthetic_content(9, evidence)
            candidate['sections'][3]['table']['rows'][0][key] = 'Unverified context'
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'exact authored clinical fields'):
                compose_report_v9.compose(candidate, evidence)
        for key in ('n', 'population', 'comparison_design', 'source_url', 'review_scope', 'citation_id'):
            mutated = deepcopy(evidence)
            next(row for row in mutated['clinical_evidence'] if row['evidence_id'] == 'E03')[key] = 'alternate'
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'frozen source|verified study source'):
                compose_report_v9.clinical_contexts(mutated)
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            relative = Path(compose_report_v9.CLINICAL_SOURCE)
            (root / relative).parent.mkdir(parents=True)
            (root / relative).write_bytes((ROOT / relative).read_bytes() + b'\n')
            with patch.object(compose_report_v9, 'ROOT', root), self.assertRaisesRegex(ValueError, 'source SHA-256'):
                compose_report_v9.clinical_contexts(evidence)

    def test_known_issue_boundaries_preserve_actual_units_negation_and_extra_observations(self):
        evidence = fixture_digest()
        candidate = synthetic_content(9, evidence)
        candidate['abstract'] = ('The filter retained 50 of 820 screened activity records. '
                                 'Clearance declined from 0.4 to 0.14 mL/min/kg in E01.')
        candidate['sections'][2]['figures'][0]['caption'] = ('Record counts describe screening coverage; '
            'shared target counts measure source dependence. Record counts do not measure source dependence.')
        candidate['sections'][3]['table']['rows'][0]['observed_finding'] = ('Active metabolite exposure increased '
            'and parent peak concentration did not differ significantly. Clearance declined.')
        candidate['sections'][5]['paragraphs'][0]['text'] = 'It is incorrect to say 50 of 820 eligible records remained.'
        self.assertEqual(report_issue_checks.collect_report_issues(candidate, evidence), [])
        output = compose_report_v9.compose(candidate, evidence)
        run_solar_report.validate_generated_content(candidate, output, evidence)
        candidate['sections'][3]['table']['rows'][0]['observed_finding'] = 'Clearance fell from .4 to .14 mL/min/kg.'
        with self.assertRaisesRegex(ValueError, 'observed_finding.*apparent oral clearance'):
            run_solar_report.validate_generated_content(candidate, output, evidence)

    def test_source_dependence_is_a_distinct_clause_with_its_own_measure(self):
        evidence = fixture_digest()
        candidate = synthetic_content(9, evidence)
        caption = candidate['sections'][2]['figures'][0]
        for sentence in ('Record counts measure screening coverage and source dependence is assessed using shared target IDs.',
                         'Record counts measure screening coverage, and source dependence was assessed using shared target IDs.'):
            with self.subTest(sentence=sentence):
                caption['caption'] = sentence
                self.assertEqual(report_issue_checks.collect_report_issues(candidate, evidence), [])

    def test_prior_negation_does_not_waive_a_new_affirmative_clause(self):
        evidence = fixture_digest()
        candidate = synthetic_content(9, evidence)
        candidate['sections'][2]['figures'][0]['caption'] = (
            'The input was not the strict subset, but record counts measure screening coverage and source dependence.')
        candidate['sections'][3]['table']['rows'][0]['observed_finding'] = (
            'Parent peak did not differ significantly, but clearance decreased from 0.40 to 0.14 mL/min/kg.')
        self.assertEqual([item['path'] for item in report_issue_checks.collect_report_issues(candidate, evidence)], [
            'sections[2].figures[0].caption', 'sections[3].table.rows[0].observed_finding',
        ])
