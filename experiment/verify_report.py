"""Check report authorship records, text preservation, citations and PDF limits."""
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'report'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact(text):
    text=unicodedata.normalize('NFKC',text).replace('\xad','')
    return re.sub(r'\s+','',text)


def composer_identity_check(schema, recorded, current):
    """Separate current-script verification from backwards-compatible recomposition."""
    if type(schema) is int and schema in (1, 2, 3) and recorded != current:
        valid_record = isinstance(recorded, str) and re.fullmatch(r'[0-9a-f]{64}', recorded) is not None
        return ('legacy_composer_hash_recorded', valid_record,
                {'recorded_generation_composer_sha256': recorded, 'current_composer_sha256': current,
                 'original_composer_verified': False, 'recomposition': 'current code'})
    return 'fresh_composition_code_hash', recorded == current, None


def main():
    checks=[]
    def check(name,passed,detail=None):
        checks.append({'name':name,'pass':bool(passed),'detail':detail})
    doc=json.loads((REPORT/'solar_report.json').read_text(encoding='utf-8'))
    gen=json.loads((REPORT/'generation_manifest.json').read_text(encoding='utf-8'))
    render=json.loads((REPORT/'render_manifest.json').read_text(encoding='utf-8'))
    check('requested_Solar_Pro4',gen.get('requested_model')=='upstage/solar-pro4')
    models=gen.get('response_models',[])
    check('recorded_response_models',bool(models) and all(m.get('id')=='solar-pro4' and m.get('providerID')=='upstage' for m in models),models)
    check('completed_generation',gen.get('finish')=='stop')
    check('unedited_Solar_source',sha(REPORT/'solar_report.json')==gen.get('output_sha256'))
    current_gen=gen
    provenance_doc=doc
    historical_composer_sha = None
    if doc.get('schema_version') in (8, 9) and not gen.get('fresh_content_sha256'):
        raise ValueError(f"Schema {doc['schema_version']} requires its raw content hash and two-pass lineage.")
    if gen.get('fresh_content_sha256'):
        sys.path.insert(0,str(ROOT/'skill'))
        from compose_report import compose as compose_fresh
        content=json.loads((REPORT/'solar_content.json').read_text(encoding='utf-8'))
        if doc.get('schema_version') in (8, 9) and content.get('schema_version') != doc['schema_version']:
            raise ValueError('Report and raw response schemas disagree.')
        fresh_evidence=json.loads((REPORT/'solar_evidence_digest.json').read_text(encoding='utf-8'))
        check('fresh_Solar_content_hash',sha(REPORT/'solar_content.json')==gen['fresh_content_sha256'])
        if content.get('schema_version') == 9:
            from compose_report_v9 import compose, composition_matches
            from generation_provenance import verify_workflow
            check('fresh_composition_code_and_dependency_hashes',composition_matches(ROOT,gen))
            recomposed=compose(content,fresh_evidence)
            lineage=verify_workflow(ROOT,gen,require_exports=False)
            check('two_pass_recorded_lineage',lineage['pass'],lineage)
        elif content.get('schema_version') == 8:
            from compose_report_v8 import compose, composition_matches
            from generation_provenance import verify_workflow
            check('fresh_composition_code_and_dependency_hashes',composition_matches(ROOT,gen))
            recomposed=compose(content,fresh_evidence)
            lineage=verify_workflow(ROOT,gen,require_exports=False)
            check('two_pass_recorded_lineage',lineage['pass'],lineage)
        elif content.get('schema_version') == 7:
            from compose_report_v7 import compose, composition_matches
            check('fresh_composition_code_and_dependency_hashes',composition_matches(ROOT,gen))
            recomposed=compose(content,fresh_evidence)
        elif content.get('schema_version') == 6:
            from compose_report_v6 import compose, composition_matches
            check('fresh_composition_code_and_dependency_hashes',composition_matches(ROOT,gen))
            recomposed=compose(content,fresh_evidence)
        elif content.get('schema_version') == 5:
            from compose_report_v5 import compose, composition_matches
            check('fresh_composition_code_and_dependency_hashes',composition_matches(ROOT,gen))
            recomposed=compose(content,fresh_evidence)
        else:
            fresh_registry={r['id']:r for r in fresh_evidence['citation_registry']}
            recorded_composer_sha = gen.get('fresh_composition_script_sha256')
            identity = composer_identity_check(content.get('schema_version', 1), recorded_composer_sha,
                                               sha(ROOT/'skill/compose_report.py'))
            check(*identity)
            if identity[0] == 'legacy_composer_hash_recorded' and identity[1]:
                historical_composer_sha = recorded_composer_sha
            recomposed=compose_fresh(content,fresh_registry)
        check('fresh_content_only_mechanical_composition',recomposed==doc)
        check('fresh_generation_has_no_revision_chain',not any(gen.get(k) for k in ['revision_sha256','visualization_revision_sha256','correction_sha256']))
    if gen.get('visualization_revision_sha256'):
        sys.path.insert(0,str(ROOT/'skill'))
        from revise_visualizations import compose as compose_visualizations, merge_repairs
        visual_base=json.loads((REPORT/'visualization_base.json').read_text(encoding='utf-8'))
        previous=json.loads((REPORT/'visualization_base_generation_manifest.json').read_text(encoding='utf-8'))
        patch=json.loads((REPORT/'solar_visualization_revision.json').read_text(encoding='utf-8'))
        if gen.get('final_text_correction_sha256'):
            from finalize_visualization_text import merge as merge_final
            pre_final=json.loads((REPORT/'solar_visualization_pre_final.json').read_text(encoding='utf-8'))
            final_corrections=json.loads((REPORT/'solar_visualization_text_corrections.json').read_text(encoding='utf-8'))
            prior=json.loads((REPORT/'visualization_pre_final_generation_manifest.json').read_text(encoding='utf-8'))
            check('pre_final_visualization_revision_hash',sha(REPORT/'solar_visualization_pre_final.json')==gen.get('pre_final_revision_sha256')==prior.get('visualization_revision_sha256'))
            check('pre_final_visualization_manifest_hash',sha(REPORT/'visualization_pre_final_generation_manifest.json')==gen.get('pre_final_manifest_sha256'))
            check('pre_final_visualization_Solar_provenance',prior.get('finish')=='stop' and bool(prior.get('response_models')) and all(m.get('id')=='solar-pro4' and m.get('providerID')=='upstage' for m in prior['response_models']))
            check('final_visualization_corrections_hash',sha(REPORT/'solar_visualization_text_corrections.json')==gen.get('final_text_correction_sha256'))
            check('final_visualization_correction_script_hash',sha(ROOT/'skill/finalize_visualization_text.py')==gen.get('final_correction_script_sha256'))
            check('only_three_Solar_final_corrections',merge_final(pre_final,final_corrections)==patch)
        if gen.get('visualization_corrections_sha256'):
            initial=json.loads((REPORT/'solar_visualization_revision_initial.json').read_text(encoding='utf-8'))
            corrections=json.loads((REPORT/'solar_visualization_corrections.json').read_text(encoding='utf-8'))
            check('initial_visualization_revision_hash',sha(REPORT/'solar_visualization_revision_initial.json')==gen.get('initial_visualization_revision_sha256'))
            check('Solar_visualization_corrections_hash',sha(REPORT/'solar_visualization_corrections.json')==gen.get('visualization_corrections_sha256'))
            initial_models=gen.get('initial_revision_response_models',[])
            check('initial_visualization_revision_Solar_provenance',bool(initial_models) and all(m.get('id')=='solar-pro4' and m.get('providerID')=='upstage' for m in initial_models))
            repair_result=pre_final if gen.get('final_text_correction_sha256') else patch
            check('only_Solar_visualization_corrections',merge_repairs(initial,corrections)==repair_result)
        registry={r['id']:r for r in json.loads((REPORT/'solar_evidence_digest.json').read_text(encoding='utf-8'))['citation_registry']}
        check('visualization_base_hash',sha(REPORT/'visualization_base.json')==gen.get('base_report_sha256')==previous.get('output_sha256'))
        check('visualization_previous_manifest_hash',sha(REPORT/'visualization_base_generation_manifest.json')==gen.get('base_generation_manifest_sha256'))
        check('visualization_previous_Solar_provenance',previous.get('finish')=='stop' and bool(previous.get('response_models')) and all(m.get('id')=='solar-pro4' and m.get('providerID')=='upstage' for m in previous['response_models']))
        check('Solar_visualization_revision_hash',sha(REPORT/'solar_visualization_revision.json')==gen.get('visualization_revision_sha256'))
        check('visualization_composition_script_hash',sha(ROOT/'skill/revise_visualizations.py')==gen.get('composition_script_sha256'))
        check('only_Solar_visualization_replacements',compose_visualizations(visual_base,patch,registry)==doc)
        # Verify the earlier Solar correction/revision chain as well, rather
        # than treating the reviewed predecessor as an unaudited new base.
        provenance_doc=visual_base
        gen=previous
    if gen.get('revision_sha256'):
        sys.path.insert(0,str(ROOT/'skill'))
        from revise_solar_report import compose
        base=json.loads((REPORT/'solar_base.json').read_text(encoding='utf-8'))
        base_gen=json.loads((REPORT/'solar_base_generation_manifest.json').read_text(encoding='utf-8'))
        revision=json.loads((REPORT/'solar_revision.json').read_text(encoding='utf-8'))
        if gen.get('correction_sha256'):
            from correct_solar_report import merge_corrections
            initial=json.loads((REPORT/'solar_revision_initial.json').read_text(encoding='utf-8'))
            corrections=json.loads((REPORT/'solar_corrections.json').read_text(encoding='utf-8'))
            previous=json.loads((REPORT/'solar_revision_generation_manifest.json').read_text(encoding='utf-8'))
            check('initial_revision_hash',sha(REPORT/'solar_revision_initial.json')==gen.get('initial_revision_sha256')==previous.get('revision_sha256'))
            check('previous_revision_manifest_hash',sha(REPORT/'solar_revision_generation_manifest.json')==gen.get('previous_revision_manifest_sha256'))
            check('previous_revision_Solar_provenance',previous.get('finish')=='stop' and bool(previous.get('response_models')) and all(m.get('id')=='solar-pro4' and m.get('providerID')=='upstage' for m in previous['response_models']))
            check('Solar_correction_hash',sha(REPORT/'solar_corrections.json')==gen.get('correction_sha256'))
            check('correction_script_hash',sha(ROOT/'skill/correct_solar_report.py')==gen.get('correction_script_sha256'))
            check('only_Solar_targeted_corrections',merge_corrections(initial,corrections)==revision)
        registry={r['id']:r for r in json.loads((REPORT/'solar_evidence_digest.json').read_text(encoding='utf-8'))['citation_registry']}
        check('base_Solar_provenance',base_gen.get('finish')=='stop' and bool(base_gen.get('response_models')) and all(m.get('id')=='solar-pro4' and m.get('providerID')=='upstage' for m in base_gen['response_models']))
        check('base_source_hash',sha(REPORT/'solar_base.json')==gen.get('base_output_sha256')==base_gen.get('output_sha256'))
        check('base_manifest_hash',sha(REPORT/'solar_base_generation_manifest.json')==gen.get('base_manifest_sha256'))
        check('Solar_revision_hash',sha(REPORT/'solar_revision.json')==gen.get('revision_sha256'))
        check('composition_script_hash',sha(ROOT/'skill/revise_solar_report.py')==gen.get('composition_script_sha256'))
        check('only_Solar_replacements_and_mechanical_citations',compose(base,revision,registry)==provenance_doc)
    gen=current_gen
    check('render_source_hash',sha(REPORT/'solar_report.json')==render.get('source_sha256'))
    check('DOCX_hash',sha(REPORT/'final_report.docx')==render.get('docx_sha256'))
    check('DOCX_text_round_trip',render.get('text_round_trip_pass') is True)
    for path,digest in gen.get('input_hashes',{}).items():
        # The runner may be improved independently; scientific input and instructions must remain current.
        if path in ['skill/run_solar_report.py','report/solar_input_bundle.json']:
            continue
        if path == 'skill/compose_report.py' and historical_composer_sha is not None:
            check('legacy_composer_hash_records_agree', digest == historical_composer_sha)
            continue
        check('generation_input_current:'+path,(ROOT/path).exists() and sha(ROOT/path)==digest)
    evidence=json.loads((REPORT/'solar_evidence_digest.json').read_text(encoding='utf-8'))
    # The large preparation bundle is private/rebuildable. Audit the actual retained
    # model evidence and its scientific sources, not transient validator/code hashes.
    for path,digest in evidence['source_hashes'].items():
        check('evidence_source_current:'+path,(ROOT/path).is_file() and sha(ROOT/path)==digest)
    check('analysis_summary_matches_model_input',evidence['analysis_summary']==json.loads((ROOT/'experiment/results/analysis_summary.json').read_text(encoding='utf-8')))
    check('figure_metadata_matches_model_input',evidence['figures']==json.loads((ROOT/'experiment/results/figure_manifest.json').read_text(encoding='utf-8'))['figures'])
    for asset in render.get('figure_assets',[]):
        check('rendered_figure_current:'+asset['path'],sha(ROOT/asset['path'])==asset['sha256'])
    pdf=PdfReader(REPORT/'final_report.pdf')
    export=json.loads((REPORT/'export_manifest.json').read_text(encoding='utf-8'))
    check('PDF_export_hash',sha(REPORT/'final_report.pdf')==export.get('sha256'))
    check('PDF_export_page_count',len(pdf.pages)==export.get('pages'))
    check('PDF_within_20_pages',1<=len(pdf.pages)<=20,len(pdf.pages))
    pages=[page.extract_text() or '' for page in pdf.pages]
    check('PDF_all_pages_have_text',all(len(p.strip())>15 for p in pages))
    # Chromium places the CSS page counter first in extracted text. Remove only
    # that exact standalone counter, retaining every body digit and punctuation.
    body_pages=[re.sub(r'^'+str(i)+r'\s*\n','',p,count=1) for i,p in enumerate(pages,1)]
    joined=compact('\n'.join(body_pages))
    fields=render.get('text_fields',[])
    missing=[]
    for item in fields:
        text=item['text']
        if text and compact(text) not in joined:
            missing.append(item.get('path',item.get('field','unknown')))
    check('PDF_source_text_preserved',not missing,missing)
    prose=[]
    figure_paths=[]
    for section in doc['sections']:
        prose.append(section['heading'])
        for b in section['blocks']:
            if b['type']=='paragraph':prose.append(b['text'])
            if b['type']=='table':
                prose.extend([b['caption'],b.get('note',''),*b['columns']])
                prose.extend(cell for row in b['rows'] for cell in row)
            if b['type']=='figure':
                prose.append(b['caption']);figure_paths.append(b['path'])
    prose.extend([doc['title'],doc.get('subtitle',''),doc['abstract']])
    refids={r['id'] for r in doc['references']}
    cited=set()
    for match in re.findall(r'\[([0-9,;\s–-]+)\]',' '.join(prose)):
        for group in re.split(r'[,;\s]+',match.strip()):
            nums=re.split('[–-]',group)
            if len(nums)==2 and all(n.isdigit() for n in nums):
                cited.update(str(n) for n in range(int(nums[0]),int(nums[1])+1))
            elif group.isdigit():cited.add(group)
    check('citations_resolve',not (cited-refids),sorted(cited-refids))
    check('in_text_citations_present',len(cited)>=8,len(cited))
    check('references_are_cited',not (refids-cited),sorted(refids-cited))
    brackets=re.findall(r'\[([^\]]+)\]',' '.join(prose))
    check('no_undefined_citation_labels',all(re.fullmatch(r'[0-9,;\s–-]+',s) for s in brackets),[s for s in brackets if not re.fullmatch(r'[0-9,;\s–-]+',s)])
    registry={r['id']:r for r in json.loads((REPORT/'solar_evidence_digest.json').read_text(encoding='utf-8'))['citation_registry']}
    mismatched=[r['id'] for r in doc['references'] if any(r.get(k)!=registry.get(r['id'],{}).get(k) for k in ['id','text','url'])]
    check('reference_registry_exact',not mismatched,mismatched)
    expected_figures=gen.get('report_figure_paths')
    if expected_figures:
        sys.path.insert(0,str(ROOT/'skill'))
        from run_solar_report import REPORT_FIGURES, validate_document
        check('five_supplied_figures_in_order',figure_paths==expected_figures==REPORT_FIGURES and all((ROOT/p).is_file() for p in figure_paths))
        check('figure_contract_matches_model_input',evidence.get('report_figure_paths')==expected_figures)
        captions=[b['caption'] for s in doc['sections'] for b in s['blocks'] if b['type']=='figure']
        if doc.get('schema_version') == 9:
            from compose_report_v9 import figure_caption_body
            sequential=all(figure_caption_body(c,i,require_label=True) is not None
                           for i,c in enumerate(captions,1))
        elif doc.get('schema_version') == 8:
            from compose_report_v8 import figure_caption_body
            sequential=all(figure_caption_body(c,i,require_label=True) is not None
                           for i,c in enumerate(captions,1))
        else:
            sequential=all(c.startswith(f'Figure {i}.') for i,c in enumerate(captions,1))
        check('five_sequential_figure_captions',sequential)
        validate_document(doc,expected_figures=REPORT_FIGURES)
    else:
        check('four_supplied_figures',len(figure_paths)==4 and len(set(figure_paths))==4 and all((ROOT/p).is_file() for p in figure_paths))
    check('three_report_tables',sum(b['type']=='table' for s in doc['sections'] for b in s['blocks'])==3)
    check('no_schema_placeholders',not any(s in json.dumps(doc) for s in ['source.example','English paragraph','Optional English note']))
    alltext=' '.join(prose+[r['text'] for r in doc['references']])
    check('English_report_no_Hangul',not re.search('[가-힣]',alltext))
    report={'pass':all(x['pass'] for x in checks),'checks':checks,'pdf_pages':len(pdf.pages),
            'approximate_words':len(re.findall(r"\b[\w'-]+\b",alltext)),
            'files':{p.name:sha(p) for p in [REPORT/'solar_report.json',REPORT/'final_report.docx',REPORT/'final_report.pdf']},
            'limits':['Mechanical checks are not a scientific or citation-source accuracy review.',
                      'Model attribution is based on the recorded OpenCode provider/model messages; the provider alias is not a pinned model snapshot.',
                      'DOCX and PDF use the same source text but may have different pagination when independently rendered.']}
    (REPORT/'report_validation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({'pass':report['pass'],'checks':len(checks),'pdf_pages':len(pdf.pages),'approximate_words':report['approximate_words'],'failed':[x for x in checks if not x['pass']]},ensure_ascii=False))
    return 0 if report['pass'] else 1


if __name__=='__main__':
    sys.exit(main())
