"""Actual AK defects and nearby valid source/display statements across manuscript fields."""
from copy import deepcopy
import json
import unittest

from skill import report_issue_checks as checks, run_solar_report
from experiment.tests.test_caption_source_ownership import evidence_fixture, GOOD3


BAD_ABSTRACT = 'Alprazolam-fluvoxamine genotype and PK data come from distinct samples [2,5].'
BAD_CAPTION = ('Figure 3 presents direct human observations from two separate studies. '
 'The left panel shows diazepam apparent oral clearance and elimination half-life ratios calculated '
 'from reported means in the diazepam-fluvoxamine study E01 [1]: clearance ratio 0.35 and half-life ratio '
 'approximately 2.31. The right panel shows the qualitative comparison described in the fluvoxamine '
 'product label section 7.2 for a separate lorazepam-fluvoxamine study E03 [15]: no significant PK '
 'interaction and no larger mean cognitive decrement with coadministration. The two panels come '
 'from different studies and cannot be treated as head-to-head. Confidence intervals and standard '
 'deviations were not available for the plotted means; the p-values in E01 refer to condition '
 'differences, not ratio precision.')
BAD_FORMS = ('CID and full InChIKey verify chemical identity and distinguish free-base and salt forms '
             'for selected INCB anchors')


def digest():
    value = evidence_fixture()
    value['pubchem_form_scope'] = {'incb_anchor_count': 6, 'captured_forms_per_anchor': 1,
      'pubchem_records': 8, 'external_partner': 'fluvoxamine',
      'external_partner_forms': {'free_form': '5324346', 'maleate_salt': '9560989'}}
    return value


def content():
    return {'schema_version': 9, 'abstract': 'A source-bounded comparison.', 'sections': [
        {}, {'table': {'rows': [{'source': 'PubChem', 'connection': '', 'citation_ids': ['16']}]}},
        {}, {'paragraphs': [{'text': '', 'citation_ids': ['1', '15']}],
             'figures': [{'caption': GOOD3}]}, {}, {}]}


class CrossSectionSourceScopeTests(unittest.TestCase):
    def test_actual_ak_all_locations_are_diagnosed_together_without_rewriting(self):
        doc = content()
        doc['abstract'] = BAD_ABSTRACT
        doc['sections'][1]['table']['rows'][0]['connection'] = BAD_FORMS
        doc['sections'][3]['paragraphs'][0]['text'] = 'E01 quantitative means are in Table 3 and Figure 3.'
        doc['sections'][3]['figures'][0]['caption'] = BAD_CAPTION
        before = deepcopy(doc)
        issues = checks.collect_report_issues(doc, digest())
        self.assertEqual([i['path'] for i in issues], ['abstract', 'sections[1].table.rows[0].connection',
                          'sections[3].figures[0].caption', 'sections[3].paragraphs[0].text'])
        self.assertEqual(doc, before)
        diagnostic = run_solar_report.draft_diagnostics(json.dumps(doc).encode(), json.dumps(digest()).encode())
        self.assertEqual([i for i in diagnostic['issues'] if i['phase'] == 'claim'], issues)
        with self.assertRaisesRegex(ValueError, 'abstract:.*sections\\[1\\].*sections\\[3\\]'):
            run_solar_report.validate_generated_content(doc, {}, digest())

    def test_joint_genotype_pk_ownership_is_checked_outside_captions(self):
        for field in ('abstract', 'body', 'caption'):
            for text in (BAD_ABSTRACT, 'Alprazolam genotype and pharmacokinetic data are from different cohorts.'):
                with self.subTest(field=field, text=text):
                    doc = content()
                    if field == 'abstract':
                        doc['abstract'] = text
                    elif field == 'body':
                        doc['sections'][3]['paragraphs'][0]['text'] = text
                    else:
                        doc['sections'][3]['figures'][0]['caption'] = text
                    self.assertEqual(len(checks.collect_report_issues(doc, digest())), 1)

    def test_joint_endpoint_positive_and_negated_controls(self):
        for text in [
            'E16 jointly measured alprazolam PK and genotypes; E17 jointly measured PK and psychomotor outcomes in a different cohort.',
            'Alprazolam PK data came from two studies; only E16 reported genotype measurements.',
            'The alprazolam genotype cohort and the separate E17 cohort differ; both measured PK.',
            'It would be incorrect to say alprazolam genotype and PK data come from distinct samples.',
            'The phrase "alprazolam genotype and PK data come from distinct samples" is inaccurate.',
            'Genotype-stratified clinical harm was not reported in the E16 abstract.',
        ]:
            with self.subTest(text=text):
                doc = content(); doc['abstract'] = text
                self.assertEqual(checks.collect_report_issues(doc, digest()), [])

    def test_absolute_means_and_ratios_remain_distinct(self):
        bad = ['The quantitative means for E01 are presented in Table 3 and plotted in Figure 3.',
               'E01 quantitative means are in Table 3 and Figure 3.',
               'Figure 3 plots the reported means from E01.']
        good = ['Table 3 gives E01 means; Figure 3 displays their ratios.',
                'The ratios of E01 reported means are plotted in Figure 3.',
                'E01 means were used to calculate the ratios in Figure 3.',
                'E01 quantitative means are in Table 3; the separate Figure 3 ratios are 0.35 and approximately 2.31.',
                'Figure 3 does not plot the absolute means.',
                'It would be incorrect to say Figure 3 plots reported means.']
        for text in bad + good:
            with self.subTest(text=text):
                doc = content(); doc['sections'][3]['paragraphs'][0]['text'] = text
                self.assertEqual(bool(checks.collect_report_issues(doc, digest())), text in bad)

    def test_uncertainty_scope_does_not_waive_wrong_display_quantity(self):
        doc = content(); doc['sections'][3]['figures'][0]['caption'] = BAD_CAPTION
        self.assertTrue(checks.collect_report_issues(doc, digest()))
        for text in [GOOD3, 'Both plotted ratios use reported means from E01. The abstract provides no CI or SD for these means.',
                     'Confidence intervals were not reported in the E01 abstract; precision of the calculated ratios is unknown.',
                     'The chart shows ratios, not plotted means.']:
            with self.subTest(text=text):
                doc['sections'][3]['figures'][0]['caption'] = text
                self.assertEqual(checks.collect_report_issues(doc, digest()), [])

    def test_actual_form_collection_not_database_capability(self):
        good = ['CID and full InChIKey check the six INCB anchors; external fluvoxamine is captured as free form and maleate.',
                'PubChem can distinguish free-base and salt forms for INCB substances.',
                'The extract does not distinguish free-base and salt forms for selected INCB anchors.',
                'Each selected INCB anchor has one captured identity; the two fluvoxamine forms belong to the external partner.',
                'CID and full InChIKey verify chemical identity and distinguish free-base and maleate forms of external fluvoxamine.']
        for text in [BAD_FORMS] + good:
            with self.subTest(text=text):
                doc = content(); doc['sections'][1]['table']['rows'][0]['connection'] = text
                self.assertEqual(bool(checks.collect_report_issues(doc, digest())), text == BAD_FORMS)

    def test_new_diagnostics_require_the_verified_source_maps(self):
        doc = content(); doc['abstract'] = BAD_ABSTRACT
        doc['sections'][1]['table']['rows'][0]['connection'] = BAD_FORMS
        doc['sections'][3]['figures'][0]['caption'] = BAD_CAPTION
        self.assertEqual(checks.collect_report_issues(doc, {}), [])

    def test_independent_display_relation_and_capability_controls(self):
        for text in ['The reported means from E01 were not plotted in Figure 3.',
                     'The E01 reported means underlying Figure 3 are provided in Table 3.',
                     'E01 reported means are in Table 3, whereas Figure 3 plots ratios calculated from those means.',
                     'E01 reported means are in Table 3, not Figure 3.']:
            with self.subTest(text=text):
                doc = content(); doc['sections'][3]['paragraphs'][0]['text'] = text
                self.assertEqual(checks.collect_report_issues(doc, digest()), [])
        for text in ['We cannot distinguish free-base and salt forms for selected INCB anchors from these eight records.',
                     'PubChem can generally distinguish free-base and salt forms for selected INCB anchors, although one form per anchor was available in this extract.',
                     'The PubChem API can resolve identities and distinguish free-base and salt forms for selected INCB anchors.']:
            with self.subTest(text=text):
                doc = content(); doc['sections'][1]['table']['rows'][0]['connection'] = text
                self.assertEqual(checks.collect_report_issues(doc, digest()), [])


if __name__ == '__main__':
    unittest.main()
