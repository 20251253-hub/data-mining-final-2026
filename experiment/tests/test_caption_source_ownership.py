"""Bounded regressions for the actual AF attribution and abstract defects."""

from copy import deepcopy
import json
import unittest

from skill import report_issue_checks, run_solar_report


FIGURE3 = 'experiment/figures/02_clinical_context.png'
FIGURE5 = 'experiment/figures/06_pgx_gap.png'
BAD3 = (
    'Figure 3 shows reported mean ratios from two separate studies. '
    'The left panel displays diazepam apparent oral clearance and elimination half-life ratios calculated '
    'from E01 reported means [1]: clearance ratio 0.35 and half-life ratio approximately 2.31. '
    'The right panel shows the qualitative lorazepam comparison described in the fluvoxamine maleate '
    'tablets label section 7.2 [15]. The two panels come from different studies and are not head-to-head. '
    'The E01 abstract reports p-values for the means but no confidence intervals or standard deviations, '
    'so the precision of the ratios cannot be confirmed from the included abstract.'
)
BAD5 = (
    'Figure 5 maps evidence types across four drugs and four evidence dimensions: pair PK, pair cognition, '
    'drug-specific PGx, and pair-by-genotype outcome. Diazepam shows observed PK change [1] and available '
    'drug-specific PGx [4]. Lorazepam shows no significant PK change and no larger mean cognitive '
    'decrement described in the same study [15], with available drug-specific PGx [6]. Fluvoxamine pair '
    'effects depend on the partner and study. Alprazolam shows observed PK change and psychomotor change '
    'from separate studies [2,5], with pair PK and genotype measured in the same patients [5] but '
    'genotype-stratified clinical harm not established. Diazepam E01 and lorazepam E03 are separate '
    'drug-pair studies; alprazolam E16 genotype participants are separate from E17 participants '
    '[1,15,5,2]. Cells indicate evidence type, not a numerical confidence level.'
)
GOOD3 = (
    'Panel left shows diazepam apparent oral clearance and elimination half-life ratios calculated '
    'from the reported means in E01 [1]: clearance 0.14/0.40 = 0.35 and half-life 118/51 ≈ 2.31. '
    'Panel right shows the separate lorazepam comparison described in the fluvoxamine product label '
    'section 7.2 [15]. The two panels come from different studies and cannot be treated as head-to-head; '
    'the E01 abstract reports p-values for the means but no confidence intervals or standard deviations, '
    'so the precision of the ratios cannot be confirmed.'
)
GOOD5 = (
    'Rows are diazepam, lorazepam, fluvoxamine, and alprazolam from the clinical evidence matrix; columns '
    'are pair PK, pair cognition, drug-specific PGx, and pair-by-genotype outcome. Cells indicate '
    'evidence type, not a numerical confidence level. E03 lorazepam PK and cognition come from the same '
    'study reported in the label [15]; E17 alprazolam PK and psychomotor results come from one study [2]. '
    'Diazepam E01 and lorazepam E03 are separate studies of different drug pairs, and the alprazolam '
    'E16 genotype sample is separate from the E17 sample [1,15,5,2]. The matrix shows that exact-pair '
    'genotype-stratified clinical outcomes are not established for the core pairs.'
)


def evidence_fixture():
    """Small explicit source-map fixture; never a report-writing input."""
    return {'figure_endpoint_ownership': {
        FIGURE3: {
            'ratio_endpoints': [
                {'measure_id': 'M01', 'evidence_id': 'E01', 'study_id': 'PMID:7955810'},
                {'measure_id': 'M02', 'evidence_id': 'E01', 'study_id': 'PMID:7955810'},
            ],
            'qualitative_comparator': {'evidence_id': 'E03', 'study_id': 'DailyMed:lorazepam_N12'},
        },
        FIGURE5: {'endpoints': {'pair_pk': ['E16', 'E17'], 'psychomotor': ['E17'],
                                'genotype_pk_variability': ['E16']}},
    }}


def content_fixture(caption3=GOOD3, caption5=GOOD5):
    return {'schema_version': 9, 'abstract': 'Published findings support a bounded clinical hypothesis.',
            'sections': [{}, {}, {}, {'figures': [{'caption': caption3}]},
                         {'figures': [{}, {'caption': caption5}]}, {}]}


class CaptionSourceOwnershipTests(unittest.TestCase):
    def issues(self, content):
        return report_issue_checks.collect_report_issues(content, evidence_fixture())

    def test_complete_bad_captions_report_both_sources_without_later_caveat_waiver(self):
        content = content_fixture(BAD3, BAD5)
        before = deepcopy(content)
        issues = self.issues(content)
        self.assertEqual([item['path'] for item in issues],
                         ['sections[3].figures[0].caption', 'sections[4].figures[1].caption'])
        self.assertIn('E01', issues[0]['message'])
        self.assertIn('E17', issues[1]['message'])
        self.assertEqual(content, before)

    def test_draft_and_final_gates_share_all_three_diagnostics(self):
        content = content_fixture(BAD3, BAD5)
        content['abstract'] = 'Existing pharmacokinetic findings are not presented as new discoveries.'
        diagnostics = run_solar_report.draft_diagnostics(json.dumps(content).encode(),
                                                        json.dumps(evidence_fixture()).encode())
        paths = [item['path'] for item in diagnostics['issues'] if item['phase'] == 'claim']
        self.assertEqual(paths, ['abstract', 'sections[3].figures[0].caption',
                                'sections[4].figures[1].caption'])
        with self.assertRaisesRegex(ValueError, 'abstract:.*sections\\[3\\].*sections\\[4\\]'):
            run_solar_report.validate_generated_content(content, {}, evidence_fixture())

    def test_accepted_complete_captions_remain_valid(self):
        self.assertEqual(self.issues(content_fixture()), [])

    def test_ratio_source_assertions_and_legitimate_two_panel_controls(self):
        bad = (
            'The figure contains one ratio from each study.',
            'One ratio was from each study.',
            'E03 supplied the plotted ratios.',
            'E03 supplied a numerical ratio.',
            'The ratio source was not uncertain, but the ratios came from two studies.',
        )
        good = (
            'Ratios from one study are shown alongside a qualitative panel from another.',
            'The two panels cover separate studies. Both ratios are calculated from E01 means.',
            'It would be incorrect to say that ratios came from two studies.',
            'The statement "ratios came from two studies" is incorrect.',
            'E03 provides no numerical ratio; its comparator information is qualitative.',
            'E03 supplied no numerical ratio.',
            'Only E01 supplied a ratio.',
            'No ratios from separate studies were pooled. Both ratios are from E01.',
            'This figure cannot compare ratios from different studies. It provides two E01 ratios and a qualitative E03 panel.',
        )
        for sentence in bad:
            with self.subTest(sentence=sentence):
                self.assertEqual(len(self.issues(content_fixture(sentence))), 1)
        for sentence in good:
            with self.subTest(sentence=sentence):
                self.assertEqual(self.issues(content_fixture(sentence)), [])

    def test_endpoint_source_assertions_preserve_overlapping_pk_and_distinct_genotype_samples(self):
        bad = (
            'E16 supplied the psychomotor findings.',
            'E16 reported the psychomotor outcome.',
            'Alprazolam PK and psychomotor results came from different studies.',
            'The genotype result was not pooled, but E16 supplied the psychomotor findings.',
        )
        good = (
            'E16 measured PK and genotypes; E17 measured PK and psychomotor performance in the same cohort.',
            'Two studies supplied alprazolam PK observations.',
            'The E16 genotype cohort and E17 psychomotor cohort were separate.',
            'E16 did not supply the psychomotor findings; E17 did.',
            'It would be incorrect to say that alprazolam PK and psychomotor results came from different studies.',
        )
        for sentence in bad:
            with self.subTest(sentence=sentence):
                self.assertEqual(len(self.issues(content_fixture(caption5=sentence))), 1)
        for sentence in good:
            with self.subTest(sentence=sentence):
                self.assertEqual(self.issues(content_fixture(caption5=sentence)), [])

    def test_abstract_scope_statements_are_not_editorial_leakage(self):
        for sentence in ('No new patients were studied.',
                         'Genotype-stratified clinical harm was not reported in the included abstract.',
                         'Published PK observations support a hypothesis for subsequent validation.'):
            with self.subTest(sentence=sentence):
                content = content_fixture()
                content['abstract'] = sentence
                self.assertEqual(self.issues(content), [])


if __name__ == '__main__':
    unittest.main()
