"""Validate scientific data contracts and an isolated, network-disabled replay."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay',action='store_true')
    args=parser.parse_args()
    checks=[]
    def check(name,passed,detail=''):
        checks.append({'name':name,'pass':bool(passed),'detail':str(detail)})
    def csv(name):return pd.read_csv(ROOT/name,keep_default_na=False)
    manifest=json.loads((ROOT/'data/provenance/public_retrieval_summary.json').read_text(encoding='utf-8'))
    for path,meta in manifest['tables'].items():
        frame=csv(path)
        check('source_table_schema:'+path,list(frame.columns)==meta['columns'])
        check('source_table_count:'+path,len(frame)==meta['rows'],len(frame))
    requests=[json.loads(s) for s in (ROOT/'data/provenance/public_requests.jsonl').read_text(encoding='utf-8').splitlines()]
    by_request={r['request_id']:r for r in requests if r.get('outcome')=='json'}
    for r in by_request.values():
        path=ROOT/r['raw_path'];check('raw_sha256:'+r['request_id'],path.exists() and digest(path)==r['sha256'])
    for path in manifest['tables']:
        frame=csv(path)
        check('row_provenance:'+path,all(str(x) in by_request for x in frame.source_request))
    check('public_retrieval_gaps',not manifest.get('gaps'),manifest.get('gaps'))
    records=csv('data/processed/incb_records.csv')
    check('INCB_Yellow_rows',sum(records.source_sheet.eq('Yellow List (마약)'))==197)
    check('INCB_Green_rows',sum(records.source_sheet.eq('Green List (향정신)'))==176)
    for ids in ['PM 017','PT 002']:
        row=records[records.incb_ids_code.eq(ids)]
        check('known_unresolved:'+ids,len(row)==1 and row.identity_status.eq('explicitly_unresolved').all())
    selected=csv('data/processed/selected_compounds.csv')
    check('INCB_main_anchors',set(['PD 006','PL 004'])<=set(selected.incb_ids_code))
    check('selected_identity_no_mismatch',not selected.identity_status.str.contains('mismatch').any())
    identity=csv('experiment/results/tables/identity_audit.csv')
    check('selected_source_live_keys',identity.loc[identity.entity_key!='fluvoxamine','source_key_matches_live'].eq('yes').all())
    check('identity_lookup_dates',identity.lookup_date_utc.str.len().gt(0).all())
    mol=csv('data/processed/public_molecules.csv')
    check('four_forms_exact_full_inchikey',len(mol)==4 and mol.identity_status.eq('exact_full_inchikey_match').all())
    salt=mol[mol.molecule_chembl_id.eq('CHEMBL1409')]
    check('salt_parent_preserved',len(salt)==1 and salt.parent_chembl_id.eq('CHEMBL814').all() and salt.pubchem_cid.iloc[0]!=5324346)
    a=csv('data/processed/public_activities.csv');assays=csv('data/processed/public_assays.csv')
    docs=csv('data/processed/public_documents.csv');targets=csv('data/processed/public_target_components.csv')
    check('activity_ids_unique',a.activity_id.is_unique)
    check('activity_target_species',a.target_organism.eq('Homo sapiens').all())
    check('activity_types',set(a.assay_type)<=set(['B','F']))
    check('assay_foreign_keys',set(a.assay_chembl_id)<=set(assays.assay_chembl_id))
    check('document_foreign_keys',set(a.document_chembl_id)<=set(docs.document_chembl_id))
    check('target_foreign_keys',set(a.target_chembl_id)<=set(targets.target_chembl_id))
    ot=csv('data/processed/public_ot_evidence.csv')
    check('OT_evidence_unique',ot.evidence_id.is_unique)
    check('OT_exact_disease',ot.source_disease_id.eq('MONDO_0008114').all())
    check('OT_direct_scope',ot.evidence_scope.eq('direct_only').all())
    pgx=csv('data/processed/clinpgx_annotations.csv')
    expected={('diazepam','CYP2C19'),('lorazepam','UGT2B15'),('fluvoxamine','CYP2D6')}
    check('PGx_drug_gene_filter',set(zip(pgx.drug,pgx.gene))==expected)
    check('PGx_not_exact_pair',pgx.exact_pair_genotype_outcome.eq('not_established').all())
    clinical=csv('data/curated/clinical_evidence.csv')
    check('clinical_evidence_unique',clinical.evidence_id.is_unique)
    check('clinical_sources',clinical.source_url.str.startswith('https://').all())
    check('clinical_scope_and_limitations',clinical.limitation.str.len().gt(0).all() and clinical.review_scope.str.len().gt(0).all())
    check('label_not_independent_replication',clinical.set_index('evidence_id').loc['E01','independence_group']==clinical.set_index('evidence_id').loc['E02','independence_group'])
    clinical_index=clinical.set_index('evidence_id')
    check('alprazolam_extension_separate_studies',str(clinical_index.loc['E16','pmid'])=='12698310' and str(clinical_index.loc['E17','pmid'])=='8005185' and clinical_index.loc['E16','independence_group']!=clinical_index.loc['E17','independence_group'])
    sensitivity=csv('experiment/results/tables/clinical_claim_sensitivity.csv')
    removed=sensitivity[sensitivity.scenario.eq('exclude_PMID_7955810_and_label_retelling') & sensitivity.claim.eq('K01_primary_PK_estimate')]
    check('clinical_primary_source_dependency',len(removed)==1 and removed.status.eq('not_supported_by_remaining_sources').all() and removed.remaining_evidence_ids.eq('').all())
    metadata=csv('data/processed/literature_metadata.csv')
    check('curated_PMIDs_present',set(str(x) for x in clinical.pmid if str(x))<=set(metadata.pmid.astype(str)))
    edges=csv('data/curated/mechanistic_edges.csv')
    check('edge_evidence_fk',set(edges.source_evidence_id)<=set(clinical.evidence_id))
    ratios=csv('experiment/results/tables/clinical_measurement_ratios.csv')
    check('reported_clearance_ratio',abs(float(ratios.set_index('measure_id').loc['M01','ratio_of_reported_means'])-.14/.40)<1e-9)
    check('reported_half_life_ratio',abs(float(ratios.set_index('measure_id').loc['M02','ratio_of_reported_means'])-118/51)<1e-8)
    check('no_invented_patient_data',ratios.is_individual_patient_data.astype(str).str.lower().eq('false').all())
    overlap=csv('experiment/results/tables/target_overlap.csv')
    missing=overlap[(overlap.targets_a==0)|(overlap.targets_b==0)]
    check('missing_coverage_is_not_zero',missing.shared_targets.eq('').all() and missing.jaccard.eq('').all())
    matched=csv('experiment/results/tables/matched_assay_contexts.csv')
    check('matched_context_min_drugs',matched.empty or (matched.drugs_in_context>=2).all())
    figs=json.loads((ROOT/'experiment/results/figure_manifest.json').read_text(encoding='utf-8'))['figures']
    for fig in figs:
        p=ROOT/fig['path'];check('figure:'+p.name,p.exists() and p.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
        check('figure_source:'+p.name,(ROOT/fig['source_table']).exists() and bool(fig['limitations']))
    replay={'performed':False}
    if args.replay:
        temp_root=ROOT/'.omx/tmp';temp_root.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='offline-replay-',dir=temp_root) as directory:
            temp=Path(directory)
            for part in ['data/processed','data/curated','data/provenance','data/raw/public']:
                shutil.copytree(ROOT/part,temp/part)
            (temp/'experiment').mkdir(parents=True)
            shutil.copyfile(ROOT/'experiment/analyze.py',temp/'experiment/analyze.py')
            code="import sys,runpy; from unittest.mock import patch; sys.argv=['analyze.py','--offline','--skip-figures'];\nwith patch('socket.socket.connect',side_effect=RuntimeError('network disabled')):\n runpy.run_path('experiment/analyze.py',run_name='__main__')"
            env=dict(os.environ,PYTHONIOENCODING='utf-8')
            result=subprocess.run([sys.executable,'-c',code],cwd=temp,env=env,capture_output=True,text=True,encoding='utf-8',timeout=120)
            check('isolated_offline_process',result.returncode==0,result.stderr[-1000:])
            compared=[]
            for p in sorted((ROOT/'experiment/results/tables').glob('*.csv'))+[ROOT/'experiment/results/analysis_summary.json']:
                rel=p.relative_to(ROOT);other=temp/rel
                equal=other.exists() and digest(p)==digest(other)
                check('offline_replay:'+p.name,equal)
                compared.append({'path':rel.as_posix(),'sha256':digest(p),'equal':equal})
            replay={'performed':True,'network_disabled':True,'original_workbook_available':False,
                    'local_abstract_cache_available':False,'files':compared,'returncode':result.returncode}
    # Bind the report gate to the exact evidence and code that were checked.
    # Exclude verification.json itself to avoid a circular hash dependency.
    artifacts=[]
    for directory,pattern in [('data/processed','*.csv'),('data/curated','*.csv'),
                              ('experiment/results/tables','*.csv'),('experiment/figures','*.png'),
                              ('experiment','*.py')]:
        artifacts.extend((ROOT/directory).glob(pattern))
    artifacts.extend([ROOT/'experiment/results/analysis_summary.json',ROOT/'experiment/results/figure_manifest.json'])
    verified_artifacts={p.relative_to(ROOT).as_posix():digest(p) for p in sorted(artifacts)}
    payload={'pass':all(c['pass'] for c in checks),'checks':checks,'offline_replay':replay,
             'verified_artifacts':verified_artifacts,
             'limits':['Checks validate data contracts and replay, not biological truth or clinical utility.',
                       'Original source identity and evidence interpretation still require expert scientific review.',
                       'This analysis verifier does not test Solar Pro4 authorship or report page count; use experiment/verify_report.py for document checks.']}
    out=ROOT/'experiment/results/verification.json'
    out.write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({'pass':payload['pass'],'checks':len(checks),'failed':[c for c in checks if not c['pass']],'offline_replay':replay['performed']},ensure_ascii=False))
    sys.exit(0 if payload['pass'] else 1)


if __name__=='__main__':main()
