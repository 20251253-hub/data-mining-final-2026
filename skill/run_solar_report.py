"""Generate report prose with the configured Solar Pro4 via OpenCode; no prose editing."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'upstage/solar-pro4'
FIGURES = ['03_metabolic_connections.png', '02_clinical_context.png',
           '04_psychiatric_evidence.png', '06_pgx_gap.png']
REPORT_FIGURES = [
    'experiment/visualization_v2/output/08_evidence_lineage.png',
    'experiment/visualization_v2/output/07_data_selection_sensitivity.png',
    'experiment/figures/02_clinical_context.png',
    'experiment/figures/04_psychiatric_evidence.png',
    'experiment/figures/06_pgx_gap.png',
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cli_path():
    if os.name == 'nt':
        found = shutil.which('opencode.exe')
        fallback = Path(os.environ.get('APPDATA', Path.home()/'AppData/Roaming'))/'npm/node_modules/@opencode/cli/bin/opencode.exe'
        if found or fallback.is_file():
            return found or str(fallback)
    found = shutil.which('opencode')
    if not found:
        raise RuntimeError('OpenCode CLI not found; use the existing configured installation.')
    return found


def verified_input():
    path = ROOT/'report/solar_input_bundle.json'
    bundle = json.loads(path.read_text(encoding='utf-8'))
    if bundle.get('status') != 'REPORT_READY' or bundle.get('issues'):
        raise ValueError('A current REPORT_READY bundle with no issues is required.')
    verification = json.loads((ROOT/'experiment/results/verification.json').read_text(encoding='utf-8'))
    if verification.get('pass') is not True or not verification.get('offline_replay', {}).get('performed'):
        raise ValueError('Passed verification and offline replay are required.')
    for group in ['artifacts', 'instructions', 'figure_files']:
        for item in bundle[group]:
            p = (ROOT/item['path']).resolve()
            if not p.is_relative_to(ROOT) or sha(p) != item['sha256']:
                raise ValueError('Stale or invalid bundle input: '+item['path'])
    for rel, digest in verification['verified_artifacts'].items():
        if sha(ROOT/rel) != digest:
            raise ValueError('Changed artifact since verification: '+rel)
    return path


def validate_document(doc, expected_figures=None):
    # The default retains the historical four-figure composition contract.
    # New generation explicitly supplies the current five-figure contract.
    if expected_figures is None:
        expected_figures = ['experiment/figures/'+f for f in FIGURES]
    def string(x):
        if not isinstance(x, str) or not x.strip():
            raise ValueError('Expected a nonempty report text string.')
    for name in ['title', 'abstract', 'abstract_heading', 'references_heading']:
        string(doc.get(name))
    if not isinstance(doc.get('sections'), list) or not 5 <= len(doc['sections']) <= 7:
        raise ValueError('Expected 5–7 substantive sections.')
    figures=[]
    for section in doc['sections']:
        string(section.get('heading'))
        if not isinstance(section.get('blocks'), list) or not section['blocks']:
            raise ValueError('Missing section blocks.')
        for block in section['blocks']:
            kind=block.get('type')
            if kind == 'paragraph':
                string(block.get('text'))
            elif kind == 'table':
                string(block.get('caption'))
                columns=block.get('columns', [])
                if not 1 <= len(columns) <= 6 or not block.get('rows'):
                    raise ValueError('Invalid table dimensions.')
                for cell in columns:
                    string(cell)
                for row in block['rows']:
                    if len(row) != len(columns) or not all(isinstance(cell,str) for cell in row):
                        raise ValueError('Invalid table row.')
            elif kind == 'figure':
                string(block.get('caption'))
                figures.append(block.get('path'))
            else:
                raise ValueError('Unknown report block type: '+str(kind))
    if figures != expected_figures:
        raise ValueError('Figure paths or order differ from the report contract.')
    refs=doc.get('references', [])
    if not refs or len({ref.get('id') for ref in refs}) != len(refs):
        raise ValueError('References missing or IDs duplicated.')
    for ref in refs:
        string(ref.get('id')); string(ref.get('text'))
        if ref.get('url') and not ref['url'].startswith('https://'):
            raise ValueError('Reference URL must use HTTPS.')
    if sum(b['type']=='table' for s in doc['sections'] for b in s['blocks'])!=3:
        raise ValueError('Expected exactly three report tables; revise the generation instructions.')
    text=' '.join(b.get('text','')+' '+b.get('note','')+' '+b.get('caption','') for s in doc['sections'] for b in s['blocks'])
    cited={n for group in re.findall(r'\[([0-9,;\s]+)\]',text) for n in re.findall(r'\d+',group)}
    if cited!={ref['id'] for ref in refs} or len(cited)<8:
        raise ValueError('All reference IDs must appear in the text and resolve to the registry.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout', type=int, default=900)
    args=parser.parse_args()
    bundle=verified_input()
    subprocess.run([sys.executable,str(ROOT/'skill/build_report_digest.py')],cwd=ROOT,check=True)
    digest=ROOT/'report/solar_evidence_digest.json'
    cli=cli_path()
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=ROOT/'report/private'/stamp
    run.mkdir(parents=True)
    prompt=ROOT/'skill/solar_request.md'
    for source in [bundle,digest,prompt,ROOT/'skill/SKILL.md',ROOT/'skill/report_brief.md',ROOT/'skill/visualization_revision_brief.md',ROOT/'opencode.json']:
        target=run/'inputs'/source.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    command=[cli,'run','--standalone','--model',MODEL,'--agent','solar-report',
             '--format','json','--title','INCB English report '+stamp,
             '--file',str(digest),'--file',str(prompt),
             'Read both attached files completely. Follow the embedded skill and generation request. Return only the complete English report JSON. No tools except reading supplied local evidence; no planning response.']
    meta={'schema_version':1,'status':'started','started_at_utc':stamp,'requested_model':MODEL,
          'official_model_documentation':'https://console.upstage.ai/docs/models/solar-pro-4',
          'cli_documentation':'https://opencode.ai/docs/cli/commands/',
          'opencode_version':subprocess.check_output([cli,'--version'],text=True).strip(),
          'input_hashes':{str(p.relative_to(ROOT)).replace('\\','/'):sha(p) for p in
                          [bundle,digest,prompt,ROOT/'skill/build_report_digest.py',ROOT/'skill/SKILL.md',ROOT/'skill/report_brief.md',ROOT/'skill/visualization_revision_brief.md',ROOT/'opencode.json',Path(__file__)]},
          'report_figure_paths':REPORT_FIGURES,
          'private_run_directory':run.relative_to(ROOT).as_posix(),
          'model_version_pinned':False,
          'authorship_scope':'Report narrative, headings, tables, captions and references are the unedited Solar output; document rendering is mechanical.'}
    print('Starting Solar Pro4 report generation; private log: '+run.relative_to(ROOT).as_posix(),flush=True)
    try:
        with (run/'events.jsonl').open('wb') as output, (run/'stderr.log').open('wb') as errors:
            result=subprocess.run(command,cwd=ROOT,stdout=output,stderr=errors,timeout=args.timeout)
        meta['exit_code']=result.returncode
        events=[]
        for line in (run/'events.jsonl').read_text(encoding='utf-8-sig').splitlines():
            try: events.append(json.loads(line))
            except json.JSONDecodeError: continue
        ids={e.get('sessionID') for e in events if e.get('sessionID')}
        if result.returncode or len(ids)!=1 or any(e.get('type')=='error' for e in events):
            raise RuntimeError('OpenCode did not return one successful report session; see private logs.')
        session=ids.pop();meta['session_id']=session
        export=subprocess.run([cli,'session','export',session,'--standalone'],cwd=ROOT,capture_output=True,timeout=90)
        (run/'session_export.json').write_bytes(export.stdout)
        if export.returncode:
            raise RuntimeError('Could not export the report session for model verification.')
        record=json.loads(export.stdout)
        assistant=[m for m in record.get('messages',[]) if m.get('type')=='assistant']
        if not assistant:
            raise ValueError('No assistant response in the exported session.')
        for m in assistant:
            model=m.get('model',{})
            if model.get('providerID')!='upstage' or model.get('id')!='solar-pro4':
                raise ValueError('A report response was not attributed to upstage/solar-pro4.')
            if any(c.get('type') in ['tool-call','tool_use'] and (c.get('toolName') or c.get('name'))!='read' for c in m.get('content',[])):
                raise ValueError('Unexpected tool execution in report generation; inspect session before acceptance.')
        final=assistant[-1]
        if final.get('finish')!='stop':
            raise ValueError('Report generation did not complete with finish=stop.')
        raw=''.join(c.get('text','') for c in final.get('content',[]) if c.get('type')=='text')
        (run/'solar_response.txt').write_text(raw,encoding='utf-8')
        doc=json.loads(raw)
        validate_document(doc, expected_figures=REPORT_FIGURES)
        registry={r['id']:r for r in json.loads(digest.read_text(encoding='utf-8'))['citation_registry']}
        for ref in doc['references']:
            expected=registry.get(ref['id'],{})
            if any(ref.get(k)!=expected.get(k) for k in ['id','text','url']):
                raise ValueError('Report reference does not exactly match the evidence registry: '+ref['id'])
        (run/'solar_report.json').write_text(raw,encoding='utf-8')
        destination=ROOT/'report/solar_report.json'
        destination.write_text(raw,encoding='utf-8')
        meta.update(status='generated_pending_scientific_and_layout_review',
                    response_models=[m.get('model') for m in assistant],
                    finish=final.get('finish'),tokens=record.get('info',{}).get('tokens'),
                    reported_cost_usd=record.get('info',{}).get('cost'),
                    output_path=destination.relative_to(ROOT).as_posix(),output_sha256=sha(destination),
                    private_export_sha256=sha(run/'session_export.json'),
                    sections=len(doc['sections']),references=len(doc['references']))
        print(json.dumps({k:meta[k] for k in ['status','requested_model','session_id','output_sha256','sections','references','tokens','reported_cost_usd']},ensure_ascii=False),flush=True)
    except Exception as exc:
        meta.update(status='failed',error_type=type(exc).__name__,error_summary=str(exc))
        raise
    finally:
        (run/'generation_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        if meta['status'].startswith('generated'):
            (ROOT/'report/generation_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
