"""Apply only Solar-authored replacement fields and mechanically format citations."""
import copy
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from run_solar_report import ROOT, MODEL, cli_path, sha, verified_input, validate_document


def compose(base, revision, registry):
    result=copy.deepcopy(base)
    result['title']=revision['title'];result['abstract']=revision['abstract']
    result.pop('subtitle',None)
    cited=set()
    def suffix(ids):
        if not isinstance(ids,list) or any(not isinstance(x,str) or x not in registry for x in ids):
            raise ValueError('Unknown citation ID in Solar revision.')
        cited.update(ids)
        return ' ['+', '.join(ids)+']' if ids else ''
    positions={(i,j) for i,s in enumerate(base['sections']) for j,b in enumerate(s['blocks']) if b['type']=='paragraph'}
    seen=set()
    for patch in revision['paragraphs']:
        key=(patch['section'],patch['block'])
        if key not in positions or key in seen or not isinstance(patch['text'],str) or not patch['text'].strip():
            raise ValueError('Invalid or duplicate Solar paragraph replacement.')
        if re.search(r'\[[^\]]+\]',patch['text']):
            raise ValueError('Citations must be returned as source-ID metadata.')
        seen.add(key)
        result['sections'][key[0]]['blocks'][key[1]]['text']=patch['text']+suffix(patch['citation_ids'])
    if seen!=positions:
        raise ValueError('Some requested paragraphs were not revised by Solar.')
    def table(name):
        obj=copy.deepcopy(revision[name])
        if obj.get('type')!='table' or not 1<=len(obj['columns'])<=5:
            raise ValueError('Invalid Solar table dimensions.')
        obj['note']=obj.get('note','')+suffix(obj.pop('citation_ids'))
        return obj
    old=[(i,j) for i,s in enumerate(result['sections']) for j,b in enumerate(s['blocks']) if b['type']=='table']
    if len(old)!=1:
        raise ValueError('This revision contract expects one original identity table.')
    i,j=old[0];result['sections'][i]['blocks'][j]=table('identity_table')
    result['sections'][1]['blocks'].append(table('source_table'))
    result['sections'][3]['blocks'].append(table('clinical_table'))
    figures=[b for s in result['sections'] for b in s['blocks'] if b['type']=='figure']
    if len(revision['figure_citation_ids'])!=len(figures):
        raise ValueError('Figure citation count mismatch.')
    for figure,ids in zip(figures,revision['figure_citation_ids']):
        figure['caption']+=suffix(ids)
    result['references']=[{k:registry[i][k] for k in ['id','text','url']} for i in sorted(cited,key=int)]
    validate_document(result)
    return result


def main():
    bundle=verified_input()
    subprocess.run([sys.executable,str(ROOT/'skill/build_report_digest.py')],cwd=ROOT,check=True)
    digest_path=ROOT/'report/solar_evidence_digest.json'
    digest=json.loads(digest_path.read_text(encoding='utf-8'))
    base_path=ROOT/'report/solar_report.json'
    base=json.loads(base_path.read_text(encoding='utf-8'))
    base_manifest=json.loads((ROOT/'report/generation_manifest.json').read_text(encoding='utf-8'))
    if sha(base_path)!=base_manifest['output_sha256']:
        raise ValueError('Base report no longer matches the recorded Solar output.')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=ROOT/'report/private'/stamp;run.mkdir(parents=True)
    input_path=run/'revision_input.json'
    content={'base_report':base,'paragraph_positions':[{'section':i,'block':j} for i,s in enumerate(base['sections']) for j,b in enumerate(s['blocks']) if b['type']=='paragraph'],
             'verified_evidence':digest}
    input_path.write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding='utf-8')
    prompt=ROOT/'skill/solar_revision_request.md'
    for source in [base_path,ROOT/'report/generation_manifest.json',bundle,digest_path,prompt,ROOT/'opencode.json']:
        target=run/'inputs'/source.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    cli=cli_path()
    meta={'status':'started','requested_model':MODEL,'started_at_utc':stamp,'authorship_mode':'Solar base plus Solar-authored replacements; citation formatting and bibliography selection are mechanical.',
          'base_generation_session':base_manifest['session_id'],'base_output_sha256':sha(base_path),'private_run_directory':run.relative_to(ROOT).as_posix(),
          'model_version_pinned':False,
          'input_hashes':{p.relative_to(ROOT).as_posix():sha(p) for p in [bundle,digest_path,prompt,ROOT/'opencode.json',ROOT/'skill/SKILL.md',ROOT/'skill/report_brief.md',ROOT/'skill/build_report_digest.py']}}
    try:
        command=[cli,'run','--standalone','--model',MODEL,'--agent','solar-report','--format','json',
                 '--title','Solar scientific revision '+stamp,'--file',str(input_path),'--file',str(prompt),
                 'Return only the requested revision JSON. Rewrite every listed paragraph, provide the three complete tables, and select citation IDs. Follow the attached revision request.']
        print('Starting Solar revision '+stamp,flush=True)
        with (run/'events.jsonl').open('wb') as out,(run/'stderr.log').open('wb') as err:
            call=subprocess.run(command,cwd=ROOT,stdout=out,stderr=err,timeout=900)
        if call.returncode:raise RuntimeError('Solar revision CLI failed; inspect private logs.')
        events=[json.loads(line) for line in (run/'events.jsonl').read_text(encoding='utf-8').splitlines() if line.startswith('{')]
        ids={e['sessionID'] for e in events if e.get('sessionID')}
        if len(ids)!=1:raise ValueError('No unique revision session.')
        session=ids.pop();meta['session_id']=session
        export=subprocess.run([cli,'session','export',session,'--standalone'],cwd=ROOT,capture_output=True,timeout=90,check=True)
        (run/'session_export.json').write_bytes(export.stdout)
        record=json.loads(export.stdout)
        messages=[m for m in record['messages'] if m.get('type')=='assistant']
        if not messages or any(m.get('model',{}).get('providerID')!='upstage' or m.get('model',{}).get('id')!='solar-pro4' for m in messages):
            raise ValueError('Revision was not attributed to Solar Pro4.')
        final=messages[-1]
        if final.get('finish')!='stop':raise ValueError('Revision did not finish normally.')
        raw=''.join(c.get('text','') for c in final.get('content',[]) if c.get('type')=='text')
        (run/'solar_revision.json').write_text(raw,encoding='utf-8')
        revision=json.loads(raw)
        registry={r['id']:r for r in digest['citation_registry']}
        result=compose(base,revision,registry)
        shutil.copyfile(base_path,ROOT/'report/solar_base.json')
        shutil.copyfile(ROOT/'report/generation_manifest.json',ROOT/'report/solar_base_generation_manifest.json')
        (ROOT/'report/solar_revision.json').write_text(raw,encoding='utf-8')
        base_path.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        meta.update(status='revised_pending_scientific_and_layout_review',finish=final['finish'],
                    response_models=[m['model'] for m in messages],tokens=record['info'].get('tokens'),reported_cost_usd=record['info'].get('cost'),
                    revision_sha256=sha(ROOT/'report/solar_revision.json'),output_sha256=sha(base_path),
                    composition_script_sha256=sha(Path(__file__)),
                    base_manifest_sha256=sha(ROOT/'report/solar_base_generation_manifest.json'),
                    private_export_sha256=sha(run/'session_export.json'))
        (ROOT/'report/generation_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps({'status':meta['status'],'session_id':session,'output_sha256':meta['output_sha256'],'paragraphs':len(revision['paragraphs']),'references':len(result['references']),'tokens':meta['tokens']},ensure_ascii=False),flush=True)
    except Exception as exc:
        meta.update(status='failed',error_type=type(exc).__name__,error_summary=str(exc));raise
    finally:
        (run/'generation_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':main()
