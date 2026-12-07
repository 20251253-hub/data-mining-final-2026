"""Offline, deterministic evidence integration. No clinical risk prediction."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import textwrap
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
NAMES = {'CHEMBL12':'diazepam','CHEMBL580':'lorazepam','CHEMBL814':'fluvoxamine'}
ORDER = ['diazepam','lorazepam','fluvoxamine']
COLORS = {'diazepam':'#31688e','lorazepam':'#35a184','fluvoxamine':'#9363aa'}
OCD_DISEASE_ID = 'MONDO_0008114'
ENSEMBL_GENE_ID = re.compile(r'(ENSG[0-9]{11})(?:\.[0-9]+)?')
STRICT_ACTIVITY_FILTER = {
    'endpoints': ['Ki', 'Kd', 'IC50', 'EC50'],
    'relation': '=',
    'unit': 'nM',
    'positive_only': True,
    'allowed_validity': ['', 'Manually validated'],
    'exclude_potential_duplicates': True,
}


def read(name, curated=False):
    return pd.read_csv(DATA/('curated' if curated else 'processed')/name, keep_default_na=False)


def jlist(value):
    return json.loads(value) if isinstance(value,str) and value else []


def stable_ensembl_gene_id(raw_id):
    match = ENSEMBL_GENE_ID.fullmatch(raw_id)
    return match[1] if match else ''


def alprazolam_endpoint_ownership(clinical):
    """Bind the named Figure 5 endpoints to the two independently curated cohorts."""
    expected = {
        'E16': ('12698310', 23, 'Japanese psychiatric outpatients',
                'plasma alprazolam concentration; variability by genotype', 'human_genotype_interaction_PK', 'yes'),
        'E17': ('8005185', 60, 'healthy men; three parallel groups of 20',
                'drug concentration; half-life; psychomotor performance', 'human_interaction_PK_PD', 'not_reported'),
    }
    selected = [row for row in clinical if row['evidence_id'] in expected]
    by_id = {row['evidence_id']: row for row in selected}
    if len(selected) != len(expected) or by_id.keys() != expected.keys():
        raise ValueError('Figure 5 requires one E16 and one E17 clinical source.')
    studies = {}
    for evidence_id, (pmid, n, population, endpoint, evidence_type, genotype_status) in expected.items():
        row = by_id[evidence_id]
        url = f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/'
        scope = {'drug_a': 'alprazolam', 'drug_b': 'fluvoxamine', 'pmid': pmid,
                 'n': str(n), 'population': population, 'endpoint': endpoint, 'evidence_type': evidence_type,
                 'genotype_measured': genotype_status, 'independence_group': f'PMID:{pmid}',
                 'source_url': url, 'review_scope': 'abstract_checked'}
        if any(str(row.get(key)) != value for key, value in scope.items()):
            raise ValueError(f'Figure 5 cohort, endpoint or citation source changed for {evidence_id}.')
        studies[evidence_id] = {'study_id': row['independence_group'], 'pmid': pmid, 'n': n,
                               'source_url': url, 'endpoint': endpoint, 'review_scope': row['review_scope']}
    return {'endpoints': {'pair_pk': ['E16', 'E17'], 'psychomotor': ['E17'], 'genotype_pk_variability': ['E16']},
            'studies': studies}


def alprazolam_matrix_row(ownership):
    endpoints = ownership['endpoints']
    pk = '_and_'.join(endpoints['pair_pk'])
    psychomotor, = endpoints['psychomotor']
    variability, = endpoints['genotype_pk_variability']
    return dict(drug='alprazolam', direct_pair_PK=f'observed_change_{pk}',
                direct_pair_cognition=f'psychomotor_change_{psychomotor}',
                drug_specific_PGx=f'pair_PK_genotype_measured_{variability}',
                exact_pair_genotype_outcome=f'PK_variability_only_{variability}',
                evidence_ids=';'.join(ownership['studies']))


def protein_disease_identifier_links(proteins, associations, queried_ids, query):
    """Audit each cross-reference separately, joining only on the stable gene ID."""
    crossrefs = []
    owners = {}
    for csv_row, protein in enumerate(proteins.itertuples(index=False), start=2):
        ids = [(raw_id, stable_ensembl_gene_id(raw_id))
               for raw_id in (jlist(protein.ensembl_gene_ids) or [''])]
        stable_ids = {stable_id for _, stable_id in ids if stable_id}
        for stable_id in stable_ids:
            owners.setdefault(stable_id, set()).add(csv_row)
        crossrefs.extend((csv_row, protein, raw_id, stable_id, len(stable_ids))
                         for raw_id, stable_id in ids)

    by_gene_id = {}
    for csv_row, association in enumerate(associations.itertuples(index=False), start=2):
        stable_id = stable_ensembl_gene_id(association.ensembl_gene_id)
        if stable_id and association.disease_id == OCD_DISEASE_ID and association.association_scope == 'direct_only':
            by_gene_id.setdefault(stable_id, []).append((csv_row, association))

    links = []
    for csv_row, protein, raw_id, stable_id, id_count in crossrefs:
        candidates = by_gene_id.get(stable_id, [])
        association = candidates[0][1] if len(candidates) == 1 else None
        if not raw_id:
            status = 'missing_uniprot_ensembl_id'
        elif not stable_id:
            status = 'invalid_uniprot_ensembl_id'
        elif len(owners[stable_id]) != 1:
            status = 'ambiguous_uniprot_stable_id'
        elif stable_id not in queried_ids:
            status = 'not_in_ot_query'
        elif not candidates:
            status = 'no_returned_association'
        elif association is None:
            status = 'ambiguous_ot_association'
        elif protein.gene_symbol != association.gene_symbol:
            status = 'gene_symbol_mismatch'
        else:
            status = 'matched_stable_id'
        channels = ''
        if status == 'matched_stable_id' and association.datasource_scores:
            channels = len({score['id'] for score in jlist(association.datasource_scores)})
        links.append({
            'gene_symbol': protein.gene_symbol,
            'uniprot_accession': protein.accession,
            'uniprot_csv_row': csv_row,
            'uniprot_source_request': protein.source_request,
            'uniprot_raw_path': protein.raw_path,
            'uniprot_ensembl_gene_id_raw': raw_id,
            'ensembl_gene_id_stable': stable_id,
            'uniprot_accession_stable_id_count': id_count,
            'disease_id': OCD_DISEASE_ID,
            'association_scope': 'direct_only',
            'ot_query_request': query['source_request'],
            'ot_query_raw_path': query['raw_path'],
            'ot_association_csv_rows': json.dumps([row_number for row_number, _ in candidates]),
            'ot_association_row_count': len(candidates),
            'ot_ensembl_gene_id_raw': association.ensembl_gene_id if association else '',
            'ot_gene_symbol': association.gene_symbol if association else '',
            'association_channel_count': channels,
            'link_status': status,
            'interpretation': 'Identifier cross-reference to returned disease association data; not a causal or risk estimate.',
        })
    return pd.DataFrame(links)


def integrate(out):
    out.mkdir(parents=True, exist_ok=True)
    tables=out/'tables'; tables.mkdir(exist_ok=True)
    def save(name, frame):
        if not isinstance(frame,pd.DataFrame): frame=pd.DataFrame(frame)
        frame.to_csv(tables/f'{name}.csv',index=False,lineterminator='\n',float_format='%.10g')
        return frame
    activities=read('public_activities.csv')
    assays=read('public_assays.csv')
    documents=read('public_documents.csv')
    components=read('public_target_components.csv')
    mechanisms=read('public_mechanisms.csv')
    proteins=read('public_uniprot.csv')
    clinical=read('clinical_evidence.csv',True)
    curated=read('mechanistic_edges.csv',True)
    pgx=read('clinpgx_annotations.csv')
    a=activities.merge(assays[['assay_chembl_id','assay_organism','confidence_score','relationship_type']],
                       on='assay_chembl_id',how='left',validate='many_to_one')
    a=a.merge(documents[['document_chembl_id','pubmed_id','doi']],on='document_chembl_id',how='left',validate='many_to_one').fillna('')
    a['drug']=a.parent_chembl_id.map(NAMES)
    a['numeric_standard_value']=pd.to_numeric(a.standard_value,errors='coerce')
    a['study_key']=a.apply(lambda r: 'PMID:'+str(r.pubmed_id) if str(r.pubmed_id) else
                          'DOI:'+str(r.doi).lower() if str(r.doi) else 'DOCUMENT:'+str(r.document_chembl_id),axis=1)
    # An exact nM result is eligible for contextual inspection, not automatically
    # a comparable potency, active result, or clinical effect.
    strict = STRICT_ACTIVITY_FILTER
    quantitative_base = a.standard_relation.eq(strict['relation']) & a.standard_units.eq(strict['unit'])
    if strict['positive_only']:
        quantitative_base &= a.numeric_standard_value.gt(0)
    if strict['exclude_potential_duplicates']:
        quantitative_base &= pd.to_numeric(a.potential_duplicate, errors='coerce').fillna(0).eq(0)
    strict_endpoints = a.standard_type.isin(strict['endpoints'])
    strict_validity = a.data_validity_comment.isin(strict['allowed_validity'])
    a['quantitative_eligible'] = quantitative_base & strict_endpoints & strict_validity
    def activity_status(row):
        comment=str(row.activity_comment).strip().lower()
        if comment in {'active','inhibitor [+]'}: return 'explicit_active_annotation'
        if comment in {'inactive','not active'}: return 'explicit_inactive_annotation'
        if 'inhibition < 50%' in comment: return 'screen_negative_at_reported_concentration'
        if 'inconclusive' in comment or comment=='not determined': return 'inconclusive_or_not_determined'
        if row.quantitative_eligible: return 'exact_quantitative_value_context_required'
        if str(row.standard_relation) in {'>','<','>=','<='}: return 'censored_bound_context_required'
        return 'other_context_required'
    a['evidence_status']=a.apply(activity_status,axis=1)
    save('activities_with_context',a.sort_values('activity_id'))
    audit=[]
    for drug in ORDER:
        part=a[a.drug.eq(drug)]
        audit.append(dict(drug=drug,all_human_target_BF_records=len(part),
                          quantitative_eligible=int(part.quantitative_eligible.sum()),
                          other_or_flagged_records=int((~part.quantitative_eligible).sum()),
                          distinct_assays=part.assay_chembl_id.nunique(),
                          distinct_document_keys=part.study_key.nunique(),
                          human_assay_organism_records=int(part.assay_organism.eq('Homo sapiens').sum()),
                          missing_assay_organism_records=int(part.assay_organism.eq('').sum())))
    coverage=save('activity_filter_audit',audit)
    eligible=a[a.quantitative_eligible].copy()
    # Cross-drug comparison only inside the same source assay, target, endpoint,
    # unit and document. Median aggregates replicate records within this context.
    groupcols=['assay_chembl_id','target_chembl_id','standard_type','standard_units','study_key']
    matched=eligible.groupby(groupcols+['drug'],dropna=False).agg(value=('numeric_standard_value','median'),
              records=('activity_id','size'),activity_ids=('activity_id',lambda x:';'.join(map(str,sorted(x))))).reset_index()
    sizes=matched.groupby(groupcols).drug.nunique().rename('drugs_in_context').reset_index()
    matched=matched.merge(sizes,on=groupcols)
    matched=matched[matched.drugs_in_context>=2].sort_values(groupcols+['drug'])
    save('matched_assay_contexts',matched)
    filter_profiles={
        'strict_primary':a.quantitative_eligible,
        'include_AC50_sensitivity':quantitative_base & (strict_endpoints | a.standard_type.eq('AC50')) & strict_validity,
        'allow_flagged_ranges_diagnostic':quantitative_base & strict_endpoints}
    diagnostics=[];diagnostic_rows=[]
    for profile,mask in filter_profiles.items():
        subset=a[mask]
        mult=subset.groupby(groupcols).drug.nunique().rename('drugs_in_context').reset_index()
        mult=mult[mult.drugs_in_context>=2]
        for drug in ORDER:
            diagnostics.append(dict(profile=profile,drug=drug,records=int(subset.drug.eq(drug).sum()),
                                    multi_drug_contexts_in_profile=len(mult),
                                    meaning='scope sensitivity only; AC50 and flagged values are not interchangeable with primary endpoints'))
        keep=subset.merge(mult,on=groupcols)
        if len(keep):
            keep=keep[['activity_id','drug',*groupcols,'standard_value','data_validity_comment']].copy()
            keep.insert(0,'profile',profile);diagnostic_rows.append(keep)
    save('quantitative_filter_sensitivity',diagnostics)
    save('sensitivity_matched_contexts',pd.concat(diagnostic_rows,ignore_index=True) if diagnostic_rows else
         pd.DataFrame(columns=['profile','activity_id','drug',*groupcols,'standard_value','data_validity_comment']))
    screens=a.groupby(['assay_chembl_id','target_chembl_id','study_key','drug']).agg(
        records=('activity_id','size'),statuses=('evidence_status',lambda x:';'.join(sorted(set(x)))),
        source_activity_ids=('activity_id',lambda x:';'.join(map(str,sorted(x))))).reset_index()
    skeys=['assay_chembl_id','target_chembl_id','study_key']
    counts=screens.groupby(skeys).drug.nunique().rename('drugs_in_context').reset_index()
    screens=screens.merge(counts,on=skeys)
    save('matched_screening_contexts',screens[screens.drugs_in_context>=2])
    save('activity_status_counts',a.groupby(['drug','evidence_status']).size().rename('records').reset_index())
    # Target overlap is descriptive annotation overlap, including inactive records.
    overlap=[]
    pairs=[('diazepam','fluvoxamine'),('lorazepam','fluvoxamine'),('diazepam','lorazepam')]
    for scope,frame in [('all_records',a),('quantitative_eligible',eligible)]:
        for left,right in pairs:
            x=set(frame.loc[frame.drug.eq(left),'target_chembl_id']); y=set(frame.loc[frame.drug.eq(right),'target_chembl_id'])
            overlap.append(dict(scope=scope,drug_a=left,drug_b=right,targets_a=len(x),targets_b=len(y),
                                shared_targets=len(x&y) if x and y else np.nan,jaccard=len(x&y)/len(x|y) if x and y else np.nan,
                                shared_target_ids=';'.join(sorted(x&y)),interpretation='coverage overlap, not synergy or toxicity'))
    save('target_overlap',overlap)
    sensitivity=[]
    for left,right in pairs:
        part=a[a.drug.isin([left,right])]
        def shared(frame):
            x=set(frame.loc[frame.drug.eq(left),'target_chembl_id']); y=set(frame.loc[frame.drug.eq(right),'target_chembl_id'])
            return len(x&y) if x and y else np.nan
        baseline=shared(part)
        for source in sorted(part.study_key.unique()):
            reduced=part[~part.study_key.eq(source)]
            sensitivity.append(dict(drug_a=left,drug_b=right,excluded_source_group=source,baseline_shared_targets=baseline,
                                    remaining_shared_targets=shared(reduced),remaining_records=len(reduced),
                                    scope='all_screened_targets_including_inactive',
                                    interpretation='screening coverage dependence; no biological null interpretation'))
    save('leave_one_source_group_out',sensitivity)
    salt=[]
    for source_id,parent_id in [('CHEMBL12','CHEMBL12'),('CHEMBL580','CHEMBL580'),('CHEMBL814','CHEMBL814'),('CHEMBL1409','CHEMBL814')]:
        salt.append(dict(source_molecule=source_id,parent_molecule=parent_id,
                         activity_records=int(activities.molecule_chembl_id.eq(source_id).sum()),
                         mechanism_records=int(mechanisms.molecule_chembl_id.eq(source_id).sum()),
                         mapping='explicit ChEMBL hierarchy; source form retained'))
    save('source_form_coverage',salt)
    # Chemical -> target complex remains separate from complex -> components.
    crows=[]
    for row in mechanisms.itertuples():
        crows.append(dict(source=NAMES.get(row.parent_chembl_id,row.parent_chembl_id),target=row.target_chembl_id,
                          relation=row.action_type,evidence_type='curated_drug_mechanism',source_id='ChEMBL:mec:'+str(row.mec_id),
                          source_form=row.molecule_chembl_id,source_request=row.source_request))
    save('drug_target_mechanisms',crows)
    mapped_components=components.rename(columns={'gene_symbol':'source_component_gene_symbol'}).merge(
        proteins[['accession','gene_symbol','gene_ids','ensembl_gene_ids']],on='accession',how='left')
    save('target_gene_map',mapped_components.fillna(''))
    m=curated.merge(proteins[['gene_symbol','accession','gene_ids','ensembl_gene_ids']],left_on='gene',right_on='gene_symbol',how='left',validate='many_to_one')
    save('metabolic_gene_edges',m.fillna(''))
    pathways=read('public_reactome.csv')
    pathlinks=m.merge(pathways[['accession','pathway_id','pathway_name']],on='accession',how='left')
    save('chemical_gene_pathway_links',pathlinks.fillna(''))
    ot=read('public_ot_evidence.csv')
    # Aggregate source families; clinical precedent and text-mining remain separate
    # from genetic evidence. A score cannot be interpreted as individual risk.
    disease_counts=ot.groupby(['gene_symbol','datasource_id','datatype_id']).size().rename('records').reset_index()
    disease_counts['interpretation']='direct disease term annotation; evidence class retained; not drug-induced OCD'
    save('psychiatric_evidence_sources',disease_counts)
    associations=read('public_ot_associations.csv')
    ledger=[json.loads(line) for line in (DATA/'provenance/public_requests.jsonl').read_text(encoding='utf-8').splitlines()]
    retrieval=json.loads((DATA/'provenance/public_retrieval_summary.json').read_text(encoding='utf-8'))
    query=retrieval['open_targets_associations']
    request=next(row for row in ledger if row['request_id']==query['source_request'] and row['outcome']=='json')
    queried_ids=set(request['body']['variables']['genes'])
    identifier_links=save('protein_disease_identifier_links',
                          protein_disease_identifier_links(proteins, associations, queried_ids, query))
    matched_links=identifier_links[identifier_links.link_status.eq('matched_stable_id')]
    missing_links=identifier_links[identifier_links.link_status.eq('no_returned_association')]
    score_rows=[]
    for row in associations.itertuples():
        for score in jlist(row.datasource_scores):
            score_rows.append(dict(gene=row.gene_symbol,disease_id=row.disease_id,source=score['id'],score=score['score'],
                                   meaning='Open Targets source-specific association score; not causal probability'))
    save('psychiatric_association_scores',score_rows)
    save('pgx_evidence_map',pgx)
    study_counts=clinical.groupby('independence_group',sort=True).agg(records=('evidence_id','size'),
        evidence_ids=('evidence_id',lambda x:';'.join(x)),evidence_types=('evidence_type',lambda x:';'.join(sorted(set(x))))).reset_index()
    save('clinical_source_independence',study_counts)
    claim_sensitivity=[]
    for scenario,removed in [('all_included_sources',set()),
                              ('exclude_PMID_7955810_and_label_retelling',{'E01','E02'}),
                              ('exclude_DailyMed_label',set(clinical.loc[clinical.source_url.str.contains('dailymed'), 'evidence_id']))]:
        for claim,required in [('K01_primary_PK_estimate',{'E01','E02'}),('K02_comparator_description',{'E03'}),
                               ('alprazolam_patient_PGx_extension',{'E16'}),('alprazolam_healthy_PK_PD',{'E17'})]:
            remaining=required-removed
            claim_sensitivity.append(dict(scenario=scenario,claim=claim,remaining_evidence_ids=';'.join(sorted(remaining)),
                 status='source_support_retained' if remaining else 'not_supported_by_remaining_sources',
                 interpretation='Source support availability; no new effect estimate or imputation'))
    claim_sensitivity.append(dict(scenario='exact_pair_human_observations_only',claim='both_core_fluvoxamine_pairs_genotype_clinical_outcomes',
          remaining_evidence_ids='',status='not_established',interpretation='E04/E05/E06 are separate drug/partner studies or synthesis; alprazolam extension cannot fill this exact-pair gap'))
    save('clinical_claim_sensitivity',claim_sensitivity)
    # Keep absence of exact-pair genotype outcomes explicit; never code as zero risk.
    alprazolam = alprazolam_endpoint_ownership(clinical.to_dict('records'))
    matrix=[dict(drug='diazepam',direct_pair_PK='observed_change',direct_pair_cognition='not_established',
                 drug_specific_PGx='available',exact_pair_genotype_outcome='not_established',evidence_ids='E01;E05'),
            dict(drug='lorazepam',direct_pair_PK='no_significant_change_reported',direct_pair_cognition='no_larger_mean_decrement_described',
                 drug_specific_PGx='available',exact_pair_genotype_outcome='not_established',evidence_ids='E03;E04'),
            dict(drug='fluvoxamine',direct_pair_PK='depends_on_partner',direct_pair_cognition='depends_on_study',
                 drug_specific_PGx='available',exact_pair_genotype_outcome='not_established',evidence_ids='E01;E03;E06'),
            alprazolam_matrix_row(alprazolam)]
    save('clinical_evidence_matrix',matrix)
    measurements=read('clinical_measurements.csv',True)
    measurements['ratio_of_reported_means']=measurements.coadministration/measurements.baseline
    measurements['is_individual_patient_data']=False
    save('clinical_measurement_ratios',measurements)
    identity=read('selected_compounds.csv').merge(read('public_pubchem.csv')[['cid','inchikey','cas_synonyms','source_request','raw_path']],on='cid',how='left')
    lookup_dates={r['request_id']:r.get('started_at_utc','') for r in ledger}
    identity['lookup_date_utc']=identity.source_request.map(lookup_dates)
    identity['source_key_matches_live']=identity.apply(lambda r: 'not_applicable_external_partner' if r.entity_key=='fluvoxamine' else
        'yes' if r.source_inchikey==r.inchikey else 'no',axis=1)
    identity['cas_in_live_synonyms']=identity.apply(lambda r: 'not_applicable' if not r.source_cas else
        'yes' if r.source_cas in jlist(r.cas_synonyms) else 'not_found_not_identity_disproof',axis=1)
    save('identity_audit',identity)
    sources=[]
    for name,table,role in [('PubChem','public_pubchem.csv','chemical identity'),('ChEMBL','public_activities.csv','human-target assays'),
                            ('UniProt','public_uniprot.csv','reviewed human identifiers'),('Reactome','public_reactome.csv','pathway membership'),
                            ('Open Targets','public_ot_evidence.csv','OCD evidence classes'),('ClinPGx','clinpgx_annotations.csv','drug-gene PK annotations'),
                            ('CPIC','cpic_pairs.csv','tracked pair / guideline context'),('PubMed','literature_metadata.csv','selected publication metadata, including guidelines')]:
        sources.append(dict(source=name,table='data/processed/'+table,records=len(read(table)),role=role,
                            count_unit='source records; counts across sources are not comparable'))
    sources.append(dict(source='DailyMed',table='data/curated/clinical_evidence.csv',records=int(clinical.source_url.eq('https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae').sum()),role='regulatory label evidence',count_unit='curated evidence records from one label; not unique sections or independent studies'))
    save('source_coverage',sources)
    summary={'status':'analysis_complete','verification_file':'experiment/results/verification.json','primary_case':'diazepam + fluvoxamine',
             'comparator':'lorazepam + fluvoxamine (different study; not a head-to-head trial)',
             'sources_used':[r['source'] for r in sources],
             'counts':{'incb_rows':len(read('incb_records.csv')),'candidate_directions':len(read('candidate_screen.csv',True)),
                       'human_target_BF_activities':len(a),'quantitative_eligible_records':len(eligible),
                       'matched_multi_drug_assay_contexts':int(matched[groupcols].drop_duplicates().shape[0]),
                       'clinical_evidence_rows':len(clinical),'pgx_annotations':len(pgx),'ocd_evidence_rows':len(ot),
                       'ocd_identifier_audit_rows':len(identifier_links),
                       'ocd_queried_ensembl_ids':len(queried_ids),
                       'ocd_matched_ensembl_ids':int(matched_links.ensembl_gene_id_stable.nunique()),
                       'ocd_ensembl_ids_without_returned_association':int(missing_links.ensembl_gene_id_stable.nunique()),
                       'ocd_matched_uniprot_accessions':int(matched_links.uniprot_accession.nunique())},
             'strict_activity_filter':STRICT_ACTIVITY_FILTER,
             'alprazolam_endpoint_ownership':alprazolam,
             'claims':[
                 {'id':'K01','claim':'Diazepam clearance decreased in a small within-subject fluvoxamine interaction study.','evidence_ids':['E01'],'boundary':'This PK estimate does not establish clinical harm incidence or synergy.'},
                 {'id':'K02','claim':'Section 7.2 of the fluvoxamine product label reports no significant PK interaction and descriptively no larger average cognitive decrement in a separate small lorazepam study.','evidence_ids':['E03'],'boundary':'Cognitive comparison is descriptive; not equivalence, universal safety or direct comparative efficacy.'},
                 {'id':'K03','claim':'Drug-specific pharmacogenetic evidence exists for the selected drugs.','evidence_ids':['E04','E05','E06'],'boundary':'Exact-pair genotype-stratified clinical adverse effects remain unestablished.'},
                 {'id':'K04','claim':'Mechanism and measured assay coverage differ across source forms and endpoint/quality filters.','tables':['source_form_coverage','activity_filter_audit','quantitative_filter_sensitivity','sensitivity_matched_contexts'],'boundary':'Strict-filter zero matches does not mean no comparable record under another scope or no biological effect.'},
                 {'id':'K05','claim':'A separate alprazolam-fluvoxamine study measured CYP2C19 alleles and PK changes in 23 psychiatric outpatients.','evidence_ids':['E16'],'boundary':'Genotype-group variability finding; not a quantified mean interaction coefficient or genotype-stratified clinical harm.'}],
             'limitations':['Candidate-focused, non-systematic evidence search; not an exhaustive literature review.',
                            'Healthy-volunteer and separate-study evidence limits psychiatric-patient extrapolation.',
                            'No dose optimization, clinical risk prediction or proof of synergistic toxicity.',
                            'Alprazolam is a bounded literature PGx extension; its full assay dataset was not collected.',
                            'Human target does not imply human participants or human assay host.',
                            'Open Targets evidence classes include clinical precedent, text mining and nonhuman evidence; separate them.',
                            'PGx summaries overlap source studies; database counts are not independent replications.',
                            'Full original papers are not all reviewed; review_scope is retained per evidence row.']}
    (out/'analysis_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary,tables


def figures(out,tables):
    figdir=ROOT/'experiment/figures'; figdir.mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.titleweight':'bold','figure.facecolor':'white','savefig.facecolor':'white'})
    manifest=[]
    def done(fig,name,title,table,limitation):
        fig.savefig(figdir/f'{name}.png',dpi=180,bbox_inches='tight')
        fig.savefig(figdir/f'{name}.pdf',bbox_inches='tight',metadata={'CreationDate':None,'ModDate':None})
        plt.close(fig)
        manifest.append(dict(path=f'experiment/figures/{name}.png',title=title,
                             source_table=f'experiment/results/tables/{table}.csv',limitations=limitation))
    cov=pd.read_csv(tables/'activity_filter_audit.csv')
    fig,ax=plt.subplots(figsize=(8,4.5))
    ax.barh(cov.drug,cov.quantitative_eligible,color='#31688e',label='Eligible for contextual numeric comparison')
    ax.barh(cov.drug,cov.other_or_flagged_records,left=cov.quantitative_eligible,color='#cdd8df',label='Other / flagged / nonexact records')
    for i,r in cov.iterrows(): ax.text(r.all_human_target_BF_records+3,i,str(r.all_human_target_BF_records),va='center')
    ax.set(xlabel='ChEMBL records (human target; B/F assays)',title='Coverage and measurement eligibility')
    ax.legend(loc='upper right',fontsize=8)
    fig.text(.02,.01,'Eligibility does not imply activity or toxicity. Human target does not imply human participants.',fontsize=8)
    fig.tight_layout(rect=(0,.05,1,1))
    done(fig,'01_assay_coverage','Assay coverage and eligibility','activity_filter_audit','Record counts measure coverage, not toxicity; eligibility requires context checks.')
    ratios=pd.read_csv(tables/'clinical_measurement_ratios.csv')
    fig,axes=plt.subplots(1,2,figsize=(10,4),gridspec_kw={'width_ratios':[1.1,1]})
    for i,r in ratios.iterrows():
        axes[0].plot([1,r.ratio_of_reported_means],[i,i],color='#31688e',lw=3)
        axes[0].scatter([1,r.ratio_of_reported_means],[i,i],color=['#a5b4bd','#31688e'],s=70,zorder=3)
        axes[0].annotate(f'{r.ratio_of_reported_means:.2f}',(r.ratio_of_reported_means,i),xytext=(4,8),textcoords='offset points')
    axes[0].axvline(1,color='#999',ls='--');axes[0].set_yticks(range(len(ratios)),['Oral clearance','Half-life'])
    axes[0].set(xlabel='Ratio of reported means: coadministration / control',title='Diazepam + fluvoxamine | n = 8',xlim=(0,2.8),ylim=(-.6,1.6))
    axes[1].axis('off');axes[1].text(0,.95,'Lorazepam comparator | n = 12',weight='bold',va='top')
    axes[1].text(0,.80,'No significant PK interaction reported.\nNo larger average cognitive decrement\nthan lorazepam alone.\n\nNumeric effect estimate unavailable here.\nNull result is not equivalence.\n\nDifferent study and protocol;\nno head-to-head comparison.',va='top',linespacing=1.6)
    fig.text(.02,.01,'Sources: PMID 7955810 abstract (left) and DailyMed section 7.2 (right).\nThe abstract does not report confidence intervals or standard deviations.',fontsize=8)
    fig.tight_layout(rect=(0,.06,1,1))
    done(fig,'02_clinical_context','Observed PK and comparator limitations','clinical_measurement_ratios',
         'The left panel shows two ratios calculated from E01 reported means. The E01 abstract does not report '
         'confidence intervals or standard deviations. The right panel summarizes the separate qualitative E03 comparison.')
    edges=pd.read_csv(tables/'metabolic_gene_edges.csv')
    fig,ax=plt.subplots(figsize=(10,5))
    pos={'diazepam':(0,2.5),'lorazepam':(0,.4),'fluvoxamine':(4,1.5),
         'CYP2C19':(2,3),'CYP3A4':(2,2),'UGT2B15':(2,0),'CYP2D6':(2,1)}
    for r in edges.itertuples():
        start,end=pos[r.chemical],pos[r.gene]
        inferred=r.evidence_type in ['regulatory_label','guideline_synthesis']
        ax.add_patch(FancyArrowPatch(start,end,arrowstyle='->',mutation_scale=12,color=COLORS[r.chemical],
                    lw=1.7,linestyle='--' if inferred else '-',shrinkA=32,shrinkB=30,
                    connectionstyle='arc3,rad=0.08'))
        label='metabolism' if r.relation=='metabolized_by' else 'inhibition' if 'inhibit' in r.relation else 'PGx association'
        lx=(start[0]+end[0])/2;ly=(start[1]+end[1])/2+.09
        ax.text(lx,ly,label,fontsize=8,ha='center',va='center',color=COLORS[r.chemical],
                bbox={'facecolor':'white','edgecolor':'none','pad':1.2})
    for name,(x,y) in pos.items():
        ax.text(x,y,name,ha='center',va='center',bbox={'boxstyle':'round,pad=.45','fc':COLORS.get(name,'#e6ecef'),
                'ec':'none'},color='white' if name in COLORS else '#172b3a',weight='bold')
    ax.set(xlim=(-.7,4.7),ylim=(-.6,3.7),title='Metabolic evidence connects the same partner to different routes');ax.axis('off')
    fig.text(.04,.02,'Edges are typed in the source table: metabolism, inhibition or genotype association. Dashed = label/guideline synthesis.\nThese relationships are not equivalent effect sizes; no clinical causal path is asserted by the layout.',fontsize=9)
    done(fig,'03_metabolic_connections','Typed metabolic evidence map','metabolic_gene_edges','Edge roles and study scope differ; exact pair genotype effects are not established.')
    scores=pd.read_csv(tables/'psychiatric_association_scores.csv')
    pivot=scores.pivot(index='gene',columns='source',values='score')
    fig,ax=plt.subplots(figsize=(max(8,len(pivot.columns)*1.1),5.8))
    cmap=plt.get_cmap('Blues').copy();cmap.set_bad('#e2e2e2')
    im=ax.imshow(np.ma.masked_invalid(pivot.values),aspect='auto',vmin=0,vmax=1,cmap=cmap)
    ax.set_xticks(range(len(pivot.columns)),[x.replace('_','\n') for x in pivot.columns],fontsize=8)
    ax.set_yticks(range(len(pivot.index)),pivot.index)
    ax.set_title('OCD associations separated by source of evidence')
    for i in range(len(pivot.index)):
        for j in range(len(pivot.columns)):
            val=pivot.iloc[i,j]
            ax.text(j,i,'—' if pd.isna(val) else f'{val:.2f}',ha='center',va='center',fontsize=8,color='white' if not pd.isna(val) and val>.6 else '#203440')
    fig.colorbar(im,ax=ax,shrink=.6,label='Open Targets source score')
    fig.text(.01,.01,'Gray / — = no source score returned, not evidence of no association. Scores are not causal probabilities or adverse-event risks.\nClinical precedent, text mining, human genetics and model-organism evidence must not be combined as equivalent support.',fontsize=8)
    fig.tight_layout(rect=(0,.08,1,1))
    done(fig,'04_psychiatric_evidence','OCD evidence classes','psychiatric_association_scores','Gray masked cells denote absent returned scores, distinct from numerical zero; associations do not establish drug-induced disease.')
    loo=pd.read_csv(tables/'leave_one_source_group_out.csv')
    fig,ax=plt.subplots(figsize=(8.5,4.5))
    for i,(left,right) in enumerate([('diazepam','fluvoxamine'),('lorazepam','fluvoxamine'),('diazepam','lorazepam')]):
        part=loo[(loo.drug_a==left)&(loo.drug_b==right)]
        vals=part.remaining_shared_targets.dropna()
        if len(vals):
            ax.plot([vals.min(),vals.max()],[i,i],lw=6,color='#a8c7d7',solid_capstyle='round')
            ax.scatter([part.baseline_shared_targets.iloc[0]],[i],color='#233c50',s=55,zorder=3)
            ax.annotate(f'{len(part)} exclusions',(vals.max(),i),xytext=(8,9),textcoords='offset points',fontsize=8)
    ax.set_yticks(range(3),['Diazepam / fluvoxamine','Lorazepam / fluvoxamine','Diazepam / lorazepam'])
    ax.set(xlabel='Shared screened target IDs after excluding one source group',title='Source dependence of screening coverage')
    ax.margins(x=.25)
    fig.text(.02,.01,'Dark dot: baseline. Line: source-group exclusion range (papers or datasets). Includes inactive screens; coverage is not active-target overlap.',fontsize=8)
    fig.tight_layout(rect=(0,.05,1,1))
    done(fig,'05_source_sensitivity','Leave-one-source-group-out coverage sensitivity','leave_one_source_group_out','Groups include original papers and aggregate datasets. Stable coverage does not prove causal or toxicity effects.')
    matrix=pd.read_csv(tables/'clinical_evidence_matrix.csv',keep_default_na=False)
    fig,ax=plt.subplots(figsize=(11,4.6));ax.axis('off')
    display=matrix[['drug','direct_pair_PK','direct_pair_cognition','drug_specific_PGx','exact_pair_genotype_outcome']].copy()
    for col in display.columns[1:]:display[col]=display[col].map(lambda s:'\n'.join(textwrap.wrap(s.replace('_',' '),22)))
    tab=ax.table(cellText=display.values,colLabels=['Drug','Pair PK','Pair cognition','Drug-specific PGx','Pair × genotype outcome'],
                 cellLoc='left',loc='center',colWidths=[.13,.22,.24,.17,.24]);tab.auto_set_font_size(False);tab.set_fontsize(9);tab.scale(1,3.0)
    for (r,c),cell in tab.get_celld().items():
        cell.set_edgecolor('white');cell.set_facecolor('#24465b' if r==0 else ('#e7eef2' if r%2 else '#f6f8fa'))
        if r==0:cell.get_text().set_color('white')
    ax.set_title('Individual-difference evidence: what is actually established',pad=18)
    fig.text(.02,.015,'E17 reports alprazolam PK and psychomotor outcomes in one study. E16 reports PK and genotype-group variability in a separate sample.\n'
             'Core-pair PGx comes from other settings. The E16 abstract does not report genotype-stratified clinical harm.',fontsize=8)
    done(fig,'06_pgx_gap','Pharmacogenetic evidence and exact-pair gap','clinical_evidence_matrix',
         'E17 reports alprazolam PK and psychomotor outcomes in one sample. E16 reports PK and genotype-group variability in a different sample. '
         'Core-pair PGx evidence comes from separate settings. The E16 abstract does not report genotype-stratified clinical harm.')
    (out/'figure_manifest.json').write_text(json.dumps({'figures':manifest},indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline',action='store_true',help='Compatibility flag: analysis is always offline')
    parser.add_argument('--output-dir',type=Path,default=ROOT/'experiment/results')
    parser.add_argument('--skip-figures',action='store_true')
    args=parser.parse_args()
    summary,tables=integrate(args.output_dir)
    if not args.skip_figures:figures(args.output_dir,tables)
    print(json.dumps(summary['counts']))


if __name__=='__main__':main()
