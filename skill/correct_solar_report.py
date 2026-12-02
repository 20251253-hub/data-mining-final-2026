"""Request narrowly scoped Solar corrections and retain the complete authorship chain."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys

from run_solar_report import ROOT, MODEL, cli_path, sha, verified_input
from revise_solar_report import compose

POSITIONS={(0,0),(0,1),(1,1),(4,0),(5,0),(5,1),(5,3)}


def merge_corrections(initial, corrections):
    result=copy.deepcopy(initial)
    patches=corrections.get('paragraphs',[])
    keys=[(p['section'],p['block']) for p in patches]
    if len(keys)!=len(POSITIONS) or set(keys)!=POSITIONS:
        raise ValueError('Solar must return exactly the seven requested paragraph positions.')
    index={(p['section'],p['block']):i for i,p in enumerate(result['paragraphs'])}
    for p in patches:
        result['paragraphs'][index[(p['section'],p['block'])]]=p
    return result


def main():
    bundle=verified_input()
    digest_path=ROOT/'report/solar_evidence_digest.json'
    digest=json.loads(digest_path.read_text(encoding='utf-8'))
    previous_path=ROOT/'report/generation_manifest.json'
    previous=json.loads(previous_path.read_text(encoding='utf-8'))
    revision_path=ROOT/'report/solar_revision.json'
    initial=json.loads(revision_path.read_text(encoding='utf-8'))
    if sha(revision_path)!=previous['revision_sha256'] or sha(ROOT/'report/solar_report.json')!=previous['output_sha256']:
        raise ValueError('Solar base differs from recorded output.')
    if (ROOT/'report/solar_revision_initial.json').exists():
        raise ValueError('This bounded correction has already been applied; preserve its lineage.')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=ROOT/'report/private'/stamp;run.mkdir(parents=True)
    prompt=ROOT/'skill/solar_correction_request.md'
    request=run/'correction_input.json'
    request.write_text(json.dumps({'paragraphs':[p for p in initial['paragraphs'] if (p['section'],p['block']) in POSITIONS],
                                  'verified_evidence':digest},ensure_ascii=False,indent=2),encoding='utf-8')
    for source in [revision_path,previous_path,bundle,digest_path,prompt,ROOT/'opencode.json']:
        target=run/'inputs'/source.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    meta=copy.deepcopy(previous)
    meta.update(status='correction_started',started_at_utc=stamp,private_run_directory=run.relative_to(ROOT).as_posix(),
                previous_revision_session=previous['session_id'],input_hashes={p.relative_to(ROOT).as_posix():sha(p) for p in
                [bundle,digest_path,prompt,ROOT/'opencode.json',ROOT/'skill/SKILL.md',ROOT/'skill/report_brief.md',ROOT/'skill/build_report_digest.py']})
    cli=cli_path()
    try:
        print('Starting seven-paragraph Solar correction '+stamp,flush=True)
        with (run/'events.jsonl').open('wb') as out,(run/'stderr.log').open('wb') as err:
            subprocess.run([cli,'run','--standalone','--model',MODEL,'--agent','solar-report','--format','json',
                            '--title','Solar targeted correction '+stamp,'--file',str(request),'--file',str(prompt),
                            'Return only the seven requested paragraph replacements and citation IDs. Correct the directional hypothesis consistently.'],
                           cwd=ROOT,stdout=out,stderr=err,check=True,timeout=900)
        events=[json.loads(line) for line in (run/'events.jsonl').read_text(encoding='utf-8').splitlines() if line.startswith('{')]
        sessions={e['sessionID'] for e in events if e.get('sessionID')}
        if len(sessions)!=1:raise ValueError('No unique Solar correction session.')
        session=sessions.pop()
        exported=subprocess.run([cli,'session','export',session,'--standalone'],cwd=ROOT,capture_output=True,check=True,timeout=90)
        (run/'session_export.json').write_bytes(exported.stdout)
        record=json.loads(exported.stdout)
        messages=[m for m in record['messages'] if m.get('type')=='assistant']
        if not messages or any(m.get('model',{}).get('id')!='solar-pro4' or m.get('model',{}).get('providerID')!='upstage' for m in messages):
            raise ValueError('Correction model attribution differs from Solar Pro4.')
        final=messages[-1]
        if final.get('finish')!='stop':raise ValueError('Correction generation did not finish normally.')
        raw=''.join(c.get('text','') for c in final['content'] if c.get('type')=='text')
        (run/'solar_corrections.json').write_text(raw,encoding='utf-8')
        corrections=json.loads(raw)
        merged=merge_corrections(initial,corrections)
        base=json.loads((ROOT/'report/solar_base.json').read_text(encoding='utf-8'))
        result=compose(base,merged,{r['id']:r for r in digest['citation_registry']})
        shutil.copyfile(revision_path,ROOT/'report/solar_revision_initial.json')
        shutil.copyfile(previous_path,ROOT/'report/solar_revision_generation_manifest.json')
        (ROOT/'report/solar_corrections.json').write_text(raw,encoding='utf-8')
        revision_path.write_text(json.dumps(merged,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        (ROOT/'report/solar_report.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        meta.update(status='corrected_pending_scientific_and_layout_review',session_id=session,finish='stop',
                    response_models=[m['model'] for m in messages],tokens=record['info'].get('tokens'),reported_cost_usd=record['info'].get('cost'),
                    initial_revision_sha256=sha(ROOT/'report/solar_revision_initial.json'),
                    previous_revision_manifest_sha256=sha(ROOT/'report/solar_revision_generation_manifest.json'),
                    correction_sha256=sha(ROOT/'report/solar_corrections.json'),correction_script_sha256=sha(Path(__file__)),
                    revision_sha256=sha(revision_path),output_sha256=sha(ROOT/'report/solar_report.json'),
                    private_export_sha256=sha(run/'session_export.json'))
        previous_path.write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps({'status':meta['status'],'session_id':session,'output_sha256':meta['output_sha256'],'paragraphs':len(corrections['paragraphs']),'references':len(result['references'])}),flush=True)
    except Exception as exc:
        meta.update(status='failed',error_type=type(exc).__name__,error_summary=str(exc));raise
    finally:
        (run/'generation_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':main()
