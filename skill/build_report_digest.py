"""Select concise, unchanged evidence rows and a fixed citation registry for Solar."""
import csv
import hashlib
import json
from pathlib import Path
from run_solar_report import REPORT_FIGURES

ROOT=Path(__file__).resolve().parents[1]


def main():
    verification=json.loads((ROOT/'experiment/results/verification.json').read_text(encoding='utf-8'))
    if verification.get('pass') is not True:
        raise ValueError('Run the analysis verification first.')
    used={}
    def bind_verified_source(rel):
        path=ROOT/rel
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if verification['verified_artifacts'].get(rel)!=digest:
            raise ValueError('Source differs from verification: '+rel)
        used[rel]=digest
        return path
    def rows(rel,fields=None):
        path=bind_verified_source(rel)
        with path.open(encoding='utf-8-sig',newline='') as f:
            content=list(csv.DictReader(f))
        return [{k:row[k] for k in fields} for row in content] if fields else content
    literature=rows('data/processed/literature_metadata.csv',['pmid','title','publication_date','journal','doi','source_url'])
    registry=[]
    for n,paper in enumerate(literature,1):
        registry.append({'id':str(n),'pmid':paper['pmid'],
                         'text':f"{paper['title']} {paper['journal']}. {paper['publication_date']}. PMID {paper['pmid']}."+(f" DOI: {paper['doi']}." if paper['doi'] else ''),
                         'url':paper['source_url']})
    sources=[
        ('DailyMed: fluvoxamine maleate tablets, SPL set 35b377d9-5b7a-4d8e-b6c1-4291d02f5dae; sections 1.1, 5.8, 7.1, 7.2 and 14.1.','https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae'),
        ('NIH/NLM PubChem. PUG REST: selected compound identity records.','https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest'),
        ('EMBL-EBI ChEMBL. Data API; release 37, selected molecule, assay, target, activity and document records.','https://www.ebi.ac.uk/chembl/api/data/docs'),
        ('UniProt. API queries; selected reviewed human protein records.','https://www.uniprot.org/help/api_queries'),
        ('Reactome. Content Service; selected UniProt-to-pathway memberships.','https://reactome.org/ContentService/'),
        ('Open Targets Platform. GraphQL API; direct OCD evidence for MONDO_0008114.','https://platform-docs.opentargets.org/data-access/graphql-api'),
        ('ClinPGx. API: selected drug-gene summary annotations.','https://api.clinpgx.org/openapi.json'),
        ('CPIC. Data API documentation: pair records.','https://github.com/cpicpgx/cpic-data/wiki#pair'),
        ('INCB. Green List, 36th edition, 2025; supplied classroom INCB-PubChem crosswalk.','https://www.incb.org/incb/en/psychotropics/green-list.html'),
        ('INCB. Yellow List, 65th edition, July 2026; supplied classroom INCB-PubChem crosswalk.','https://www.incb.org/incb/en/narcotic-drugs/Yellowlist/yellow-list.html'),
        ('NCBI/NLM. Entrez Programming Utilities Help: EFetch retrieval of PubMed records by PMID in XML.','https://www.ncbi.nlm.nih.gov/sites/books/NBK25499/')]
    for title,url in sources:
        registry.append({'id':str(len(registry)+1),'text':title,'url':url})
    pmids={x['pmid']:x['id'] for x in registry if x.get('pmid')}
    clinical=rows('data/curated/clinical_evidence.csv')
    for item in clinical:
        item['citation_id']='15' if 'dailymed.nlm.nih.gov' in item['source_url'] else pmids.get(item['pmid'],'')
    tables={}
    selected=['candidate_screen','clinical_measurements','mechanistic_edges']
    for name in selected:
        tables[name]=rows('data/curated/'+name+'.csv')
    tables['identity']=rows('experiment/results/tables/identity_audit.csv',[
        'entity_key','incb_ids_code','incb_schedule','source_pdf_page','source_row','cid','inchikey',
        'identity_status','lookup_date_utc','source_key_matches_live'])
    for name in ['source_coverage','source_form_coverage','activity_filter_audit','activity_status_counts',
                 'quantitative_filter_sensitivity','clinical_claim_sensitivity','clinical_evidence_matrix',
                 'clinical_measurement_ratios','pgx_evidence_map','psychiatric_association_scores','psychiatric_evidence_sources']:
        tables[name]=rows('experiment/results/tables/'+name+'.csv')
    linkage=rows('experiment/results/tables/protein_disease_identifier_links.csv')
    tables['protein_disease_identifier_links']=linkage
    linkage_sources={
        'data/processed/public_uniprot.csv', 'data/processed/public_ot_associations.csv',
        'data/provenance/public_retrieval_summary.json', 'data/provenance/public_requests.jsonl',
    }
    linkage_sources.update(row[key] for row in linkage for key in ('uniprot_raw_path','ot_query_raw_path'))
    for rel in sorted(linkage_sources):
        bind_verified_source(rel)
    paths=rows('experiment/results/tables/chemical_gene_pathway_links.csv')
    tables['concrete_path_examples']=[r for r in paths if r['pathway_id']=='R-HSA-211981']
    loo=rows('experiment/results/tables/leave_one_source_group_out.csv')
    # Keep the minimum-coverage and baseline information for each screened pair.
    pairs=sorted({(r['drug_a'],r['drug_b']) for r in loo})
    tables['source_exclusion_examples']=[min([r for r in loo if (r['drug_a'],r['drug_b'])==pair],key=lambda r:int(r['remaining_shared_targets'])) for pair in pairs]
    tables['sensitivity_matched_contexts']=rows('experiment/results/tables/sensitivity_matched_contexts.csv')
    # Context counts belong to a filter PROFILE, not to each listed drug.
    # Project them into separate tables so a repeated profile count cannot be
    # mistaken for per-drug membership. Preserve the original source values.
    profiles=tables['quantitative_filter_sensitivity']
    counts={}
    for row in profiles:
        previous=counts.setdefault(row['profile'],row['multi_drug_contexts_in_profile'])
        if previous!=row['multi_drug_contexts_in_profile']:
            raise ValueError('Inconsistent profile-level context counts.')
    tables['profile_context_counts']=[{'profile':p,'matched_contexts':count} for p,count in counts.items()]
    tables['quantitative_filter_sensitivity']=[{k:v for k,v in r.items() if k!='multi_drug_contexts_in_profile'} for r in profiles]
    members={}
    for row in tables['sensitivity_matched_contexts']:
        key=tuple(row[k] for k in ['profile','assay_chembl_id','target_chembl_id','standard_type','standard_units','study_key'])
        members.setdefault(key,set()).add(row['drug'])
    tables['shared_context_members']=[dict(zip(['profile','assay_chembl_id','target_chembl_id','standard_type','standard_units','study_key'],key),
                                          member_drugs=sorted(drugs)) for key,drugs in members.items()]
    for profile,count in counts.items():
        if sum(key[0]==profile for key in members)!=int(count):
            raise ValueError('Shared context membership disagrees with the profile count.')
    tables['metabolic_gene_edges']=rows('experiment/results/tables/metabolic_gene_edges.csv')
    # Validate and retain the exact supplemental figure inputs/outputs. These
    # figures are built from already-verified tables, without new observations.
    extra_figures=[]
    figure_dir=ROOT/'experiment/visualization_v2/output'
    for manifest_name,image_name in [('lineage_manifest.json','08_evidence_lineage.png'),
                                     ('sensitivity_manifest.json','07_data_selection_sensitivity.png')]:
        manifest_path=figure_dir/manifest_name
        info=json.loads(manifest_path.read_text(encoding='utf-8'))
        used[manifest_path.relative_to(ROOT).as_posix()]=hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        scripts=info.get('build_script',{}) if manifest_name=='lineage_manifest.json' else {
            'experiment/visualization_v2/build_sensitivity.py':info['code_sha256']}
        for rel,digest in scripts.items():
            if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=digest:
                raise ValueError('Supplemental figure build script changed: '+rel)
            used[rel]=digest
        for rel,digest in info['input_sha256'].items():
            if verification['verified_artifacts'].get(rel)!=digest or hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=digest:
                raise ValueError('Supplemental figure source differs from verification: '+rel)
            used[rel]=digest
        output_paths=set()
        for name,digest in info['output_sha256'].items():
            path=ROOT/name if '/' in name else figure_dir/name
            if not path.resolve().is_relative_to(figure_dir.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                raise ValueError('Supplemental figure output changed: '+name)
            used[path.relative_to(ROOT).as_posix()]=digest
            output_paths.add(path.resolve())
        required=[image_name,'lineage_sources.csv' if manifest_name=='lineage_manifest.json' else 'source_exclusion_summary.csv']
        if not {(figure_dir/name).resolve() for name in required}.issubset(output_paths):
            raise ValueError('Supplemental manifest omits a consumed image or source table: '+manifest_name)
        extra_figures.append({'path':(figure_dir/image_name).relative_to(ROOT).as_posix(),'manifest':info})
    for name in ['source_exclusion_summary','lineage_sources']:
        with (figure_dir/(name+'.csv')).open(encoding='utf-8-sig',newline='') as source:
            tables[name]=list(csv.DictReader(source))
    manifest=json.loads((ROOT/'experiment/results/figure_manifest.json').read_text(encoding='utf-8'))
    summary=json.loads((ROOT/'experiment/results/analysis_summary.json').read_text(encoding='utf-8'))
    out={'status':'REPORT_READY','selection_method':'Verified rows/columns selected; repeated profile counts deduplicated and matching context member names grouped. No empirical estimates changed.',
         'source_hashes':used,'instructions':[(ROOT/'skill/SKILL.md').read_text(encoding='utf-8'),(ROOT/'skill/report_brief.md').read_text(encoding='utf-8'),(ROOT/'skill/visualization_revision_brief.md').read_text(encoding='utf-8')],
         'report_figure_paths':REPORT_FIGURES,'additional_figures':extra_figures,
         'citation_registry':registry,'clinical_evidence':clinical,'tables':tables,'figures':manifest['figures'],
         'analysis_summary':summary,
         'source_cautions':{'INCB':'373 classroom list rows: Yellow 197 + Green 176. Six selected INCB anchors plus one external partner; seven selected entities are not seven INCB-listed substances.',
            'PubChem':'Eight identity records include the additional fluvoxamine maleate form (CID 9560989).',
            'ChEMBL':'Fluvoxamine free form CHEMBL814 (93 activities) and maleate CHEMBL1409 (54) remain distinguishable; maleate maps to parent CHEMBL814.',
            'Reactome':'19 protein-pathway membership rows are not necessarily 19 distinct pathways; membership is not activation.',
            'DailyMed':'Four curated evidence records (E02/E03/E14/E15) from one fluvoxamine product label. These are not four labels or exactly four unique sections. E02 retells E01.',
            'OCD':'Clinical-precedence evidence can reuse drug-target/indication information and is not independent disease-causal evidence. Missing sources remain missing.'}}
    path=ROOT/'report/solar_evidence_digest.json'
    path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'path':path.relative_to(ROOT).as_posix(),'bytes':path.stat().st_size,'references':len(registry),'source_tables':len(used)}))


if __name__=='__main__':
    main()
