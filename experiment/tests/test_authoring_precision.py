"""Regression cases from the independent AQ, AR and AS reviews."""
from copy import deepcopy
import unittest

from experiment.tests.test_clinical_context_v9 import fixture_digest, synthetic_content
from skill import build_report_digest, report_issue_checks, run_solar_report


AQ_SCOPE = ('ChEMBL human-target activity records were filtered under a strict quantitative rule and two '
            'alternative scopes, with source-group exclusion across nine integrated sources.')
AQ_PEAK = ('The geometric mean ratio of parent-drug peak concentration was not statistically significant. '
           'This is not an equivalence or no-change observation.')
AR_SELECTION = 'The figure presents the full gene and score distribution; the text retains one channel contrast and its interpretation.'
AS_P_VALUES = ('The E01 abstract reports p-values for condition differences but no confidence intervals or standard '
               'deviations, so ratio precision cannot be confirmed from the included source; the E01 p-values '
               'concern condition differences, not ratio precision; E03 provides a descriptive comparison, '
               'not a numerical ratio source.')
AS_METABOLIC = ('One channel contrast illustrates the distribution difference: metabolic genes CYP2C19, CYP2D6, '
                'CYP3A4, and UGT2B15 appear only in the europepmc channel in this extract, whereas six GABA '
                'genes share a clinical_precedence score of approximately 0.5573 with differing europepmc values '
                'and missing entries. SLC6A4 shows multiple channel scores and the metabolic genes show only '
                'literature-channel scores, illustrating how database evidence distributes across sources.')


class AuthoringPrecisionTests(unittest.TestCase):
    def setUp(self):
        self.evidence = fixture_digest()
        self.content = synthetic_content(9, self.evidence)
        # Make guard fixtures independent of the current materialized digest version.
        self.evidence['clinical_comparison_scope'] = {'E01': {
            'reported_comparison': 'between-condition comparison of parent-drug geometric mean peak concentrations',
            'ratio_test_reported_in_reviewed_source': False,
            'whole_study_test_method': 'unknown',
        }}
        self.evidence['analysis_scope_facts']['screened_target_coverage']['input_population']['source_database'] = 'ChEMBL'

    def diagnose(self):
        return run_solar_report.draft_diagnostics(run_solar_report.json_bytes(self.content),
                                                 run_solar_report.json_bytes(self.evidence))

    def test_actual_aq_and_ar_hard_diagnostics_together(self):
        self.content['abstract'] = AQ_SCOPE
        self.content['sections'][3]['table']['rows'][0]['observed_finding'] = AQ_PEAK
        self.content['sections'][4]['figures'][0]['caption'] = AR_SELECTION
        before = deepcopy(self.content)
        expected_paths = ['abstract', 'sections[3].table.rows[0].observed_finding',
                          'sections[4].figures[0].caption']
        result = self.diagnose()
        self.assertEqual(result['status'], 'invalid_report')
        self.assertEqual([issue['path'] for issue in result['issues']], expected_paths)
        for text in ('within', 'ratio test', 'observed'):
            self.assertTrue(any(text in issue['message'] for issue in result['issues']), text)
        self.assertEqual(self.content, before)

    def test_distinct_source_units_and_careful_peak_statistic_pass(self):
        good = [
            'Nine databases informed the project; within ChEMBL, each test removed one study or document group.',
            'Source-group exclusion did not remove whole databases.',
            'Across nine integrated sources we linked records. Source-group exclusion was within ChEMBL.',
            'Do not infer that source-group exclusion was across nine integrated sources.',
            'We did not conduct source-group exclusion across nine integrated sources.',
            'We did not test source-group exclusion across nine databases.',
            'No source-group exclusion across nine databases was performed.',
            'Neither the method nor the results describe source-group exclusion across nine integrated sources.',
            'This was within-ChEMBL document exclusion, not source-group exclusion across nine integrated sources.',
            'The method used within-ChEMBL deletion rather than source-group exclusion across nine integrated sources.',
            'The E01 abstract reports a nonsignificant difference between the condition-specific geometric means for parent-drug peak concentration.',
            'The abstract did not report a test of the geometric mean ratio of parent-drug peak concentration.',
            'Whether the geometric mean ratio of parent-drug peak concentration was significant is unknown.',
            'It is unclear whether E01 used a test of the parent-drug peak concentration ratio.',
            'A different study reported a test of the geometric mean ratio of parent-drug peak concentration.',
            'E03 reported no significant pharmacokinetic interaction.',
            'The chart displays gene scores. The analysis retained 302 evidence records.',
            'We did not claim that the text retains one channel contrast.',
            'The phrase "the text retains one channel contrast" describes an editorial decision.',
        ]
        for text in good:
            with self.subTest(text=text):
                self.content['abstract'] = text
                self.assertEqual(report_issue_checks.collect_report_issues(self.content, self.evidence), [])

    def test_observed_families_are_detected_in_other_authored_fields(self):
        for text in [
            'In the sensitivity analysis, one of nine databases was excluded per test.',
            'We removed each data source in turn across the nine databases to quantify source dependence.',
            'We did not test drug activity, but applied source-group exclusion across nine databases.',
            'Rather than test drug activity, the method used source-group exclusion across nine databases.',
            'E01 reported a nonsignificant between-condition test of the parent-drug peak concentration ratio.',
            'It is unclear whether E01 used a dose adjustment, but E01 used a test of the parent-drug peak concentration ratio.',
            'The study reported no CI, but the geometric mean ratio of parent-drug peak concentration was not significant.',
            'This manuscript selects a single channel contrast for the reader.',
        ]:
            with self.subTest(text=text):
                self.content['sections'][5]['design_notes']['interpretation'] = text
                issues = report_issue_checks.collect_report_issues(self.content, self.evidence)
                self.assertEqual([issue['path'] for issue in issues], ['sections[5].design_notes.interpretation'])

    def test_actual_as_repetition_is_advisory_and_field_local(self):
        self.content['sections'][3]['figures'][0]['caption'] = AS_P_VALUES
        self.content['sections'][4]['paragraphs'].append({
            'text': AS_METABOLIC, 'citation_ids': ['20'],
        })
        result = self.diagnose()
        self.assertEqual(result['status'], 'pass')
        self.assertEqual(result['issues'], [])
        self.assertEqual(result['schema_version'], 3)
        self.assertEqual([hint['path'] for hint in result['editorial_hints']],
                         ['sections[3].figures[0].caption', 'sections[4].paragraphs[1].text'])

    def test_distinct_caveats_and_cross_field_reinforcement_are_not_hints(self):
        self.content['sections'][3]['figures'][0]['caption'] = (
            'The E01 p-values concern condition differences, not ratio precision; its abstract did not report '
            'confidence intervals or standard deviations; E03 gives a descriptive comparison without ratios.')
        self.content['sections'][3]['paragraphs'][0]['text'] = 'E01 p-values concern condition differences.'
        self.content['sections'][4]['figures'][0]['caption'] = (
            'Metabolic genes appear only in the Europe PMC channel. SLC6A4 has scores in several channels; '
            'individual genes do not share evidence types.')
        self.content['sections'][4]['paragraphs'].append({
            'text': 'The metabolic genes show only literature-channel scores.', 'citation_ids': ['20'],
        })
        self.assertEqual(self.diagnose()['editorial_hints'], [])

    def test_p_value_scope_hints_preserve_distinct_study_owners(self):
        caption = self.content['sections'][3]['figures'][0]
        for text in (
            'E01 p-values concern condition differences; E17 p-values concern condition differences.',
            'E16 p-values concern condition differences. E17 p-values concern condition differences.',
            'The E01 p-values concern condition differences; the alprazolam study reports p-values for condition differences.',
            'E01 p-values concern condition differences in clearance; E01 p-values concern between-condition differences in half-life.',
        ):
            with self.subTest(text=text):
                caption['caption'] = text
                self.assertEqual(self.diagnose()['editorial_hints'], [])
        caption['caption'] = 'E01 p-values address condition comparisons; E01 p-values concern condition differences.'
        self.assertEqual([hint['kind'] for hint in self.diagnose()['editorial_hints']], ['p_value_scope_repetition'])

    def test_derived_peak_scope_is_source_bound(self):
        clinical = deepcopy(self.evidence['clinical_evidence'])
        scope = build_report_digest.clinical_comparison_scope(clinical)['E01']
        self.assertEqual(scope['review_scope'], 'abstract_checked')
        self.assertEqual(scope['citation_id'], '1')
        self.assertIn('geometric mean', scope['reported_comparison'])
        self.assertFalse(scope['ratio_test_reported_in_reviewed_source'])
        self.assertEqual(scope['whole_study_test_method'], 'unknown')
        for field, value in (
            ('finding', 'A test of the peak ratio was significant.'),
            ('review_scope', 'full_text_checked'),
            ('source_locator', 'p. 5'),
        ):
            with self.subTest(field=field):
                altered = deepcopy(clinical)
                next(row for row in altered if row['evidence_id'] == 'E01')[field] = value
                with self.assertRaisesRegex(ValueError, 'E01'):
                    build_report_digest.clinical_comparison_scope(altered)

    def test_damaged_drafts_have_unavailable_hints(self):
        frozen = run_solar_report.json_bytes(self.evidence)
        for damaged in (b'{invalid', b'{"schema_version":9,"sections":[]}'):
            with self.subTest(draft=damaged):
                self.assertIsNone(run_solar_report.draft_diagnostics(damaged, frozen)['editorial_hints'])


if __name__ == '__main__':
    unittest.main()
