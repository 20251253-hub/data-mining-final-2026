"""Validate scientific data contracts and an isolated, network-disabled replay."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_identifier_links(csv, check, manifest, by_request):
    """Compare the compact audit with the independently saved query and source rows."""
    disease_id = 'MONDO_0008114'
    query = manifest['open_targets_associations']
    request_id = query['source_request']
    request = by_request[request_id]
    query_path = request['raw_path']
    variables = request['body']['variables']
    queried = set(variables['genes'])
    raw_ot = json.loads((ROOT/query_path).read_bytes())['data']['disease']
    returned = raw_ot['associatedTargets']
    raw_rows = returned['rows']
    raw_ids = {row['target']['id'] for row in raw_rows}
    missing_ids = queried - raw_ids
    check('identifier_link_query_scope',
          raw_ot['id'] == variables['id'] == disease_id and query_path == query['raw_path']
          and request['source'] == 'opentargets' and request['label'] == 'direct-associations'
          and bool(re.search(r'associatedTargets\s*\([^)]*\benableIndirect\s*:\s*false\b', request['body']['query']))
          and bool(re.search(r'associatedTargets\s*\([^)]*\bBs\s*:\s*\$genes\b', request['body']['query']))
          and set(manifest['open_targets_candidate_gene_links']) == queried
          and len(variables['genes']) == len(queried) and raw_ids <= queried
          and len(raw_rows) == len(raw_ids) == returned['count']
          and missing_ids == set(query['candidate_ids_without_returned_association']))

    proteins = csv('data/processed/public_uniprot.csv').to_dict('records')
    associations = csv('data/processed/public_ot_associations.csv').to_dict('records')
    links = csv('experiment/results/tables/protein_disease_identifier_links.csv').to_dict('records')
    raw_paths = {p['raw_path'] for p in proteins} | {query_path}
    uniprot_raw = {
        path: {row['primaryAccession']: row for row in json.loads((ROOT/path).read_bytes())['results']}
        for path in sorted(raw_paths - {query_path})
    }
    expected_xrefs = []
    protein_sources_ok = True
    for csv_row, protein in enumerate(proteins, start=2):
        raw_protein = uniprot_raw[protein['raw_path']][protein['accession']]
        protein_request = by_request[protein['source_request']]
        ids = json.loads(protein['ensembl_gene_ids'])
        raw_ids_for_protein = {
            prop['value'] for xref in raw_protein.get('uniProtKBCrossReferences', [])
            if xref['database'] == 'Ensembl' for prop in xref['properties'] if prop['key'] == 'GeneId'
        }
        protein_sources_ok &= (
            set(ids) == raw_ids_for_protein and len(ids) == len(raw_ids_for_protein)
            and any(gene.get('geneName', {}).get('value') == protein['gene_symbol'] for gene in raw_protein['genes'])
            and protein_request['raw_path'] == protein['raw_path'] and protein_request['source'] == 'uniprot'
        )
        # Independently compare the full, unmodified reference to the query's stable keys.
        for raw_id in ids or ['']:
            stable_id = raw_id.partition('.')[0]
            expected_xrefs.append((csv_row, protein, raw_id, stable_id))
    check('identifier_link_uniprot_cross_references', protein_sources_ok)
    check('identifier_link_normalized_association_sources',
          len(associations) == len(raw_rows) and all(
              (row['disease_id'], row['association_scope'], row['ensembl_gene_id'], row['gene_symbol'],
               row['source_request'], row['raw_path'], json.loads(row['datasource_scores']))
              == (disease_id, 'direct_only', raw['target']['id'], raw['target']['approvedSymbol'],
                  request_id, query_path, raw['datasourceScores'])
              for row, raw in zip(associations, raw_rows)))

    by_stable_id = {row['target']['id']: (csv_row, row) for csv_row, row in enumerate(raw_rows, start=2)}
    traceability_ok = len(links) == len(expected_xrefs)
    statuses_ok = traceability_ok
    for link, (csv_row, protein, raw_id, stable_id) in zip(links, expected_xrefs):
        expected = by_stable_id.get(stable_id)
        suffix_ok = raw_id == stable_id or re.fullmatch(r'\.[0-9]+', raw_id[len(stable_id):])
        ids = json.loads(protein['ensembl_gene_ids'])
        traceability_ok &= bool(
            suffix_ok and re.fullmatch(r'ENSG[0-9]{11}', stable_id)
            and manifest['open_targets_candidate_gene_links'].get(stable_id) == protein['gene_symbol']
            and (link['uniprot_csv_row'], link['gene_symbol'], link['uniprot_accession'],
                 link['uniprot_raw_path'], link['uniprot_source_request'], link['uniprot_ensembl_gene_id_raw'],
                 link['ensembl_gene_id_stable'], link['uniprot_accession_stable_id_count'])
            == (csv_row, protein['gene_symbol'], protein['accession'], protein['raw_path'], protein['source_request'],
                raw_id, stable_id, len({item.partition('.')[0] for item in ids}))
            and (link['disease_id'], link['association_scope'], link['ot_query_request'], link['ot_query_raw_path'])
            == (disease_id, 'direct_only', request_id, query_path))
        if expected:
            association_csv_row, raw = expected
            channel_count = link['association_channel_count']
            statuses_ok &= (
                link['link_status'] == 'matched_stable_id'
                and json.loads(link['ot_association_csv_rows']) == [association_csv_row]
                and link['ot_association_row_count'] == 1
                and link['ot_ensembl_gene_id_raw'] == raw['target']['id']
                and link['ot_gene_symbol'] == raw['target']['approvedSymbol'] == protein['gene_symbol']
                and channel_count != '' and int(channel_count) == len({s['id'] for s in raw['datasourceScores']}))
        else:
            statuses_ok &= (
                stable_id in missing_ids and link['link_status'] == 'no_returned_association'
                and json.loads(link['ot_association_csv_rows']) == [] and link['ot_association_row_count'] == 0
                and link['ot_gene_symbol'] == link['ot_ensembl_gene_id_raw'] == link['association_channel_count'] == '')
    check('identifier_link_exact_source_rows', traceability_ok)
    check('identifier_link_statuses_and_channels', statuses_ok)
    matched = [row for row in links if row['link_status'] == 'matched_stable_id']
    check('identifier_link_complete_id_coverage',
          {row['ensembl_gene_id_stable'] for row in matched} == raw_ids and
          {row['ensembl_gene_id_stable'] for row in links if row['link_status'] == 'no_returned_association'} == missing_ids)
    counts = json.loads((ROOT/'experiment/results/analysis_summary.json').read_bytes())['counts']
    expected_counts = {
        'ocd_identifier_audit_rows': len(expected_xrefs),
        'ocd_queried_ensembl_ids': len(queried),
        'ocd_matched_ensembl_ids': len(raw_ids),
        'ocd_ensembl_ids_without_returned_association': len(missing_ids),
        'ocd_matched_uniprot_accessions': len({row['uniprot_accession'] for row in matched}),
    }
    check('identifier_link_summary_counts', all(counts.get(key) == val for key, val in expected_counts.items()))
    return raw_paths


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
    identifier_source_paths=verify_identifier_links(csv, check, manifest, by_request)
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
    artifacts.extend(ROOT/path for path in identifier_source_paths | {
        'data/provenance/public_retrieval_summary.json', 'data/provenance/public_requests.jsonl',
    })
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
