"""Apply a bounded Solar-authored visualization revision to the reviewed report."""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from run_solar_report import ROOT, MODEL, REPORT_FIGURES, cli_path, sha, verified_input, validate_document

SECTIONS = [0, 1, 2, 5]


def merge_repairs(initial, repairs):
    result=copy.deepcopy(initial)
    patches=repairs.get('section_paragraphs',[])
    if [p.get('section') for p in patches]!=[2]:
        raise ValueError('Repair may replace only the assay paragraph and five captions.')
    if [f.get('path') for f in repairs.get('figures',[])]!=REPORT_FIGURES:
        raise ValueError('Repair requires five figure captions in order.')
    result['section_paragraphs']=[copy.deepcopy(patches[0]) if p['section']==2 else p for p in result['section_paragraphs']]
    result['figures']=copy.deepcopy(repairs['figures'])
    return result


def compose(base, revision, registry):
    """Preserve Solar sentences; insert its replacements and format source IDs."""
    result=copy.deepcopy(base)
    for key in ['title','abstract']:
        if not isinstance(revision.get(key),str) or not revision[key].strip():
            raise ValueError('Missing Solar '+key)
        result[key]=revision[key]
    result.pop('subtitle',None)
    def cited_text(item,key):
        value=item.get(key)
        ids=item.get('citation_ids')
        if not isinstance(value,str) or not value.strip():
            raise ValueError('Expected nonempty Solar text.')
        if not isinstance(ids,list) or any(not isinstance(i,str) or i not in registry for i in ids):
            raise ValueError('Unknown or malformed Solar citation IDs.')
        # Canonicalize only numeric citation marks already chosen by Solar.
        # Some responses repeat their citation_ids in a trailing bracket.
        groups=re.findall(r'\[([^\]]+)\]',value)
        if any(not re.fullmatch(r'[0-9,;\s]+',g) or not set(re.findall(r'\d+',g)).issubset(ids) for g in groups):
            raise ValueError('Inline citations differ from Solar citation metadata.')
        value=re.sub(r'\s*\[[0-9,;\s]+\]','',value).strip()
        if '[' in value or ']' in value:raise ValueError('Malformed citation bracket.')
        return value+(' ['+', '.join(ids)+']' if ids else '')
    figures=revision.get('figures',[])
    if [f.get('path') for f in figures]!=REPORT_FIGURES:
        raise ValueError('All five exact figure paths are required in order.')
    new_figures=[]
    for i,figure in enumerate(figures,1):
        caption=cited_text(figure,'caption')
        if not caption.startswith(f'Figure {i}.'):
            raise ValueError('Solar figure caption numbering differs from its position.')
        if len(figure['caption'].split())>110:
            raise ValueError('Solar caption exceeds the bounded revision budget.')
        new_figures.append({'type':'figure','path':figure['path'],'caption':caption})
    # These three unchanged sections' existing prose can refer to old figure
    # numbers. Only reference numbering is mechanically updated, never wording.
    old_to_new={1:1,2:3,3:4,4:5}
    old_paths=['experiment/figures/'+f for f in
               ['03_metabolic_connections.png','02_clinical_context.png','04_psychiatric_evidence.png','06_pgx_gap.png']]
    for si,section in enumerate(result['sections']):
        for bi,block in enumerate(section['blocks']):
            if block['type']=='figure':
                index=old_paths.index(block['path'])+1
                section['blocks'][bi]=copy.deepcopy(new_figures[old_to_new[index]-1])
            elif si not in SECTIONS:
                for key in ['text','caption','note']:
                    if key in block:
                        block[key]=re.sub(r'\bFigure ([1-4])\b',lambda m:'Figure '+str(old_to_new[int(m[1])]),block[key])
    patches=revision.get('section_paragraphs',[])
    if [p.get('section') for p in patches]!=SECTIONS:
        raise ValueError('Exactly sections 0, 1, 2, 5 are required in order.')
    for patch in patches:
        paragraphs=patch.get('paragraphs',[])
        if not 1<=len(paragraphs)<=3:
            raise ValueError('Expected one to three replacement paragraphs per section.')
        if patch['section']==2 and sum(len(p['text'].split()) for p in paragraphs)>180:
            raise ValueError('Assay interpretation must replace the old enumeration, at most 180 words.')
        section=result['sections'][patch['section']]
        retained=[b for b in section['blocks'] if b['type']!='paragraph']
        section['blocks']=[{'type':'paragraph','text':cited_text(p,'text')} for p in paragraphs]+retained
    result['sections'][2]['blocks'].append(copy.deepcopy(new_figures[1]))
    alltext=' '.join(b.get('text','')+' '+b.get('caption','')+' '+b.get('note','')+
                     ' '.join(c for row in b.get('rows',[]) for c in row)
                     for s in result['sections'] for b in s['blocks'])
    used={n for group in re.findall(r'\[([0-9,;\s]+)\]',alltext) for n in re.findall(r'\d+',group)}
    result['references']=[{k:registry[i][k] for k in ['id','text','url']} for i in sorted(used,key=int)]
    validate_document(result,expected_figures=REPORT_FIGURES)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repair-from',type=Path,help='Rejected Solar revision JSON; repair only its assay paragraph and captions.')
    args=parser.parse_args()
    bundle=verified_input()
    subprocess.run([sys.executable,str(ROOT/'skill/build_report_digest.py')],cwd=ROOT,check=True)
    digest_path=ROOT/'report/solar_evidence_digest.json'
    digest=json.loads(digest_path.read_text(encoding='utf-8'))
    base_path=ROOT/'report/solar_report.json'
    base=json.loads(base_path.read_text(encoding='utf-8'))
    previous_path=ROOT/'report/generation_manifest.json'
    previous=json.loads(previous_path.read_text(encoding='utf-8'))
    if previous.get('visualization_revision_sha256'):
        raise ValueError('This bounded revision has already been applied; preserve its lineage.')
    if sha(base_path)!=previous.get('output_sha256'):
        raise ValueError('Reviewed base differs from its recorded Solar authorship.')
    validate_document(base)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=ROOT/'report/private'/stamp
    run.mkdir(parents=True)
    request=run/'visualization_input.json'
    # Do not include paragraphs being replaced: copying them would preserve the
    # very enumeration/duplication this revision is intended to remove.
    retained=[{'section':i,'heading':s['heading'],'blocks':[b for b in s['blocks']
               if b['type']=='table' or (i not in SECTIONS and b['type']=='paragraph')]}
              for i,s in enumerate(base['sections'])]
    content={'retained_content_for_context':retained,'verified_evidence':digest}
    prompt=ROOT/'skill/solar_visualization_request.md'
    initial=None
    initial_models=None
    if args.repair_from:
        initial_path=args.repair_from.resolve(strict=True)
        if not initial_path.is_relative_to((ROOT/'report/private').resolve()):
            raise ValueError('Repair source must be a recorded private Solar response.')
        initial=json.loads(initial_path.read_text(encoding='utf-8'))
        record=json.loads((initial_path.parent/'session_export.json').read_bytes())
        initial_models=[m['model'] for m in record['messages'] if m.get('type')=='assistant']
        if not initial_models or any(m.get('id')!='solar-pro4' or m.get('providerID')!='upstage' for m in initial_models):
            raise ValueError('Repair predecessor lacks Solar model attribution.')
        content['revision_to_repair']=initial
        prompt=ROOT/'skill/solar_visualization_repair_request.md'
    request.write_text(json.dumps(content,indent=2,ensure_ascii=False),encoding='utf-8')
    inputs=[bundle,digest_path,prompt,ROOT/'skill/visualization_revision_brief.md',ROOT/'skill/SKILL.md',
            ROOT/'skill/report_brief.md',ROOT/'skill/build_report_digest.py',ROOT/'opencode.json',Path(__file__)]
    for source in [*inputs,base_path,previous_path]:
        target=run/'inputs'/source.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    meta={'status':'started','requested_model':MODEL,'started_at_utc':stamp,
          'input_hashes':{p.relative_to(ROOT).as_posix():sha(p) for p in inputs},
          'base_report_sha256':sha(base_path),'base_generation_manifest_sha256':sha(previous_path),
          'report_figure_paths':REPORT_FIGURES,'model_version_pinned':False,
          'private_run_directory':run.relative_to(ROOT).as_posix(),
          'authorship_scope':'Reviewed Solar base plus Solar-authored section and caption replacements; source brackets, bibliography selection and figure-reference numbering are mechanical.'}
    cli=cli_path()
    try:
        print('Starting bounded Solar visualization revision '+stamp,flush=True)
        with (run/'events.jsonl').open('wb') as out,(run/'stderr.log').open('wb') as err:
            subprocess.run([cli,'run','--standalone','--model',MODEL,'--agent','solar-report','--format','json',
                            '--title','Solar five-figure revision '+stamp,'--file',str(request),'--file',str(prompt),
                            ('Return ONLY section_paragraphs containing section 2 and five figures. This is a repair: do not return other sections, title or abstract. ' if initial is not None else 'Return ONLY the bounded revision object: title, abstract, four section_paragraphs entries and five figures. ')+
                            'Use separate citation_ids. Copy the five figure paths exactly.'],
                           cwd=ROOT,stdout=out,stderr=err,check=True,timeout=900)
        events=[json.loads(line) for line in (run/'events.jsonl').read_text(encoding='utf-8-sig').splitlines() if line.startswith('{')]
        sessions={e['sessionID'] for e in events if e.get('sessionID')}
        if len(sessions)!=1 or any(e.get('type')=='error' for e in events):
            raise ValueError('No successful unique Solar revision session.')
        session=sessions.pop();meta['session_id']=session
        export=subprocess.run([cli,'session','export',session,'--standalone'],cwd=ROOT,capture_output=True,check=True,timeout=90)
        (run/'session_export.json').write_bytes(export.stdout)
        record=json.loads(export.stdout)
        messages=[m for m in record['messages'] if m.get('type')=='assistant']
        if not messages or any(m.get('model',{}).get('providerID')!='upstage' or m.get('model',{}).get('id')!='solar-pro4' for m in messages):
            raise ValueError('Response was not attributed to Solar Pro4.')
        for m in messages:
            if any(c.get('type') in ['tool-call','tool_use'] and (c.get('toolName') or c.get('name'))!='read' for c in m.get('content',[])):
                raise ValueError('Unexpected tool execution in Solar revision.')
        final=messages[-1]
        if final.get('finish')!='stop':raise ValueError('Solar revision did not finish normally.')
        raw=''.join(c.get('text','') for c in final.get('content',[]) if c.get('type')=='text')
        (run/'solar_visualization_revision.json').write_text(raw,encoding='utf-8')
        response=json.loads(raw)
        revision=merge_repairs(initial,response) if initial is not None else response
        result=compose(base,revision,{r['id']:r for r in digest['citation_registry']})
        shutil.copyfile(base_path,ROOT/'report/visualization_base.json')
        shutil.copyfile(previous_path,ROOT/'report/visualization_base_generation_manifest.json')
        revision_path=ROOT/'report/solar_visualization_revision.json'
        if initial is None:
            revision_path.write_text(raw,encoding='utf-8')
        else:
            shutil.copyfile(initial_path,ROOT/'report/solar_visualization_revision_initial.json')
            (ROOT/'report/solar_visualization_corrections.json').write_text(raw,encoding='utf-8')
            revision_path.write_text(json.dumps(revision,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            meta.update(initial_visualization_revision_sha256=sha(ROOT/'report/solar_visualization_revision_initial.json'),
                        visualization_corrections_sha256=sha(ROOT/'report/solar_visualization_corrections.json'),
                        initial_revision_response_models=initial_models,
                        initial_revision_export_sha256=sha(initial_path.parent/'session_export.json'))
        base_path.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        meta.update(status='revised_pending_scientific_and_layout_review',finish=final['finish'],
                    response_models=[m['model'] for m in messages],tokens=record['info'].get('tokens'),
                    reported_cost_usd=record['info'].get('cost'),
                    visualization_revision_sha256=sha(revision_path),output_sha256=sha(base_path),
                    composition_script_sha256=sha(Path(__file__)),private_export_sha256=sha(run/'session_export.json'))
        previous_path.write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps({k:meta[k] for k in ['status','session_id','output_sha256','tokens','reported_cost_usd']}),flush=True)
    except Exception as exc:
        meta.update(status='failed',error_type=type(exc).__name__,error_summary=str(exc))
        raise
    finally:
        (run/'generation_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':main()
