"""Known semantic failures from independently reviewed fresh generations."""

from copy import deepcopy
import json
from pathlib import Path
import re
import unittest

from skill import run_solar_report


class ScientificScopeRegressionTests(unittest.TestCase):
    def primary_measurement_document(self, finding):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        for block in doc['sections'][3]['blocks']:
            if block['type'] == 'paragraph':
                block['text'] = 'The separate studies reported pharmacokinetic outcomes. [1, 2, 5, 15]'
            elif block['type'] == 'figure':
                block['caption'] = 'Figure 3. Ratios of published means, not patient observations. [1, 15]'
        table = next(block for block in doc['sections'][3]['blocks'] if block['type'] == 'table')
        table['rows'][0] = ['PMID 7955810 (E01)', '8 healthy volunteers, within-subject',
                            'apparent oral clearance; elimination half-life', finding]
        return doc

    def test_primary_study_absolute_values_cannot_disappear(self):
        doc = self.primary_measurement_document(
            'Diazepam clearance decreased and half-life increased; active-metabolite '
            'exposure increased; parent peak not significantly different.')
        with self.assertRaisesRegex(ValueError, 'E01.*absolute'):
            run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_primary_values_allow_equivalent_decimal_and_unit_notation(self):
        for finding in [
            'Clearance: 0.4 to 0.14 mL/min/kg. Half-life: 51 to 118 h. Both p<0.01.',
            'Clearance 0.14 with coadministration versus 0.40 mL min−1 kg−1 at baseline; '
            'half-life 118.0 versus 51.0 hours. Both p < 0.01.',
            'Clearance 0.40 to 0.14 milliliters per minute per kilogram; '
            'half-life 51 to 118 hours, both p<0.01.',
        ]:
            with self.subTest(finding=finding):
                run_solar_report.validate_document(self.primary_measurement_document(finding),
                                                   expected_figures=run_solar_report.REPORT_FIGURES)

    def test_wrong_primary_value_and_missing_unit_are_rejected(self):
        for finding in [
            'Clearance 0.40 to 0.15 mL/min/kg; half-life 51 to 118 hours; both p<0.01.',
            'Clearance 0.40 to 0.14; half-life 51 to 118; both p<0.01.',
        ]:
            with self.subTest(finding=finding), self.assertRaisesRegex(ValueError, 'E01.*(?:absolute|unit)'):
                run_solar_report.validate_document(self.primary_measurement_document(finding),
                                                   expected_figures=run_solar_report.REPORT_FIGURES)

    def test_primary_values_in_results_prose_are_accepted(self):
        doc = self.primary_measurement_document('Clearance decreased and half-life increased.')
        paragraph = next(block for block in doc['sections'][3]['blocks'] if block['type'] == 'paragraph')
        paragraph['text'] += (' E01 clearance changed from 0.40 to 0.14 mL/min/kg and '
                              'half-life from 51 to 118 hours, both p<0.01.')
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_original_units_in_table_headers_are_accepted(self):
        doc = self.primary_measurement_document('Clearance 0.40 to 0.14; half-life 51 to 118; both p<0.01.')
        table = next(block for block in doc['sections'][3]['blocks'] if block['type'] == 'table')
        table['columns'][-1] = 'Finding: clearance (mL/min/kg); half-life (hours)'
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_p_values_written_in_words_are_accepted(self):
        for notation in ['p-values below 0.01', 'p values less than .01',
                         'both P < 0.010', 'P-values were below 1e-2']:
            with self.subTest(notation=notation):
                doc = self.primary_measurement_document(
                    'Clearance 0.40 to 0.14 mL/min/kg; half-life 51 to 118 hours; ' + notation + '.')
                run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_missing_or_different_p_threshold_is_rejected(self):
        for notation in ['', 'p-values below 0.05', 'p values above 0.01', 'p = 0.01']:
            with self.subTest(notation=notation), self.assertRaisesRegex(ValueError, 'reported p-value'):
                doc = self.primary_measurement_document(
                    'Clearance 0.40 to 0.14 mL/min/kg; half-life 51 to 118 hours; ' + notation + '.')
                run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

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

    def test_figure_caption_rejects_a_repeated_opening_label_only(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        figure = next(block for block in doc['sections'][1]['blocks'] if block['type'] == 'figure')
        # Correct labels may introduce a sentence, title or colon-delimited caption.
        original = re.sub(r'^Figure\s+1(?=[\s.:])\s*[.:]?\s*', '', figure['caption'], count=1, flags=re.I)
        for opening, rejected in (
            ('Figure 1 traces chemical identity and interaction evidence across three layers. ', True),
            ('Figure 2 gives the corresponding sensitivity analysis. ', False),
            ('The lineage in Figure 1 provides context for Figure 2. ', False),
        ):
            with self.subTest(opening=opening):
                figure['caption'] = 'Figure 1. ' + opening + original
                # Schema 8's archived parser also rejected a different-number opening
                # cross-reference. Schema 9 corrects that behavior; keep v8 replay frozen.
                if rejected or doc.get('schema_version') == 8 and opening.startswith('Figure 2'):
                    with self.assertRaisesRegex(ValueError, 'Figure 1 caption repeats its leading label'):
                        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
                else:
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
        for text in [
            'ClinPGx annotation levels [21] are included only if discussed.',
            'ClinPGx annotation levels, if used, have source [21].',
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'Writing instructions'):
                run_solar_report.validate_claim_boundaries(text)

    def test_pooled_diazepam_genotype_claim_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'CYP3A4 was pharmacologically inhibited'):
            run_solar_report.validate_claim_boundaries(
                'Drug-specific pharmacogenetic evidence exists for diazepam CYP2C19/CYP3A4, '
                'lorazepam UGT2B15 and fluvoxamine CYP2D6.')

    def test_reader_visible_instruction_compliance_is_rejected(self):
        for text in [
            'Citation policy and writing instructions are not explained in the report body.',
            'Citation policy and these writing instructions are not explained in the report body.',
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'Writing instructions'):
                run_solar_report.validate_claim_boundaries(text)

    def test_solar_authorship_statement_is_allowed(self):
        run_solar_report.validate_claim_boundaries(
            'Solar Pro4 wrote the manuscript using frozen data and supplied writing instructions. '
            'Data curation and analysis code were prepared separately.')

    def test_diazepam_genotype_and_inhibition_roles_are_distinct(self):
        run_solar_report.validate_claim_boundaries(
            'The diazepam study genotyped CYP2C19; CYP3A4 was pharmacologically inhibited '
            'by diltiazem. These are separate evidence roles.')

    def test_settings_list_cannot_pool_two_genes_as_pgx(self):
        with self.assertRaisesRegex(ValueError, 'CYP3A4 was pharmacologically inhibited'):
            run_solar_report.validate_claim_boundaries(
                'Drug-specific pharmacogenetic evidence exists from separate settings: '
                'diazepam CYP2C19 and CYP3A4 from a diltiazem study [4], lorazepam '
                'UGT2B15 with valproate or rifampin [6], and fluvoxamine CYP2D6 '
                'from CPIC guideline synthesis [10].')

    def test_separate_pgx_and_enzyme_inhibition_in_one_paragraph_are_allowed(self):
        run_solar_report.validate_claim_boundaries(
            'Drug-specific pharmacogenetic evidence exists for diazepam CYP2C19 '
            'from the diltiazem study. In that study CYP3A4 was pharmacologically '
            'inhibited rather than genotyped.')

    def test_abstract_cannot_list_inhibition_as_pgx_evidence(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        doc['abstract'] += (
            ' Drug-specific pharmacogenetic evidence exists for CYP2C19, CYP2D6, UGT2B15, '
            'and CYP3A4, but exact-pair genotype-stratified clinical harm remains unestablished.')
        with self.assertRaisesRegex(ValueError, 'CYP3A4 was pharmacologically inhibited'):
            run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_cyp3a4_in_mixed_evidence_or_negated_pgx_list_is_allowed(self):
        for text in [
            'Pharmacogenetic evidence exists for CYP2C19, CYP2D6, and UGT2B15, '
            'while CYP3A4 was pharmacologically inhibited.',
            'Pharmacogenetic evidence exists for CYP2C19, but not CYP3A4.',
            'No included pharmacogenetic evidence exists for CYP3A4.',
            'We did not find pharmacogenetic evidence for CYP3A4.',
            'Pharmacogenetic evidence for CYP3A4, unlike CYP2C19, was not reported in E05.',
            'Pharmacogenetic evidence exists for CYP2C19, CYP2D6, and UGT2B15; '
            'CYP3A4 inhibition was studied separately.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_abstract_cannot_list_cyp3a4_inhibition_as_pgx_evidence(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        doc['abstract'] += (
            ' Drug-specific pharmacogenetic evidence exists for CYP2C19, CYP2D6, UGT2B15 '
            'and CYP3A4 inhibition, but exact-pair genotype-stratified clinical harm remains unestablished.')
        with self.assertRaisesRegex(ValueError, 'CYP3A4 was pharmacologically inhibited'):
            run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_directional_completeness_instruction_does_not_belong_in_prose(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        hypothesis = doc['sections'][5]['blocks'][1]
        hypothesis['text'] += ' A comparison without a predicted direction would be incomplete.'
        with self.assertRaisesRegex(ValueError, 'Writing instructions'):
            run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_first_five_sections_cannot_move_all_body_citations_to_captions(self):
        root = Path(__file__).resolve().parents[2]
        saved_report = (root/'report/solar_report.json').read_bytes()
        for section_number in range(1, 6):
            with self.subTest(section=section_number):
                doc = json.loads(saved_report)
                blocks = doc['sections'][section_number - 1]['blocks']
                caption = next(block for block in blocks if 'caption' in block)
                for block in blocks:
                    if block['type'] == 'paragraph':
                        citations = re.findall(r'\[[0-9,;\s]+\]', block['text'])
                        caption['caption'] += ' ' + ' '.join(citations)
                        block['text'] = re.sub(r'\s*\[[0-9,;\s]+\]', '', block['text'])
                with self.assertRaisesRegex(ValueError, rf'Section {section_number} paragraph 1.*source citation'):
                    run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_section_one_cannot_move_candidate_sources_out_of_its_body(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        blocks = doc['sections'][0]['blocks']
        table = next(block for block in blocks if block['type'] == 'table')
        candidate_ids = {'3', '7', '12', '13', '14'}

        def remove_candidate_ids(match):
            kept = [source_id for source_id in re.findall(r'\d+', match[0])
                    if source_id not in candidate_ids]
            return f" [{', '.join(kept)}]" if kept else ''

        for block in blocks:
            if block['type'] == 'paragraph':
                block['text'] = re.sub(r'\s*\[[0-9,;\s]+\]', remove_candidate_ids, block['text']) + ' [1]'
        table['note'] = table.get('note', '') + ' [3, 7, 12, 13, 14]'
        with self.assertRaisesRegex(ValueError, 'Section 1.*candidate source citations.*3, 7, 12, 13, 14'):
            run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_coverage_note_cannot_call_both_fluvoxamine_forms_salts(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        table = next(block for block in doc['sections'][1]['blocks'] if block['type'] == 'table')
        table['note'] = (
            'ChEMBL identity and assay connections cover diazepam, lorazepam, and fluvoxamine '
            'in two salt forms; alprazolam received INCB-PubChem identity confirmation and literature extension only.')
        with self.assertRaisesRegex(ValueError, 'fluvoxamine free form and maleate salt'):
            run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_coverage_table_requires_role_text_in_every_row(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        table = next(block for block in doc['sections'][1]['blocks'] if block['type'] == 'table')
        # The first fresh editorial candidate inserted bare citation IDs in every role cell.
        citation_only = ('23, 24', '16', '17', '18', '19', '20', '21', '22', '25', '15')
        for index, row in enumerate(table['rows']):
            original_role = row[2]
            for replacement in (citation_only[index], '[' + citation_only[index] + ']', ' — '):
                with self.subTest(source=row[0], replacement=replacement):
                    row[2] = replacement
                    with self.assertRaisesRegex(ValueError, r'Table 2.*connection/use.*role text'):
                        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
                row[2] = original_role

    def test_coverage_table_accepts_roles_with_citations_and_identifiers(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root/'report/solar_report.json').read_bytes())
        table = next(block for block in doc['sections'][1]['blocks'] if block['type'] == 'table')
        table['rows'][0][2] = '[23, 24] Teaching dataset for identity matching'
        table['rows'][1][2] = 'CID 3016 → CHEMBL12 identity bridge [16, 17]'
        table['rows'][3][2] = 'P33261 → ENSG00000165841 for the gene cross-reference [18]'
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_fluvoxamine_free_form_and_maleate_salt_are_allowed(self):
        for text in [
            'ChEMBL represents fluvoxamine in two chemical forms, the free form and the maleate salt.',
            'A separate database describes two salt forms for another compound.',
            'ChEMBL does not represent fluvoxamine in two salt forms.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_label_retelling_is_not_a_chemical_gene_edge(self):
        with self.assertRaisesRegex(ValueError, 'Panel C'):
            run_solar_report.validate_claim_boundaries(
                'Panel B shows five typed chemical-gene relations: C01 and C02 use the '
                'diltiazem partner study, C03 is ex vivo probe inhibition, C05 is lorazepam '
                'genotype and clearance, and E02 retells E01.')

    def test_exact_pair_study_is_not_unique_without_genotype_qualification(self):
        with self.assertRaisesRegex(ValueError, 'E16 and E17'):
            run_solar_report.validate_claim_boundaries(
                'E16 [5] is the only exact alprazolam–fluvoxamine pair study and '
                'measured plasma concentrations and CYP2C19 allele groups.')

    def test_genotyped_exact_pair_study_can_be_distinguished(self):
        for text in [
            'E16 is the only genotyped exact alprazolam–fluvoxamine pair study in this extract; '
            'E17 also tested the exact pair but reported no genotype stratification.',
            'E16 is the only exact alprazolam–fluvoxamine pair study with genotype data '
            'in this extract. E17 also studied this pair.',
        ]:
            run_solar_report.validate_claim_boundaries(text)

    def test_nonsignificant_parent_peak_is_not_unchanged(self):
        with self.assertRaisesRegex(ValueError, 'parent peak'):
            run_solar_report.validate_claim_boundaries(
                'Diazepam clearance decreased and half-life increased during '
                'fluvoxamine coadministration; parent peak unchanged')
        run_solar_report.validate_claim_boundaries(
            'The parent peak concentration was not significantly different; '
            'this does not establish equal concentrations.')
        run_solar_report.validate_claim_boundaries(
            'The data do not establish that the parent peak was unchanged.')

    def test_coverage_table_cannot_describe_false_citation_placement(self):
        with self.assertRaisesRegex(ValueError, 'Writing instructions'):
            run_solar_report.validate_claim_boundaries(
                'Individual clinical papers and database APIs are cited in their '
                'respective evidence rows, not in this coverage table.')
        run_solar_report.validate_claim_boundaries(
            'Record counts describe this project\'s stored extracts, not the full databases.')

    def test_table_note_cannot_publish_result_writing_instructions(self):
        for text in [
            'Non-significance is not expressed as unchanged or as no difference.',
            'The included extract has reported means and p-values without CI/SD '
            'or patient-level data; error bars are not invented.',
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'Writing instructions'):
                run_solar_report.validate_claim_boundaries(text)

    def test_table_note_may_state_observed_nonsignificance_and_uncertainty_limits(self):
        for text in [
            'The reported parent-drug peak concentration difference was not significant. '
            'This does not establish equal concentrations.',
            'The abstract provides means and p-values without SDs or confidence intervals.',
            'Figure 3 omits error bars because the abstract did not report dispersion.',
            'Within-study mean ratios are shown without error bars.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_captions_and_notes_cannot_describe_drafting_rules(self):
        for text in [
            'Reported means and p-values are included without invented error bars.',
            'Figure 3 uses reported means without fabricated error bars.',
            'Connection/use describes the actual linkage or analytical role, not a citation number.',
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'Writing instructions'):
                run_solar_report.validate_claim_boundaries(text)
        for text in [
            'Extracted information and cross-source linkage by data source.',
            'Figure 3 presents ratios of reported means without error bars.',
            'The source abstract does not report dispersion or confidence intervals.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_section_five_prose_requires_typed_pgx_sources(self):
        report = Path(__file__).resolve().parents[2] / 'report/solar_report.json'
        diazepam = ('In diazepam participants, CYP2C19 was genotyped and diltiazem inhibited CYP3A4 [4].')
        lorazepam = ('Lorazepam clearance differed by UGT2B15 genotype in a study with other partners [6].')
        fluvoxamine = ('The fluvoxamine–CYP2D6 evidence is a CPIC guideline synthesis [10].')
        alprazolam = ('The two alprazolam studies concern differing populations and outcomes [2,5].')
        cases = [
            ('Figure 5 shows pair evidence and pharmacogenetic data by drug [4,6,10,2,5].', 'E05'),
            ('The diazepam and diltiazem study covers CYP2C19 and CYP3A4 [4]. '
             + lorazepam + ' ' + fluvoxamine + ' ' + alprazolam, 'E05'),
            (diazepam + ' Lorazepam clearance differed by UGT2B15 genotype [6]. '
             + fluvoxamine + ' ' + alprazolam, 'E04'),
            (diazepam + ' ' + lorazepam + ' CYP2D6 and fluvoxamine appear in the data [10]. '
             + alprazolam, 'E06'),
            (diazepam.replace('[4]', '[10]') + ' ' + lorazepam + ' ' + fluvoxamine + ' ' + alprazolam, 'E05'),
        ]
        for prose, missing in cases:
            with self.subTest(missing=missing, prose=prose), self.assertRaisesRegex(ValueError, missing):
                doc = json.loads(report.read_bytes())
                blocks = doc['sections'][4]['blocks']
                blocks[-1]['caption'] += ' ' + ' '.join([diazepam, lorazepam, fluvoxamine])
                blocks[1]['text'] = prose
                run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        doc = json.loads(report.read_bytes())
        blocks = doc['sections'][4]['blocks']
        blocks[0]['text'] += ' ' + lorazepam
        blocks[1]['text'] = ' '.join([fluvoxamine, diazepam, alprazolam])
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_e03_no_larger_mean_decrement_cannot_become_smaller(self):
        for text in [
            'Its label-described study [15] reports no significant PK interaction '
            'and a descriptively smaller average cognitive decrement.',
            'A separate label-described study in twelve healthy men reported no significant '
            'lorazepam PK interaction and a descriptively smaller average cognitive decrement [15].',
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'no larger'):
                run_solar_report.validate_claim_boundaries(text)
        for text in [
            'The label-described study reports no larger average cognitive decrement.',
            'E03 reported no greater mean cognitive decrement with coadministration.',
            'The label-described study did not report a smaller average cognitive decrement.',
            'It would be incorrect to conclude that the label reported a smaller average cognitive decrement.',
            'We hypothesize a smaller average cognitive decrement in a future comparison.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_fresh_e03_rejects_h_source_name_error_without_blocking_saved_replay(self):
        report = Path(__file__).resolve().parents[2] / 'report'
        doc = json.loads((report / 'solar_report.json').read_bytes())
        content = json.loads((report / 'solar_content.json').read_bytes())
        doc['sections'][3]['blocks'][0]['text'] = (
            'The diazepam study reported decreased clearance and increased half-life in healthy volunteers [1]; '
            'the lorazepam label describes a separate small study with no significant PK interaction '
            'and no larger mean cognitive decrement [15].')
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        with self.assertRaisesRegex(ValueError, 'fluvoxamine.*lorazepam'):
            run_solar_report.validate_fresh_response(content, doc)

    def test_fresh_e03_source_attribution_allows_correct_or_nonasserted_references(self):
        report = Path(__file__).resolve().parents[2] / 'report'
        content = json.loads((report / 'solar_content.json').read_bytes())
        for text in [
            'The fluvoxamine label describes the separate lorazepam study [15].',
            'The lorazepam section of the fluvoxamine label summarizes the separate study [15].',
            'The comparator is described in the fluvoxamine label, not in the lorazepam label [15].',
            'The fluvoxamine label rather than the lorazepam label describes E03 [15].',
            'It would be incorrect to say that the lorazepam label describes E03. '
            'The source is the fluvoxamine label [15].',
            'It is not true that the label for lorazepam reported E03. The fluvoxamine label is the source [15].',
            'The wording "the lorazepam label describes E03" misidentifies the fluvoxamine source [15].',
        ]:
            with self.subTest(text=text):
                doc = json.loads((report / 'solar_report.json').read_bytes())
                doc['sections'][3]['blocks'][0]['text'] = text
                run_solar_report.validate_fresh_response(content, doc)

    def test_fresh_e03_source_attribution_covers_abstract_caption_and_table_cells(self):
        report = Path(__file__).resolve().parents[2] / 'report'
        content = json.loads((report / 'solar_content.json').read_bytes())
        baseline = json.loads((report / 'solar_report.json').read_bytes())
        baseline['sections'][3]['blocks'][0]['text'] = (
            'The separate lorazepam study is described in section 7.2 of the fluvoxamine label [15].')
        run_solar_report.validate_fresh_response(content, baseline)
        for location in ('abstract', 'caption', 'table cell'):
            with self.subTest(location=location):
                doc = deepcopy(baseline)
                blocks = doc['sections'][3]['blocks']
                field, key = {
                    'abstract': (doc, 'abstract'),
                    'caption': (next(b for b in blocks if b['type'] == 'figure'), 'caption'),
                    'table cell': (next(b for b in blocks if b['type'] == 'table')['rows'][1], 3),
                }[location]
                field[key] += ' The label for lorazepam reports the comparator observation [15].'
                with self.assertRaisesRegex(ValueError, 'fluvoxamine.*lorazepam'):
                    run_solar_report.validate_fresh_response(content, doc)

    def test_chembl_identity_collection_is_not_all_classroom_anchors(self):
        with self.assertRaisesRegex(ValueError, 'ChEMBL collection'):
            run_solar_report.validate_claim_boundaries(
                'The extract began with classroom INCB identifiers and traced each anchor '
                'through PubChem to ChEMBL on CID and verified InChIKey.')
        for text in [
            'Identity checks traced each anchor through PubChem. Only the two core anchors '
            'had ChEMBL assay collection.',
            'We did not trace each anchor through PubChem to ChEMBL.',
            'Within the ChEMBL subset, we traced each anchor through PubChem to ChEMBL.',
            'For the two core anchors, we traced each anchor through PubChem to ChEMBL.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_final_paragraph_must_identify_author_and_both_offline_commands(self):
        report = Path(__file__).resolve().parents[2] / 'report/solar_report.json'
        authorship = 'Solar Pro4 drafted the English narrative.'
        analysis = 'Run python experiment/run.py'
        figures = 'and python experiment/visualization_v2/run.py.'
        repeat_design = ('An untested observational design could examine whether new fluvoxamine prescribing '
                         'in psychiatric outpatients is associated with greater psychomotor deterioration '
                         'in existing diazepam users than in existing lorazepam users.')
        cases = [
            (repeat_design, 'Solar Pro4 authorship'),
            (analysis + ' ' + figures, 'Solar Pro4 authorship'),
            ('Solar Pro4 did not author the report. ' + analysis + ' ' + figures, 'Solar Pro4 authorship'),
            (authorship + ' ' + analysis + '.', 'python experiment/visualization_v2/run.py'),
            (authorship + ' ' + figures, 'python experiment/run.py'),
        ]
        for text, message in cases:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                doc = json.loads(report.read_bytes())
                doc['sections'][5]['blocks'][-2]['text'] += f' {authorship} {analysis} {figures}'
                doc['sections'][5]['blocks'][-1]['text'] = text
                run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        doc = json.loads(report.read_bytes())
        doc['sections'][5]['blocks'][-1]['text'] = f'{authorship} {analysis} {figures}'
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def test_unreported_order_cannot_be_classified_as_nonrandomized(self):
        with self.assertRaisesRegex(ValueError, 'randomization'):
            run_solar_report.validate_claim_boundaries(
                '23 Japanese psychiatric outpatients; within-patient; order not randomized')
        run_solar_report.validate_claim_boundaries(
            '23 Japanese psychiatric outpatients; within-patient; randomization not reported.')
        run_solar_report.validate_claim_boundaries(
            'The available abstract did not establish whether the order was randomized.')

    def test_abstract_and_label_cannot_establish_unmeasured_harm(self):
        for text in [
            'These observations lack a head-to-head comparison; neither study estimated '
            'clinical harm incidence or synergistic toxicity.',
            'Neither of the two studies measured clinical harm incidence.',
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'source extracts'):
                run_solar_report.validate_claim_boundaries(text)
        for text in [
            'Neither the included abstract nor the label reported clinical harm incidence.',
            'The source extracts cannot establish that neither study estimated clinical harm incidence.',
            'The available observations do not support a comparative harm estimate.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_ac50_context_uniqueness_must_be_scoped_to_its_profile(self):
        text = ('Across three filter profiles, strict retained 50 records and zero shared contexts; '
                'the only comparable context appeared under an AC50-inclusive alternative.')
        with self.assertRaisesRegex(ValueError, 'AC50-inclusive profile'):
            run_solar_report.validate_claim_boundaries(text)
        for text in [
            'The AC50-inclusive profile yielded one shared context, and the quality-flagged '
            'profile yielded a different diagnostic context.',
            'The only comparable context within the AC50-inclusive profile came from PMID 37468498.',
            'It would be misleading to say that the only comparable context appeared under '
            'an AC50-inclusive alternative.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_separate_study_summaries_do_not_pool_reported_means(self):
        for text in [
            'Generalization is limited by aggregation of reported means from different small groups '
            'without patient-level data or genotype-stratified clinical harm.',
            'The figure pools reported means across the two studies.',
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'Across-study pooling'):
                run_solar_report.validate_claim_boundaries(text)
        for text in [
            'Small samples and separately reported study summaries limit generalization.',
            'The ratios use reported means from E01 alone. E03 is summarized qualitatively.',
            'The figure does not pool reported means across studies.',
            'The comparison uses separate summaries without aggregation of reported means '
            'from different small groups.',
        ]:
            with self.subTest(text=text):
                run_solar_report.validate_claim_boundaries(text)

    def test_diazepam_conditions_do_not_become_two_different_drugs(self):
        with self.assertRaisesRegex(ValueError, 'control and coadministration'):
            run_solar_report.validate_claim_boundaries(
                '8 healthy volunteers, within-subject, single diazepam versus repeated fluvoxamine')
        run_solar_report.validate_claim_boundaries(
            '8 healthy volunteers: diazepam alone versus diazepam during fluvoxamine treatment.')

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

    def test_fourteen_days_written_as_words_preserves_the_hypothesis(self):
        for duration in ['14', 'fourteen']:
            sentence = (
                'The target population is psychiatric outpatients. The exposure is a new '
                'fluvoxamine prescription among existing diazepam users and existing lorazepam users. '
                f'The outcome is standardized psychomotor performance during the first {duration} days, '
                'with the expectation of greater deterioration in diazepam users than in lorazepam users.')
            with self.subTest(duration=duration):
                run_solar_report.validate_directional_hypothesis(
                    {'blocks': [{'type': 'paragraph', 'text': sentence}]})

    def test_endpoint_before_deterioration_preserves_direction_and_comparator(self):
        paragraph = (
            'An untested observation hypothesis would ask whether, among psychiatric outpatients, '
            'the first 14 days after a newly observed fluvoxamine prescription are associated with '
            'greater standardized psychomotor performance deterioration in existing diazepam users '
            'than in existing lorazepam users. This direction is a prediction not verified in this '
            'project and not an observed clinical result; it would use existing care records not yet '
            'collected, with adjustment candidates including baseline performance, age, indication, '
            'other sedatives, and exposure duration, and pharmacokinetic or genotype data if available. '
            'A precise near-null or opposite-direction estimate for this predicted contrast would weaken '
            'the hypothesis, and a wide interval would indicate uncertainty; this hypothesis does not '
            'imply that existing studies already show this effect or that any individual patient\'s '
            'outcome is predictable.'
        )
        cases = [
            ('qualified endpoint', paragraph, True),
            ('negated contrast', paragraph.replace('with greater', 'with no greater'), False),
            ('reversed comparator', paragraph.replace('diazepam users than in existing lorazepam users',
                                                      'lorazepam users than in existing diazepam users'), False),
        ]
        for label, text, valid in cases:
            with self.subTest(label=label):
                section = {'blocks': [{'type': 'paragraph', 'text': text}]}
                if valid:
                    run_solar_report.validate_directional_hypothesis(section)
                else:
                    with self.assertRaisesRegex(ValueError, 'Section 6 must predict greater deterioration'):
                        run_solar_report.validate_directional_hypothesis(section)

    def test_direction_allows_equivalent_noun_and_verb_phrasing(self):
        paragraph = (
            'In psychiatric outpatients, after a clinically observed new fluvoxamine prescription, '
            'standardized psychomotor performance over the first 14 days is expected to deteriorate more '
            'in existing diazepam users than in existing lorazepam users. This comparison would use '
            'existing care records not yet collected, with adjustment candidates including baseline '
            'performance, age, indication, other sedatives, and exposure duration; pharmacokinetic '
            'and genotype data, if available, would be used. A precise near-null or opposite-direction '
            'estimate for the stated prediction would weaken the hypothesis, and a wide interval would '
            'be an uncertain result. This direction is an untested prediction from this project, not '
            'an observed clinical outcome.'
        )
        phrase = 'is expected to deteriorate more'
        variants = {
            'is expected to deteriorate more': True,
            'is expected to worsen to a greater extent': True,
            'is expected to decline more': True,
            'is expected to show a larger decline': True,
            'is expected to show more pronounced worsening': True,
            'is expected to show greater impairment': True,
            'is not expected to deteriorate more': False,
            'is never predicted to decline more': False,
            'is expected to show no larger decline': False,
            'is expected to show no evidence of greater impairment': False,
            'is expected to deteriorate no more': False,
            'is expected to deteriorate more slowly': False,
            'is expected to deteriorate': False,
            'is expected to improve more': False,
        }
        cases = [(wording, paragraph.replace(phrase, wording), allowed) for wording, allowed in variants.items()]
        cases.extend([
            ('reversed comparator', paragraph.replace('diazepam users than in existing lorazepam users',
                                                      'lorazepam users than in existing diazepam users'), False),
            ('missing time window', paragraph.replace('over the first 14 days ', ''), False),
            ('missing target population', paragraph.replace('In psychiatric outpatients, ', ''), False),
        ])
        for label, text, allowed in cases:
            with self.subTest(label=label):
                section = {'blocks': [{'type': 'paragraph', 'text': text}]}
                if allowed:
                    run_solar_report.validate_directional_hypothesis(section)
                else:
                    with self.assertRaisesRegex(ValueError, 'Section 6 must predict greater deterioration'):
                        run_solar_report.validate_directional_hypothesis(section)


if __name__ == '__main__':
    unittest.main()
