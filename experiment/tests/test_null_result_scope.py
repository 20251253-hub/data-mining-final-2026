"""Tests for source attributions and the distinction between no effect and nonsignificance."""

from copy import deepcopy
import csv
from pathlib import Path
import unittest

from experiment.tests.test_clinical_context_v9 import fixture_digest, synthetic_content
from skill import build_report_digest as digest_builder
from skill import report_issue_checks, run_solar_report


ROOT = Path(__file__).resolve().parents[2]
AP_RESULTS = (
    'Direct human observations come from separate studies and do not yield a head-to-head clinical harm comparison. '
    'E01 [1] reported significant clearance decrease and half-life increase in 8 healthy volunteers, with active metabolite exposure increased '
    'and parent-drug peak concentration unchanged, but the abstract reports neither confidence intervals nor standard deviations. '
    'E03 [15], described in fluvoxamine product label section 7.2, reported no significant PK interaction and no larger mean cognitive decrement '
    'in a separate study of 12 healthy men; the original publication was not identified, so equivalence, general safety, and diazepam-relative '
    'clinical harm cannot be estimated. E17 [2] reported increased alprazolam exposure and greater psychomotor reductions in 60 healthy men, '
    'with genotype stratification not reported. E16 [5] reported increased mean alprazolam concentrations and genotype-group variability in '
    '23 psychiatric outpatients; this variability finding is distinct from a quantified mean interaction coefficient or genotype-stratified clinical harm. '
    'E16 and E17 involve different participants, so they do not yield a joint genotype-stratified clinical estimate.'
)
AN_SELECTION = (
    'Selection prioritized INCB/PubChem list and structure identity, direct human coadministration observations, comparative or countervailing evidence, '
    'psychiatric and individual-difference relevance, and traceable cross-source linkage. The classroom crosswalk supplied six INCB anchors plus '
    'one external partner; PubChem identity records were retrieved for the selected anchors [16,23,24]. Three cases form the core comparison. '
    'Diazepam-fluvoxamine provides direct human PK evidence from a within-subject study in healthy volunteers [1], with the same study retold '
    'in the product label [15]. Lorazepam-fluvoxamine offers a separate comparison from a different study described in the label [15], chosen '
    'because lorazepam undergoes glucuronidation rather than oxidative metabolism. Alprazolam-fluvoxamine adds psychiatric-outpatient genotype '
    'and PK observations [5] and a separate healthy-volunteer PK and psychomotor study [2]. These three roles fit a follow-up design because '
    'they combine a metabolic contrast, a same-partner comparator, and genotype-linked exposure variability in directly sampled patients. '
    'Diazepam oxidative metabolism involves CYP2C19 and CYP3A4, whereas lorazepam clearance depends on UGT2B15-mediated glucuronidation; '
    'fluvoxamine inhibition evidence and this metabolic difference motivate a clinical-outcome hypothesis [4,6,11,15].'
)


class NullResultScopeTests(unittest.TestCase):
    def setUp(self):
        self.digest = fixture_digest()
        self.content = synthetic_content(9, self.digest)

    def issues(self, prefix):
        return [issue for issue in report_issue_checks.collect_report_issues(self.content, self.digest)
                if issue['message'].startswith(prefix)]

    def test_actual_full_ap_and_an_paragraphs_have_precise_independent_diagnostics(self):
        self.content['sections'][3]['paragraphs'][0]['text'] = AP_RESULTS
        self.content['sections'][0]['paragraphs'][0]['text'] = AN_SELECTION
        report_issues = report_issue_checks.collect_report_issues(self.content, self.digest)
        paths = {issue['path'] for issue in report_issues if issue['message'].startswith(('E01 parent-drug peak', 'The classroom crosswalk'))}
        self.assertEqual(paths, {'sections[0].paragraphs[0].text', 'sections[3].paragraphs[0].text'})
        diagnostics = run_solar_report.draft_diagnostics(run_solar_report.json_bytes(self.content), run_solar_report.json_bytes(self.digest))
        messages = [issue['message'] for issue in diagnostics['issues']]
        self.assertTrue(any(message.startswith('E01 parent-drug peak') for message in messages))
        self.assertTrue(any(message.startswith('The classroom crosswalk') for message in messages))
        doc = run_solar_report.compose(self.content, self.digest)
        with self.assertRaisesRegex(ValueError, r'sections\[0\].*sections\[3\]'):
            run_solar_report.validate_generated_content(self.content, doc, self.digest)

    def test_peak_controls_resolve_local_negation_and_independent_inference(self):
        invalid = (
            'E01 reported that the parent-drug peak concentration did not change [1].',
            'There was no difference in diazepam peak concentration during E01 [1].',
            'The peak did not differ significantly, so parent-drug peak concentration was unchanged.',
            'Parent-drug peak concentration did not differ significantly, so it remained unchanged.',
            'Parent peak was not significant and was unchanged.',
            'E01 reported that parent-drug peak concentration did not differ significantly and therefore was unchanged.',
            'A significant difference was not found, but parent-drug Cmax was equivalent in E01 [1].',
        )
        allowed = (
            'The E01 abstract [1] reported that the parent-drug peak concentration did not differ significantly.',
            'Parent-drug peak concentration did not differ by a statistically significant amount.',
            'There was no statistically significant difference in parent-drug peak concentration [1].',
            'The difference was not significant and does not establish that parent-drug peak concentration was unchanged.',
            'The wording “parent-drug peak concentration unchanged” exceeds the abstract conclusion.',
            "The phrase 'parent peak remained unchanged' expresses equality that cannot be established.",
            'Whether parent-drug peak concentration was unchanged remains uncertain.',
            'It remains unknown whether the parent-drug peak concentration was unchanged.',
            'It is unclear whether parent-drug peak concentration was unchanged.',
            'The E01 abstract provides no evidence that the parent-drug peak concentration was unchanged.',
            'The finding was insufficient to conclude that parent-drug peak concentration was unchanged.',
            'The E01 abstract reported no change in parent-drug peak concentration that reached statistical significance.',
            'Parent-drug peak concentration may have been unchanged, but the differences are uncertain.',
            'The fluvoxamine label [15] reports no significant PK interaction and no larger cognitive decrement.',
            'The E17 extraction filename remained unchanged.',
        )
        for statement, expected in [(item, True) for item in invalid] + [(item, False) for item in allowed]:
            with self.subTest(statement=statement):
                self.content['abstract'] = statement
                self.assertEqual(bool(self.issues('E01 parent-drug peak')), expected)
        for section, key, block in ((3, 'paragraphs', 'text'), (3, 'figures', 'caption'), (5, 'paragraphs', 'text')):
            value = deepcopy(self.content)
            value['sections'][section][key][0][block] = invalid[0]
            self.assertIn(f'sections[{section}].{key}[0].{block}',
                          {issue['path'] for issue in report_issue_checks.collect_report_issues(value, self.digest)})

    def test_crosswalk_controls_preserve_both_sources_without_conflation(self):
        invalid = (
            'Fluvoxamine was selected from the classroom crosswalk.',
            'The classroom crosswalk listed all seven selected compounds.',
            'The classroom crosswalk provided six INCB anchors and external fluvoxamine.',
            'Some PubChem records were not used, but the classroom crosswalk supplied the external partner fluvoxamine.',
        )
        allowed = (
            'The crosswalk supplied six anchors; PubChem supplied the external fluvoxamine identity.',
            'The classroom crosswalk supplied six INCB anchors and the external partner was identified separately in PubChem.',
            'The classroom crosswalk supplied six INCB anchors and fluvoxamine came separately from PubChem.',
            'The classroom crosswalk and PubChem together supplied identities for six anchors and an external partner.',
            'We combined six crosswalk-listed anchors with one PubChem external partner.',
            'Fluvoxamine was not selected from the classroom crosswalk.',
            'The classroom crosswalk did not supply the external partner fluvoxamine.',
            'It would be incorrect to say the classroom crosswalk supplied fluvoxamine.',
            'The classroom crosswalk could list a drug considered in a different project.',
            'Seven entities were included in this project.',
        )
        for statement, expected in [(item, True) for item in invalid] + [(item, False) for item in allowed]:
            with self.subTest(statement=statement):
                self.content['sections'][1]['table']['rows'][0]['connection'] = statement
                self.assertEqual(bool(self.issues('The classroom crosswalk')), expected)

    def test_external_partner_provenance_rejects_a_fabricated_classroom_locator(self):
        def rows(relative):
            with (ROOT / relative).open(encoding='utf-8-sig', newline='') as source:
                return list(csv.DictReader(source))

        pubchem = rows('data/processed/public_pubchem.csv')
        identity = rows('experiment/results/tables/identity_audit.csv')
        self.assertEqual(digest_builder.pubchem_form_scope(pubchem, identity)['external_partner'], 'fluvoxamine')
        for key, value in (('incb_schedule', 'Schedule IV'), ('source_sheet', 'Green List'), ('source_row', '129'),
                           ('source_pdf_page', '10'), ('source_file', 'https://pubchem.ncbi.nlm.nih.gov/compound/9560989')):
            changed = deepcopy(identity)
            next(row for row in changed if row['entity_key'] == 'fluvoxamine')[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'external partner'):
                digest_builder.pubchem_form_scope(pubchem, changed)
