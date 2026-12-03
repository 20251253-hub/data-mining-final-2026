"""Materialize a versioned, source-checked curation ledger, not a report.

Human evidence facts were checked against retrieved PubMed abstracts and SPL
sections. No patient-level data, additional effect estimates, or clinical advice
are generated. Edit this source to correct a curation, retaining the source ID.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae'


def save(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(rows[0])
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(rows)


def evidence():
    fields = ['evidence_id','case_id','drug_a','drug_b','gene','evidence_type','species','population',
              'n','endpoint','finding','direction','genotype_measured','exact_primary_pair',
              'independence_group','pmid','source_url','source_locator','review_scope','limitation']
    values = [
        ['E01','BZD_DIA_FVX','diazepam','fluvoxamine','','human_interaction_PK','Homo sapiens','healthy volunteers',8,
         'apparent oral clearance; half-life; parent-drug peak concentration','Within-subject diazepam clearance decreased; half-life increased. Active metabolite exposure also increased. Parent-drug geometric mean peak concentration did not differ significantly between conditions.',
         'PK_change_observed','not_reported','yes','PMID:7955810','7955810','https://pubmed.ncbi.nlm.nih.gov/7955810/',
         'Abstract: control versus concurrent fluvoxamine','abstract_checked','Small healthy-volunteer study. The abstract reports neither clinical harm incidence nor genotype-specific effects of coadministration.'],
        ['E02','BZD_DIA_FVX','diazepam','fluvoxamine','','regulatory_label_summary','Homo sapiens','healthy volunteers',8,
         'clearance','Label summarizes decreased clearance of diazepam and its active metabolite.',
         'supports_PK_change','not_reported','yes','PMID:7955810','7955810',LABEL,'SPL section 5.8 / Diazepam','full_label_section_checked',
         'Same study as E01; not independent replication. Chronic accumulation is a projection, not an observed chronic harm rate.'],
        ['E03','BZD_LOR_FVX','lorazepam','fluvoxamine','','human_interaction_summary_in_label','Homo sapiens','healthy men',12,
         'PK; cognitive function','No significant PK interaction reported; average cognitive decrements were not larger with coadministration than with lorazepam alone.',
         'PK_nonsignificant_cognition_descriptive','not_reported','comparison_pair','DailyMed:lorazepam_N12','',LABEL,
         'SPL section 7.2 / Lorazepam','full_label_section_checked',
         'Original publication not identified. Null result is not equivalence or general safety; lorazepam alone impaired cognition. Not head-to-head with E01.'],
        ['E04','PGX_LOR','lorazepam','valproate or rifampin','UGT2B15','human_genotype_PK_PD','Homo sapiens','healthy volunteers',24,
         'systemic clearance; psychomotor and subjective measures','UGT2B15 genotype was related to lorazepam clearance. Percent changes with metabolic inhibition/induction did not significantly differ by genotype.',
         'genotype_PK_difference','yes','no','PMID:15961980','15961980','https://pubmed.ncbi.nlm.nih.gov/15961980/',
         'Abstract: basal / inhibited / induced states','abstract_checked','Includes other interacting agents, not fluvoxamine. Genotype-specific effects cannot be transferred to the exact primary pair.'],
        ['E05','PGX_DIA','diazepam','diltiazem','CYP2C19','human_genotype_interaction_PK_PD','Homo sapiens','healthy volunteers',13,
         'AUC; half-life; pharmacodynamics','Diazepam PK differed by CYP2C19 phenotype and changed with diltiazem; pharmacodynamic differences between phases were not significant.',
         'PK_change_with_PD_null','yes','no','PMID:11560871','11560871','https://pubmed.ncbi.nlm.nih.gov/11560871/',
         'Abstract: randomized double-blind crossover','abstract_checked','Diltiazem is a different partner; PK differences do not establish cognitive harm or fluvoxamine-genotype interaction.'],
        ['E06','PGX_FVX','fluvoxamine','','CYP2D6','clinical_guideline','Homo sapiens','guideline synthesis','',
         'drug metabolism / genotype-informed prescribing evidence','CPIC serotonin reuptake inhibitor guideline contains fluvoxamine-CYP2D6 guidance.',
         'drug_gene_guideline','yes_in_underlying_evidence','no','GUIDELINE:37032427','37032427','https://pubmed.ncbi.nlm.nih.gov/37032427/',
         'CPIC pair_view CYP2D6/fluvoxamine + guideline','metadata_and_pair_table_checked','Not a new clinical trial; guideline membership alone does not imply every listed gene-drug pair has an actionable recommendation.'],
        ['E07','PGX_CYP2C19','fluvoxamine','S-mephenytoin probe','CYP2C19','human_liver_microsome_genotype','Homo sapiens','donor liver microsomes',40,
         'probe metabolism','Genotype and clinical donor factors did not completely predict measured metabolism; fluvoxamine inhibited probe metabolism across genotype groups.',
         'mechanistic_inhibition','yes','no','PMID:37361233','37361233','https://pubmed.ncbi.nlm.nih.gov/37361233/',
         'Abstract: microsomal phenoconversion experiments','abstract_checked','Ex vivo liver and a probe substrate; not brain tissue, patient adverse events or the diazepam pair.'],
        ['E08','ALT_CODEINE','codeine and other CYP2D6 opioids','CYP2D6 inhibitor medication','CYP2D6','human_genotype_interaction_cohort','Homo sapiens','pain patients in All of Us',31669,
         'pain-related emergency department visits','Reduced CYP2D6 activity considering genotype and inhibitors was associated with pain-related emergency visits; medication-specific analyses were heterogeneous.',
         'analgesic_failure_association','yes','no','PMID:40720122','40720122','https://pubmed.ncbi.nlm.nih.gov/40720122/',
         'Abstract: retrospective EHR/WGS cohort','abstract_checked','Total sample spans four opioids; not a codeine-specific sample or a specific antidepressant pair. Pain visits are not CNS toxicity.'],
        ['E09','ALT_METHADONE','methadone','fluvoxamine; concurrent diazepam','','human_case_report','Homo sapiens','one patient',1,
         'hypoventilation','Hypoventilation was reported after fluvoxamine was added to existing methadone and diazepam therapy.',
         'adverse_case_with_confounding','not_reported','no','PMID:10197892','10197892','https://pubmed.ncbi.nlm.nih.gov/10197892/',
         'Abstract: clinical course and medication history','abstract_checked','Fluvoxamine was added to stable methadone and diazepam; both background therapies were changed after admission. Concurrent diazepam and combined post-admission changes limit attribution; no isolated two-drug effect or incidence estimate.'],
        ['E10','ALT_METHADONE','methadone','','CYP2B6','clinical_guideline','Homo sapiens','guideline synthesis','',
         'PK versus actionable guidance','CPIC reviews CYP2B6-methadone evidence; genotype-guided changes lack sufficient support.',
         'limited_actionability','yes_in_underlying_evidence','no','GUIDELINE:38863207','38863207','https://pubmed.ncbi.nlm.nih.gov/38863207/',
         'CPIC guideline and pair_view','abstract_and_pair_table_checked','A guideline entry does not establish actionable treatment changes or mixture CNS toxicity.'],
        ['E11','ALT_MPH','methylphenidate','SSRIs (class comparison)','','human_psychiatric_cohort','Homo sapiens','adults with ADHD and depressive disorder',17234,
         '17 neuropsychiatric and other outcomes','No significant overall increase in adverse-event risk was reported for SSRI combination versus methylphenidate alone.',
         'no_significant_risk_increase','not_reported','no','PMID:39382893','39382893','https://pubmed.ncbi.nlm.nih.gov/39382893/',
         'Abstract: Korean claims cohort, propensity matching','abstract_checked','Observational claims; class-level primary comparison; genotype not measured. Null result is not proof of universal safety.'],
        ['E12','PGX_MPH','methylphenidate','','CES1','human_genotype_PK','Homo sapiens','selected healthy volunteers',44,
         'd-methylphenidate AUC','CES1 variants were associated with drug exposure in a genotype-selected study.',
         'genotype_PK_difference','yes','no','PMID:28087982','28087982','https://pubmed.ncbi.nlm.nih.gov/28087982/',
         'Abstract: genotype-selected prospective study','abstract_checked','44 treated participants were selected from 200 genotyped volunteers; not a study of SSRI coadministration.'],
        ['E13','NEURAL_TARGET','diazepam; lorazepam','','GABA-A receptor subtypes','recombinant_receptor_and_mouse','mixed experimental systems','recombinant receptor assays; mice','',
         'receptor currents; loss of righting reflex','Benzodiazepine responses depended on receptor subtype and experimental concentration regime.',
         'target_context_dependency','no','no','PMID:35008465','35008465','https://pubmed.ncbi.nlm.nih.gov/35008465/',
         'Abstract: voltage clamp and mouse experiment','abstract_checked','Not a mixture study or human toxicity evidence; high experimental concentrations must not be extrapolated to human exposure.'],
        ['E14','PSYCHIATRIC_CONTEXT','fluvoxamine','','','regulatory_indication','Homo sapiens','patients with OCD','',
         'obsessions and compulsions','Official label includes OCD indication and describes placebo-controlled trials.',
         'treatment_context','not_reported','no','DailyMed:OCD_indication','',LABEL,
         'SPL sections 1.1 and 14.1','full_label_section_checked','Indication is not evidence that fluvoxamine causes OCD or that metabolism genes cause OCD.'],
        ['E15','METABOLISM_CONTEXT','fluvoxamine','','CYP2C19; CYP3A4; CYP2D6','regulatory_metabolism_summary','Homo sapiens','mixed label evidence','',
         'enzyme inhibition and metabolism','Label describes oxidative-enzyme inhibition and CYP2D6-related fluvoxamine metabolism; glucuronidation-cleared benzodiazepines are discussed separately.',
         'metabolism_context','mixed','no','DailyMed:CYP_summary','',LABEL,
         'SPL sections 5.8 and 7.1','full_label_section_checked','Different evidence supports different enzymes; CYP3A4 source includes limited in-vitro data. No clinical rate or joint-genotype interaction inferred.'],
        ['E16','BZD_ALP_FVX','alprazolam','fluvoxamine','CYP2C19','human_genotype_interaction_PK','Homo sapiens','Japanese psychiatric outpatients',23,
         'plasma alprazolam concentration; variability by genotype','Mean plasma alprazolam concentrations increased during coadministration; variability of concentration changes differed across groups with zero, one or two CYP2C19 mutated alleles.',
         'PK_increase_genotype_variability','yes','extension_pair','PMID:12698310','12698310','https://pubmed.ncbi.nlm.nih.gov/12698310/',
         'Abstract: within-patient monotherapy and coadministration observations','abstract_checked',
         'No randomized order established; group counts, CI and confounder control unavailable in abstract. Reported variance difference is not a genotype-by-treatment mean interaction coefficient. Genotype-stratified clinical harm was not reported in the abstract.'],
        ['E17','BZD_ALP_FVX','alprazolam','fluvoxamine','','human_interaction_PK_PD','Homo sapiens','healthy men; three parallel groups of 20',60,
         'drug concentration; half-life; psychomotor performance','The combination increased alprazolam exposure and produced greater psychomotor performance reductions on the final assessment day.',
         'PK_and_psychomotor_change','not_reported','extension_pair','PMID:8005185','8005185','https://pubmed.ncbi.nlm.nih.gov/8005185/',
         'Abstract: three parallel groups, repeated administration','abstract_checked',
         'Healthy volunteers and short follow-up; no genotype-stratified clinical outcomes. Do not pool with E16 as if the same patients or study.'],
    ]
    rows=[dict(zip(fields, r)) for r in values]
    designs={'E01':'Within-person control versus single diazepam administration during repeated fluvoxamine treatment.',
             'E02':'Label retelling of E01; single diazepam during repeated fluvoxamine.',
             'E03':'Single lorazepam with repeated fluvoxamine; study-design details not fully stated in label.',
             'E04':'Genotype groups in basal, inhibited and induced states; partners were valproate/rifampin, not fluvoxamine.',
             'E05':'Randomized double-blind placebo/diltiazem crossover; CYP2C19 groups.',
             'E16':'Each outpatient assessed around alprazolam monotherapy and fluvoxamine coadministration; order not established as randomized.',
             'E17':'Parallel groups: fluvoxamine, alprazolam, or combination; psychomotor/memory assessments on three days.'}
    for row in rows: row['comparison_design']=designs.get(row['evidence_id'],'See source_locator; preserve the source-specific design and review scope.')
    return rows


def main():
    curated = ROOT / 'data/curated'
    rows = evidence()
    save(curated/'clinical_evidence.csv', rows)
    screen_fields = ['candidate_id','anchor','partner','incb_anchor_id','identity_source_row','direct_human_evidence',
                     'psychiatric_context','individual_difference_evidence','comparator_or_counterevidence',
                     'decision','reason','evidence_ids','remaining_gap']
    screen = [
        ['BZD_DIA_FVX','diazepam','fluvoxamine','PD 006','Green:129','PK study n=8','OCD treatment context',
         'drug-specific CYP2C19 and CYP2D6 evidence','lorazepam comparator; PD-null related study','main_case',
         'Same-partner metabolic comparator plus actual human PK and traceable PGx evidence','E01;E02;E05;E06;E07;E14','No exact-pair genotype-stratified clinical harm data'],
        ['BZD_LOR_FVX','lorazepam','fluvoxamine','PL 004','Green:148','label-described study n=12','same fluvoxamine context',
         'UGT2B15 drug-specific human study','no significant PK interaction; no larger mean cognitive decrement described in small study','mechanistic_comparator',
         'Makes the hypothesis discriminating: metabolism route rather than common receptor alone','E03;E04;E14','Not head-to-head; no equivalence margin; original publication not identified'],
        ['BZD_ALP_FVX','alprazolam','fluvoxamine','PA 004','Green:110','primary PK/PD study; primary psychiatric-patient PGx study','psychiatric outpatients directly sampled',
         'CYP2C19 alleles and exact-pair PK measured in same patients','same partner with different evidence designs','PGx_extension',
         'Adds actual psychiatric-patient genotype/interaction observations; complements rather than replaces metabolic contrast','E16;E17',
         'Genotype-linked variability is not a mean interaction coefficient; no genotype-stratified clinical adverse events; full-text review pending'],
        ['ALT_CODEINE','codeine','CYP2D6 inhibitor antidepressant class','NC 005','Yellow:172','multi-opioid genotype/interaction cohort','antidepressant comedication context',
         'genotype and inhibitors measured jointly','activation can fall when metabolism is inhibited','directional_counterexample',
         'Tests whether the interpretation incorrectly treats all metabolic inhibition as toxicity increase','E08','Specific antidepressant pair and codeine-specific CNS outcome not established'],
        ['ALT_METHADONE','methadone','fluvoxamine','NM 002','Yellow:78','confounded case report','opioid-use-disorder context requires separate evidence',
         'CYP2B6 guideline with limited actionability','concurrent diazepam confounds case','defer',
         'Clinical CNS outcome exists but attribution and PGx actionability are weaker','E09;E10','No independent two-drug effect or incidence estimate'],
        ['ALT_MPH','methylphenidate','SSRIs','PM 007','Green:69','large psychiatric claims cohort','ADHD with depressive disorder directly sampled',
         'separate CES1 PK study','cohort found no significant overall increase','alternative_if_scope_changes',
         'Strong psychiatric clinical comparator but class-level pairing and disjoint genetic study complicate main mechanism','E11;E12','No joint genotype-by-SSRI evidence; cohort raw data not openly available'],
    ]
    save(curated/'candidate_screen.csv',[dict(zip(screen_fields,r)) for r in screen])
    measures = [
        dict(measure_id='M01',evidence_id='E01',study_id='PMID:7955810',drug='diazepam',endpoint='apparent oral clearance',
             baseline=0.40,coadministration=0.14,units='mL/min/kg',summary_statistic='reported mean',n=8,published_p='p<0.01',
             uncertainty='CI/SD not supplied in abstract; do not invent error bars'),
        dict(measure_id='M02',evidence_id='E01',study_id='PMID:7955810',drug='diazepam',endpoint='elimination half-life',
             baseline=51,coadministration=118,units='hours',summary_statistic='reported mean',n=8,published_p='p<0.01',
             uncertainty='CI/SD not supplied in abstract; do not invent error bars'),
    ]
    save(curated/'clinical_measurements.csv',measures)
    fields=['edge_id','chemical','gene','relation','species','evidence_type','study_id','source_evidence_id','limitation']
    edges=[
        ['C01','diazepam','CYP2C19','metabolized_by','Homo sapiens','human_PK_literature','PMID:11560871','E05','Metabolism relation; genotype/interaction study uses diltiazem'],
        ['C02','diazepam','CYP3A4','metabolized_by','Homo sapiens','human_PK_literature','PMID:11560871','E05','Partner diltiazem, not direct measurement of fluvoxamine pair'],
        ['C03','fluvoxamine','CYP2C19','inhibits_probe_metabolism','Homo sapiens','human_liver_microsome','PMID:37361233','E07','Ex vivo probe; not a patient-level toxicity effect'],
        ['C04','fluvoxamine','CYP3A4','inhibition_annotation','Homo sapiens','regulatory_label','DailyMed:CYP_summary','E15','Limited in-vitro source and label summary; not independently measured in this project'],
        ['C05','lorazepam','UGT2B15','genotype_metabolism_association','Homo sapiens','human_PGx','PMID:15961980','E04','No fluvoxamine treatment in this experiment'],
        ['C06','fluvoxamine','CYP2D6','genotype_PK_association','Homo sapiens','guideline_synthesis','GUIDELINE:37032427','E06','Drug-only PGx; not a disease susceptibility or pair-specific harm edge'],
    ]
    save(curated/'mechanistic_edges.csv',[dict(zip(fields,r)) for r in edges])
    # Raw JSON is already source-frozen; reject any API filter mismatch.
    pgx=[]
    wanted={'diazepam':'CYP2C19','lorazepam':'UGT2B15','fluvoxamine':'CYP2D6'}
    for drug,gene in wanted.items():
        path=ROOT/f'data/raw/support/clinpgx_summary_{drug}.json'
        if not path.exists(): continue
        payload=json.loads(path.read_text(encoding='utf-8'))
        if payload.get('status') != 'success': raise ValueError(f'ClinPGx failure: {drug}')
        for rec in payload.get('data',[]):
            genes=[g['symbol'] for g in rec.get('location',{}).get('genes',[])]
            drugs=[d['name'].lower() for d in rec.get('relatedChemicals',[])]
            if gene not in genes or drug not in drugs:
                raise ValueError(f'ClinPGx filter mismatch: {drug}/{gene}')
            location=rec.get('location',{})
            pgx.append(dict(drug=drug,gene=gene,annotation_id=rec['id'],accession_id=rec.get('accessionId',''),
                            level=rec.get('levelOfEvidence',{}).get('term',''),evidence_types=';'.join(rec.get('types',[])),
                            variant_or_haplotypes=location.get('displayName',''),build=location.get('buildVersion',''),
                            gene_ids=';'.join(g['id'] for g in location.get('genes',[])),
                            drug_ids=';'.join(d['id'] for d in rec.get('relatedChemicals',[])),
                            guideline_ids=';'.join(g['id'] for g in rec.get('relatedGuidelines',[])),
                            disease_names=';'.join(d.get('name','') for d in rec.get('relatedDiseases',[])),
                            source_url=f"https://www.clinpgx.org/summaryAnnotation/{rec['id']}",
                            exact_pair_genotype_outcome='not_established',raw_path=path.relative_to(ROOT).as_posix()))
    if pgx: save(ROOT/'data/processed/clinpgx_annotations.csv',pgx)
    path=ROOT/'data/raw/support/cpic_pairs.json'
    if path.exists():
        pairs=json.loads(path.read_text(encoding='utf-8'))
        allowed={'fluvoxamine','diazepam','lorazepam','codeine','methadone'}
        if not isinstance(pairs,list) or any(r['drugname'] not in allowed for r in pairs):
            raise ValueError('CPIC filter mismatch')
        for r in pairs:
            r['source_url']='https://api.cpicpgx.org/v1/pair_view'
            r['interpretation']='Tracked pair / guideline membership is not itself an actionable recommendation'
        save(ROOT/'data/processed/cpic_pairs.csv',pairs)
    print(json.dumps({'clinical_evidence_records':len(rows),'candidate_directions':len(screen),'clinpgx_annotations':len(pgx)}))


if __name__ == '__main__': main()
