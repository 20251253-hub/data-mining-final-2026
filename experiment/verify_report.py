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
        check('only_Solar_replacements_and_mechanical_citations',compose(base,revision,registry)==doc)
    check('render_source_hash',sha(REPORT/'solar_report.json')==render.get('source_sha256'))
    check('DOCX_hash',sha(REPORT/'final_report.docx')==render.get('docx_sha256'))
    check('DOCX_text_round_trip',render.get('text_round_trip_pass') is True)
    for path,digest in gen.get('input_hashes',{}).items():
        # The runner may be improved independently; scientific input and instructions must remain current.
        if path in ['skill/run_solar_report.py','report/solar_input_bundle.json']:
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
