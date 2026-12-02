"""Apply three source-review corrections written by Solar to its visualization revision."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess

from run_solar_report import ROOT, MODEL, cli_path, sha, verified_input
from revise_visualizations import compose

POSITIONS={(0,0),(2,0),(5,0)}


def merge(initial, corrections):
    result=copy.deepcopy(initial)
    patches=corrections.get('paragraphs',[])
    keys=[(p.get('section'),p.get('paragraph')) for p in patches]
    if len(keys)!=len(POSITIONS) or set(keys)!=POSITIONS:
        raise ValueError('Exactly the three reviewed paragraph positions are required.')
    sections={s['section']:s for s in result['section_paragraphs']}
    for patch in patches:
        if not isinstance(patch.get('text'),str) or not patch['text'].strip():
            raise ValueError('Missing Solar correction text.')
        if len(patch['text'].split())>180:
            raise ValueError('A targeted correction exceeds 180 words.')
        sections[patch['section']]['paragraphs'][patch['paragraph']]={k:patch[k] for k in ['text','citation_ids']}
    return result


def main():
    bundle=verified_input()
    report=ROOT/'report'
    previous_path=report/'generation_manifest.json'
    previous=json.loads(previous_path.read_text(encoding='utf-8'))
    revision_path=report/'solar_visualization_revision.json'
    if previous.get('final_text_correction_sha256'):
        raise ValueError('This bounded final correction is already applied.')
    if sha(revision_path)!=previous.get('visualization_revision_sha256') or sha(report/'solar_report.json')!=previous.get('output_sha256'):
        raise ValueError('Current Solar report or revision differs from its provenance.')
    initial=json.loads(revision_path.read_text(encoding='utf-8'))
    digest_path=report/'solar_evidence_digest.json'
    digest=json.loads(digest_path.read_text(encoding='utf-8'))
    prompt=ROOT/'skill/solar_visualization_final_request.md'
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=report/'private'/stamp;run.mkdir(parents=True)
    request=run/'correction_input.json'
    paragraphs=[{'section':s['section'],'paragraph':j,**p} for s in initial['section_paragraphs']
                for j,p in enumerate(s['paragraphs']) if (s['section'],j) in POSITIONS]
    request.write_text(json.dumps({'paragraphs_to_replace':paragraphs,'verified_evidence':digest},indent=2,ensure_ascii=False),encoding='utf-8')
    inputs=[bundle,digest_path,prompt,ROOT/'skill/visualization_revision_brief.md',ROOT/'skill/SKILL.md',
            ROOT/'skill/report_brief.md',ROOT/'skill/build_report_digest.py',ROOT/'opencode.json',Path(__file__)]
    for source in [*inputs,revision_path,previous_path]:
        target=run/'inputs'/source.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    meta=copy.deepcopy(previous)
    meta.update(status='final_correction_started',started_at_utc=stamp,
                private_run_directory=run.relative_to(ROOT).as_posix(),
                input_hashes={p.relative_to(ROOT).as_posix():sha(p) for p in inputs})
    cli=cli_path()
    try:
        print('Starting three-paragraph Solar correction '+stamp,flush=True)
        with (run/'events.jsonl').open('wb') as out,(run/'stderr.log').open('wb') as err:
            subprocess.run([cli,'run','--standalone','--model',MODEL,'--agent','solar-report','--format','json',
                            '--title','Solar final scientific corrections '+stamp,'--file',str(request),'--file',str(prompt),
                            'Return only the three requested paragraph replacements with section, paragraph, text and citation_ids. No other fields.'],
                           cwd=ROOT,stdout=out,stderr=err,check=True,timeout=900)
        events=[json.loads(line) for line in (run/'events.jsonl').read_text(encoding='utf-8-sig').splitlines() if line.startswith('{')]
        sessions={e['sessionID'] for e in events if e.get('sessionID')}
        if len(sessions)!=1 or any(e.get('type')=='error' for e in events):raise ValueError('Invalid correction session.')
        session=sessions.pop()
        exported=subprocess.run([cli,'session','export',session,'--standalone'],cwd=ROOT,capture_output=True,check=True,timeout=90)
        (run/'session_export.json').write_bytes(exported.stdout)
        record=json.loads(exported.stdout)
        messages=[m for m in record['messages'] if m.get('type')=='assistant']
        if not messages or any(m.get('model',{}).get('id')!='solar-pro4' or m.get('model',{}).get('providerID')!='upstage' for m in messages):raise ValueError('Incorrect model attribution.')
        for m in messages:
            if any(c.get('type') in ['tool-call','tool_use'] and (c.get('toolName') or c.get('name'))!='read' for c in m.get('content',[])):raise ValueError('Unexpected tool execution.')
        final=messages[-1]
        if final.get('finish')!='stop':raise ValueError('Correction was truncated.')
        raw=''.join(c.get('text','') for c in final.get('content',[]) if c.get('type')=='text')
        (run/'solar_corrections.json').write_text(raw,encoding='utf-8')
        corrections=json.loads(raw)
        merged=merge(initial,corrections)
        base=json.loads((report/'visualization_base.json').read_text(encoding='utf-8'))
        result=compose(base,merged,{r['id']:r for r in digest['citation_registry']})
        shutil.copyfile(revision_path,report/'solar_visualization_pre_final.json')
        shutil.copyfile(previous_path,report/'visualization_pre_final_generation_manifest.json')
        (report/'solar_visualization_text_corrections.json').write_text(raw,encoding='utf-8')
        revision_path.write_text(json.dumps(merged,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        (report/'solar_report.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        meta.update(status='corrected_pending_scientific_and_layout_review',session_id=session,finish='stop',
                    response_models=[m['model'] for m in messages],tokens=record['info'].get('tokens'),reported_cost_usd=record['info'].get('cost'),
                    pre_final_revision_sha256=sha(report/'solar_visualization_pre_final.json'),
                    pre_final_manifest_sha256=sha(report/'visualization_pre_final_generation_manifest.json'),
                    final_text_correction_sha256=sha(report/'solar_visualization_text_corrections.json'),
                    final_correction_script_sha256=sha(Path(__file__)),
                    visualization_revision_sha256=sha(revision_path),output_sha256=sha(report/'solar_report.json'),
                    private_export_sha256=sha(run/'session_export.json'))
        previous_path.write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps({k:meta[k] for k in ['status','session_id','output_sha256','tokens','reported_cost_usd']}),flush=True)
    except Exception as exc:
        meta.update(status='failed',error_type=type(exc).__name__,error_summary=str(exc));raise
    finally:
        (run/'generation_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':main()
