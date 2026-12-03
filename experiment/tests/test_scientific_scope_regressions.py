"""Known semantic failures from independently reviewed fresh generations."""

import json
from pathlib import Path
import unittest

from skill import run_solar_report


class ScientificScopeRegressionTests(unittest.TestCase):
    def test_per_pair_comparison_absence_is_rejected(self):
        for text in [
            "No direct head-to-head trial effect estimate exists for any pair within this project's included evidence.",
            "No direct comparative trial effect estimate exists for any of these pairs because observations come from different studies.",
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'two regimens'):
                run_solar_report.validate_claim_boundaries(text)

    def test_cross_regimen_comparison_limit_is_allowed(self):
        run_solar_report.validate_claim_boundaries(
            'The included diazepam-fluvoxamine and lorazepam-fluvoxamine studies provide no '
            'head-to-head estimate comparing those two regimens; within-study comparisons remain.')

    def test_external_partner_failed_match_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'not applicable'):
            run_solar_report.validate_claim_boundaries(
                'Fluvoxamine has no classroom INCB row; its external CID 5324346 did not pass '
                'an INCB/PubChem full-key match.')

    def test_external_partner_not_applicable_is_allowed(self):
        run_solar_report.validate_claim_boundaries(
            'Fluvoxamine is an external partner with PubChem CID 5324346. '
            'The classroom INCB/PubChem full-key comparison is not applicable.')

    def test_small_pk_effect_claim_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'sample is small'):
            run_solar_report.validate_claim_boundaries(
                'The core observed result is a small within-subject diazepam PK change.')

    def test_small_study_with_quantified_magnitude_is_allowed(self):
        run_solar_report.validate_claim_boundaries(
            'The study was small (n=8); mean diazepam clearance fell to 0.35 of baseline '
            'and mean half-life rose about 2.31-fold.')

    def test_ex_vivo_figure_relation_requires_its_own_primary_source(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        figure = next(block for block in doc['sections'][1]['blocks'] if block['type'] == 'figure')
        figure['caption'] = 'Figure 1. C03 represents ex vivo probe inhibition. [6]'
        with self.assertRaisesRegex(ValueError, 'source citation'):
            run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_low_scores_do_not_establish_locus_status(self):
        with self.assertRaisesRegex(ValueError, 'susceptibility-locus status'):
            run_solar_report.validate_claim_boundaries(
                'Metabolic genes show low scores, reflecting that these genes are not '
                'established OCD susceptibility loci in these databases.')

    def test_observed_channel_coverage_and_inference_limit_are_allowed(self):
        run_solar_report.validate_claim_boundaries(
            'The four metabolic genes have scores only in the Europe PMC channel in this extract. '
            'The returned scores do not establish whether these genes are OCD susceptibility loci. '
            'Missing values are distinct from low scores.')

    def test_conditional_writing_instruction_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Writing instructions'):
            run_solar_report.validate_claim_boundaries(
                'ClinPGx annotation levels [21] are included only if discussed.')

    def test_pooled_diazepam_genotype_claim_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'CYP3A4 was pharmacologically inhibited'):
            run_solar_report.validate_claim_boundaries(
                'Drug-specific pharmacogenetic evidence exists for diazepam CYP2C19/CYP3A4, '
                'lorazepam UGT2B15 and fluvoxamine CYP2D6.')

    def test_diazepam_genotype_and_inhibition_roles_are_distinct(self):
        run_solar_report.validate_claim_boundaries(
            'The diazepam study genotyped CYP2C19; CYP3A4 was pharmacologically inhibited '
            'by diltiazem. These are separate evidence roles.')

    def test_label_retelling_is_not_a_chemical_gene_edge(self):
        with self.assertRaisesRegex(ValueError, 'Panel C'):
            run_solar_report.validate_claim_boundaries(
                'Panel B shows five typed chemical-gene relations: C01 and C02 use the '
                'diltiazem partner study, C03 is ex vivo probe inhibition, C05 is lorazepam '
                'genotype and clearance, and E02 retells E01.')

    def test_typed_edges_and_provenance_have_separate_panels(self):
        run_solar_report.validate_claim_boundaries(
            'Panel B shows five typed chemical-gene relations: C01 through C05. '
            'Panel C shows how E02 retells E01.')

    def test_proposed_cohort_cannot_lose_its_psychiatric_outpatient_scope(self):
        sentence = ('We predict greater deterioration in 14-day psychomotor performance '
                    'in existing diazepam users versus lorazepam users.')
        with self.assertRaisesRegex(ValueError, 'psychiatric outpatients'):
            run_solar_report.validate_directional_hypothesis(
                {'blocks': [{'type': 'paragraph', 'text': sentence}]})


if __name__ == '__main__':
    unittest.main()
