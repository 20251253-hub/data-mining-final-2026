"""Regression cases from AH; accepted statements keep their original evidence scope."""
from copy import deepcopy
import json
import unittest

from skill import report_issue_checks as checks, run_solar_report


OPENING = (
    'This project traced evidence for fluvoxamine interactions with benzodiazepines to inform adverse-effect prevention. '
    'Starting from INCB lists and PubChem identity records, we connected to ChEMBL assays, UniProt proteins, '
    'Reactome pathways, and Open Targets disease evidence. '
    'Selection criteria included INCB/PubChem identity, direct human coadministration observations, comparator '
    'or counterevidence, psychiatric and individual-difference relevance, and traceable cross-source linkage '
    'with small-extract reproducibility.'
)
ROLES = ('The three core cases served distinct research roles: diazepam/fluvoxamine provided direct human PK data, '
         'lorazepam/fluvoxamine offered a same-partner comparison from a separate study, and alprazolam/fluvoxamine '
         'added genotype and patient PK evidence alongside separate healthy-volunteer observations.')
BAD_SCOPE = 'Genotype and psychomotor outcomes were not measured together in a single participant group for either core combination.'
LEAK = 'The text focuses on observed distribution and the association-risk distinction, not on why scores are low or missing.'


def digest():
    return {'genotype_reporting_scope': {
        key: {'genotype_measured': 'yes' if key == 'E16' else 'not_reported',
              'whole_study_genotype_measurement': 'observed' if key == 'E16' else 'unknown',
              'citation_id': citation}
        for key, citation in [('E01', '1'), ('E03', '15'), ('E16', '5'), ('E17', '2')]}}


def document(text='', section=3, citations=None):
    doc = {'schema_version': 9, 'abstract': 'An independently worded scientific abstract.',
           'sections': [{'paragraphs': []} for _ in range(6)]}
    doc['sections'][section]['paragraphs'] = [{'text': text, 'citation_ids': citations or []}]
    return doc


class ReportingScopeClaimsTests(unittest.TestCase):
    def issues(self, text, section=3, citations=None):
        return checks.collect_report_issues(document(text, section, citations), digest())

    def test_whole_study_absence_is_not_established_by_nonreporting(self):
        bad = [BAD_SCOPE, 'E01 did not measure genotype.', 'Genotype was not measured in E03.',
               'E01 and E03 never tested genotypes.',
               'The diazepam-fluvoxamine study did not measure genotype.',
               'The E01 abstract says genotype was not measured.',
               'The lorazepam/fluvoxamine study did not assess genotype.']
        for text in bad:
            with self.subTest(text=text):
                self.assertTrue(self.issues(text))

    def test_extract_scope_uncertainty_and_other_studies_are_preserved(self):
        good = ['The E01 abstract does not report genotype measurement.',
                'Genotype measurement is not reported in the E03 label.',
                'Whether E01 measured genotype remains unknown.',
                'It is unknown whether genotype was measured in E01.',
                'It would be incorrect to say E01 did not measure genotype.',
                'E01 lacks a genotype-stratified clinical estimate in the included abstract.',
                'Genotype-stratified clinical harm was not reported in the E16 abstract.',
                'E16 and E17 studied different participants.',
                'E16 measured genotypes; E17 reported psychomotor outcomes in a separate cohort.',
                'This secondary analysis did not measure genotype or enroll new patients.',
                'CYP3A4 was pharmacologically inhibited in E05, not genotyped.']
        for text in good:
            with self.subTest(text=text):
                self.assertEqual(self.issues(text), [])

    def test_projection_is_required_and_content_not_mutated(self):
        doc = document(BAD_SCOPE)
        before = deepcopy(doc)
        self.assertEqual(checks.collect_report_issues(doc, {}), [])
        self.assertTrue(checks.collect_report_issues(doc, digest()))
        self.assertEqual(doc, before)

    def test_independent_source_ownership_controls(self):
        good = ['This secondary analysis of E01 did not measure genotype or enroll patients.',
                'Genotype was not measured in our secondary analysis of E01 because no new participants were enrolled.',
                'Genotype was not measured in this secondary analysis, and the E01 abstract does not report genotype measurement.']
        bad = ['Our analysis found that E01 did not measure genotype.',
               'Neither E01 nor E03 assessed genotype.', 'Neither E01 nor E03 measured genotype.']
        for text in good:
            with self.subTest(text=text):
                self.assertEqual(self.issues(text), [])
        for text in bad:
            with self.subTest(text=text):
                self.assertTrue(self.issues(text))

    def test_independent_clinical_citation_controls(self):
        valid = ['Alprazolam/fluvoxamine produced psychomotor effects in healthy volunteers whose genotypes were not reported in E17 [2].',
                 'Alprazolam/fluvoxamine was studied in healthy volunteers without genotype stratification reported in the abstract [2].',
                 'For alprazolam/fluvoxamine, E17 examined PK and psychomotor outcomes in healthy men and did not report genotype-stratified outcomes [2].']
        for text in valid:
            with self.subTest(text=text):
                self.assertEqual(self.issues(text, 0), [])
        for text, citation in [
            ('Direct human PK evidence supported selection of diazepam/fluvoxamine.', '1'),
            ('Alprazolam/fluvoxamine was studied in 60 healthy men.', '2'),
            ('Alprazolam/fluvoxamine was studied in 23 Japanese psychiatric outpatients.', '5')]:
            with self.subTest(text=text):
                self.assertTrue(self.issues(text, 0, ['23']))
                self.assertEqual(self.issues(text, 0, [citation]), [])

    def test_editorial_subject_is_distinct_from_scientific_distribution(self):
        self.assertTrue(self.issues(LEAK, 4))
        for text in ['The observed channel distribution does not estimate individual risk.',
                     'The analysis compared clinical and literature channels.',
                     'The returned scores cannot establish why a gene has no returned score.']:
            self.assertEqual(self.issues(text, 4), [])

    def test_three_consecutive_complete_sentences_are_detected(self):
        doc = document(OPENING + ' A distinct next sentence.', 0)
        doc['abstract'] = OPENING + ' A different concluding sentence.'
        self.assertEqual([i['path'] for i in checks.collect_report_issues(doc, digest())],
                         ['sections[0].paragraphs[0].text'])
        doc['sections'][0]['paragraphs'][0]['text'] = OPENING.upper()
        self.assertTrue(checks.collect_report_issues(doc, digest()))

    def test_repetition_controls_preserve_facts_decimals_and_one_sentence(self):
        for abstract, text in [
            (OPENING, OPENING.split('. ')[0] + '. An independently written second sentence.'),
            ('Ratio 0.35. Half-life ratio 2.31. p<0.01.', 'Ratio 0.35. Half-life ratio 2.31. p<0.01.'),
            ('The observed ratio was 0.35 with p<0.01 in eight participants. ' * 2,
             'The observed ratio was 0.35 with p<0.01 in eight participants. ' * 2),
            (OPENING, 'We linked chemical identities to public assays and reviewed their source dependence.')]:
            doc = document(text, 0)
            doc['abstract'] = abstract
            self.assertEqual(checks.collect_report_issues(doc, digest()), [])
        doc = document(OPENING, 5)
        doc['abstract'] = OPENING
        self.assertEqual(checks.collect_report_issues(doc, digest()), [])

    def test_clinical_roles_require_support_in_the_claiming_paragraph(self):
        issues = self.issues(ROLES, 0, ['16', '23', '24'])
        self.assertEqual(len(issues), 1)
        self.assertTrue(all('[' + c + ']' in issues[0]['message'] for c in ['1', '15', '5', '2']))
        self.assertEqual(self.issues(ROLES, 0, ['1', '15', '5', '2']), [])
        self.assertEqual(self.issues(ROLES + ' [1,15,5,2]', 0), [])
        doc = document(ROLES, 0, ['16'])
        doc['sections'][0]['paragraphs'].append({'text': 'A separate paragraph.', 'citation_ids': ['1', '15', '5', '2']})
        self.assertTrue(checks.collect_report_issues(doc, digest()))

    def test_citation_controls_distinguish_identity_and_alprazolam_studies(self):
        cases = [
            ('Diazepam, lorazepam and alprazolam are INCB anchors; fluvoxamine is the external partner.', ['16', '23', '24']),
            ('Alprazolam/fluvoxamine provides genotype and psychiatric outpatient PK evidence.', ['5']),
            ('Alprazolam/fluvoxamine provides healthy-volunteer psychomotor evidence.', ['2']),
            ('Alprazolam/fluvoxamine provides PK evidence.', ['5']),
            ('Alprazolam/fluvoxamine provides PK evidence.', ['2']),
            ('Diazepam/diltiazem provides genotype evidence.', ['4']),
            ('Diazepam/fluvoxamine provides human PK observations; alprazolam was included for identity comparison.', ['1', '16']),
        ]
        for text, ids in cases:
            with self.subTest(text=text, ids=ids):
                self.assertEqual(self.issues(text, 0, ids), [])
        self.assertTrue(self.issues(cases[1][0], 0, ['2']))
        self.assertTrue(self.issues(cases[2][0], 0, ['5']))

    def test_draft_and_final_receive_all_observed_defects(self):
        doc = document(OPENING + ' ' + ROLES, 0, ['16', '23', '24'])
        doc['abstract'] = OPENING
        doc['sections'][3]['paragraphs'] = [{'text': BAD_SCOPE, 'citation_ids': ['1', '15']}]
        doc['sections'][4]['paragraphs'] = [{'text': LEAK, 'citation_ids': ['20']}]
        diagnostics = run_solar_report.draft_diagnostics(json.dumps(doc).encode(), json.dumps(digest()).encode())
        claims = [i for i in diagnostics['issues'] if i['phase'] == 'claim']
        self.assertEqual(len(claims), 4)
        with self.assertRaisesRegex(ValueError, 'sections\\[0\\].*sections\\[3\\].*sections\\[4\\]'):
            run_solar_report.validate_generated_content(doc, {}, digest())


if __name__ == '__main__':
    unittest.main()
