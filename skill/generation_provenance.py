"""Verify the fixed two-session authoring workflow and its same-run evidence."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
from urllib.parse import unquote, urlsplit

WORKFLOW_NAME = 'solar_two_pass_v1'
STAGE_INPUTS = {
    'draft': ('report/solar_evidence_digest.json', 'skill/solar_request.md'),
    'final': ('report/solar_evidence_digest.json', 'skill/solar_request.md',
              'skill/solar_final_request.md', 'report/solar_draft.txt',
              'report/solar_draft_diagnostics.json'),
}
STAGE_INSTRUCTIONS = {
    'draft': ('Read both attached files completely. Author a new English research manuscript using '
              'schema_version 9 and the complete content contract. Return only the complete content JSON. '
              'Use no tools except reading the supplied local files.'),
    'final': ('Read all five attached files completely. Independently check the same-trial draft against '
              'the frozen evidence and both writing instructions, including the deterministic diagnostics. '
              'Write the complete final English manuscript as schema_version 9 content JSON. Do not return '
              'a review, patch or partial response. Use no tools except reading the supplied local files.'),
}
RAW_PATHS = {'draft': 'report/solar_draft.txt', 'final': 'report/solar_content.json'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def local_path(project, relative, *, file=True):
    require(isinstance(relative, str) and relative != '', 'Missing project-relative provenance path.')
    pure = PurePosixPath(relative)
    require(not pure.is_absolute() and pure.as_posix() == relative
            and not any(p in ('.', '..') or ':' in p or '\\' in p for p in pure.parts),
            'Provenance path must be canonical and project-relative.')
    path = project / relative
    require(path.resolve() == path and path.is_relative_to(project), 'Redirected provenance path.')
    if file:
        require(path.is_file(), f'Missing provenance file: {relative}.')
    return path


def private_location(project, stage):
    name = stage.get('name')
    require(name in STAGE_INPUTS, 'Unknown authoring stage.')
    relative = stage.get('private_directory')
    folder = local_path(project, relative, file=False)
    parts = PurePosixPath(relative).parts
    require(len(parts) == 4 and parts[:2] == ('report', 'private') and parts[3] == name,
            'Stage evidence must be in its own named private run directory.')
    require(stage.get('raw_path') == RAW_PATHS[name], 'Wrong public raw response path.')
    return folder


def model_check(stage):
    models = stage.get('response_models')
    require(stage.get('finish') == 'stop' and isinstance(models, list) and models
            and all(isinstance(m, dict) and m.get('providerID') == 'upstage'
                    and m.get('id') == 'solar-pro4' for m in models),
            'Each stage requires a completed Solar Pro4 response.')
    require(isinstance(stage.get('session_id'), str) and stage['session_id'], 'Missing stage session ID.')


def stage_database(project, stage):
    folder = private_location(project, stage)
    path = local_path(project, (folder / 'opencode_data/opencode/opencode.db').relative_to(project).as_posix())
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        credentials = db.execute('SELECT COUNT(*) FROM credential').fetchone()[0]
        sessions = db.execute('SELECT id,parent_id,fork_session_id FROM session_v2').fetchall()
    require(credentials == 0 and sessions == [(stage.get('session_id'), None, None)],
            'Stage database must contain its one independent session and zero credentials.')
    return {'pass': True, 'database': path.relative_to(project).as_posix(),
            'session_rows': 1, 'credential_rows': 0, 'session_id': sessions[0][0]}


def recorded_path(project, value):
    require(isinstance(value, str) and value and not value.startswith('data:'),
            'Expected a supplied local file path.')
    if value.startswith('file:'):
        parsed = urlsplit(value)
        require(parsed.netloc in ('', 'localhost'), 'Remote file URL is not a supplied input.')
        value = unquote(parsed.path)
        if os.name == 'nt' and re.match(r'^/[A-Za-z]:/', value):
            value = value[1:]
    path = Path(value)
    if not path.is_absolute():
        path = project / path
    resolved = path.resolve()
    require(resolved.is_relative_to(project), 'Model read or attachment escaped its project.')
    return resolved.relative_to(project).as_posix()


def verify_private_stage(project, stage):
    """Check actual exports before allowing a draft to become final-stage input."""
    project = project.resolve()
    folder = private_location(project, stage)
    model_check(stage)
    name = stage['name']
    expected = STAGE_INPUTS[name]
    require(set(stage.get('input_hashes', {})) == set(expected), 'Unexpected stage input set.')
    for relative in expected:
        current = local_path(project, relative)
        snapshot = local_path(project, (folder/'inputs'/relative).relative_to(project).as_posix())
        require(sha(current) == sha(snapshot) == stage['input_hashes'][relative],
                f'Stage input snapshot changed: {relative}.')
    export_path = local_path(project, (folder/'session_export.json').relative_to(project).as_posix())
    require(sha(export_path) == stage.get('private_export_sha256'), 'Stage export hash changed.')
    record = read(export_path)
    require(record.get('info', {}).get('id') == stage['session_id'], 'Exported session identity mismatch.')
    info = record.get('info', {})
    require(info.get('title') == f'INCB English report {folder.parent.name} {name}',
            'Exported session title does not identify this run and stage.')
    created_ms = info.get('time', {}).get('created')
    require(type(created_ms) in (int, float) and created_ms > 0,
            'Exported stage creation time is missing.')
    messages = record.get('messages', [])
    require(isinstance(messages, list) and all(isinstance(m, dict) for m in messages),
            'Malformed exported conversation.')
    kinds = [(m.get('type') or m.get('role')) for m in messages]
    require(all(kind in ('user', 'assistant', 'agent-switched', 'idle') for kind in kinds),
            'Unexpected conversation input or summary record in the fresh session.')
    dialogue = [kind for kind in kinds if kind in ('user', 'assistant')]
    require(dialogue and dialogue[0] == 'user' and all(kind == 'assistant' for kind in dialogue[1:]),
            'Fresh dialogue must begin with its one user request followed by assistant responses.')
    users = [m for m in messages if (m.get('type') or m.get('role')) == 'user']
    assistants = [m for m in messages if (m.get('type') or m.get('role')) == 'assistant']
    require(len(users) == 1 and assistants and assistants[-1].get('finish') == 'stop',
            'Each stage must have exactly one user turn and a completed response.')
    require([m.get('model') for m in assistants] == stage['response_models'],
            'Exported response models differ from the recorded stage.')
    raw = ''.join(p.get('text', '') for p in assistants[-1].get('content', [])
                  if p.get('type') == 'text').encode('utf-8')
    private_raw = local_path(project, (folder/'solar_response.txt').relative_to(project).as_posix())
    require(raw and raw == private_raw.read_bytes() and sha(private_raw) == stage.get('raw_sha256'),
            'Stage raw bytes differ from the exported final assistant response.')
    user = users[0]
    remaining = user.get('text', '')
    for relative in expected:
        contents = (folder/'inputs'/relative).read_bytes().decode('utf-8')
        wrapped = f'<file name="{Path(relative).name}">\n{contents}\n</file>'
        require(remaining.count(wrapped) == 1, f'Missing or altered inline input: {relative}.')
        remaining = remaining.replace(wrapped, '', 1)
    instruction = STAGE_INSTRUCTIONS[name]
    require(remaining.strip() in (instruction, '"' + instruction + '"'),
            'Stage prompt contains unexpected text or inputs.')
    for part in user.get('content', []) + user.get('files', []):
        if part.get('type') == 'file':
            require(recorded_path(project, part.get('path') or part.get('filePath') or part.get('url')) in expected,
                    'Unexpected attached file.')
        elif part.get('type') == 'text':
            require(not part.get('text'), 'Unexpected additional user text block.')
        else:
            raise ValueError('Unexpected user input part.')
    reads = []
    for message in assistants:
        for part in message.get('content', []):
            if part.get('type') not in ('tool-call', 'tool_use', 'tool'):
                continue
            require((part.get('toolName') or part.get('name') or part.get('tool')) == 'read',
                    'A stage executed an unauthorized tool.')
            data = part.get('input') or part.get('state', {}).get('input', {})
            require(isinstance(data, dict), 'Malformed read input.')
            relative = recorded_path(project, data.get('filePath') or data.get('path'))
            require(relative in expected, 'Stage read an unsupplied file.')
            reads.append(relative)
    events_path = local_path(project, (folder/'events.jsonl').relative_to(project).as_posix())
    events = []
    for line in events_path.read_text(encoding='utf-8-sig').splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    ids = {e.get('sessionID') for e in events if e.get('sessionID')}
    require(ids == {stage['session_id']} and not any(e.get('type') == 'error' for e in events),
            'Stage event log contains missing, additional or failed sessions.')
    return {'pass': True, 'name': name, 'session_id': stage['session_id'], 'user_messages': 1,
            'raw_sha256': stage['raw_sha256'], 'exact_inline_inputs': list(expected),
            'recorded_read_paths': reads, 'created_at_unix': created_ms / 1000,
            'database': stage_database(project, stage)}


def verify_workflow(project, generation, *, require_exports):
    """Offline replay checks recorded lineage; live checks also inspect exports and databases."""
    project = project.resolve()
    flow = generation.get('workflow', {})
    require(flow.get('name') == WORKFLOW_NAME and flow.get('planned_stages') == ['draft', 'final']
            and type(flow.get('model_attempts_started')) is int and flow['model_attempts_started'] == 2,
            'Expected exactly the registered two authoring invocations.')
    stages = flow.get('stages', [])
    require(isinstance(stages, list) and len(stages) == 2
            and [s.get('name') for s in stages] == ['draft', 'final'],
            'Two ordered completed authoring stages are required.')
    locations = [private_location(project, s) for s in stages]
    require(locations[0].parent == locations[1].parent
            and stages[0].get('session_id') != stages[1].get('session_id')
            and stages[0].get('private_export_sha256') != stages[1].get('private_export_sha256'),
            'Stages must be distinct sessions within one run.')
    for stage in stages:
        model_check(stage)
        require(re.fullmatch(r'[0-9a-f]{64}', stage.get('private_export_sha256', '')) is not None,
                'Missing recorded stage export hash.')
        require(set(stage.get('input_hashes', {})) == set(STAGE_INPUTS[stage['name']]),
                'Unexpected recorded input set.')
        require(sha(local_path(project, stage['raw_path'])) == stage.get('raw_sha256'),
                'Published raw stage response changed.')
        for relative, fingerprint in stage['input_hashes'].items():
            require(sha(local_path(project, relative)) == fingerprint, 'Recorded stage input changed.')
    draft, final = stages
    for field, key in (('session_id', 'session_id'), ('finish', 'finish'),
                       ('response_models', 'response_models'), ('private_run_directory', 'private_directory'),
                       ('private_export_sha256', 'private_export_sha256'), ('fresh_content_sha256', 'raw_sha256')):
        require(generation.get(field) == final.get(key), 'Top-level generation aliases must identify the final stage.')
    require(not any(generation.get(k) for k in ('revision_sha256', 'visualization_revision_sha256', 'correction_sha256')),
            'Historical manuscript revision is not a fresh two-pass run.')
    if read(project / RAW_PATHS['final']).get('schema_version') == 9:
        algorithm_hashes = generation.get('input_hashes')
        require(isinstance(algorithm_hashes, dict), 'Missing diagnostic algorithm identity.')
        for relative in ('skill/run_solar_report.py', 'skill/report_issue_checks.py'):
            require(algorithm_hashes.get(relative) == sha(local_path(project, relative)),
                    f'Missing or changed diagnostic algorithm fingerprint: {relative}.')
    if __package__:
        from .run_solar_report import draft_diagnostics
    else:
        from run_solar_report import draft_diagnostics
    diagnostics = draft_diagnostics((project/RAW_PATHS['draft']).read_bytes(),
                                    (project/'report/solar_evidence_digest.json').read_bytes())
    canonical = (json.dumps(diagnostics, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    require((project/'report/solar_draft_diagnostics.json').read_bytes() == canonical,
            'Draft diagnostics differ from deterministic validation of the same raw draft and evidence.')
    result = {'pass': True, 'workflow': WORKFLOW_NAME, 'stage_session_ids': [s['session_id'] for s in stages],
              'first_pass_status': diagnostics['status'], 'provider_exports_checked': require_exports,
              'limitation': ('Provider/model attribution is checked against the recorded local OpenCode exports.'
                             if require_exports else 'Offline lineage checks recorded hashes and metadata; private provider exports are not shipped.'),
              'stages': []}
    if require_exports:
        result['stages'] = [verify_private_stage(project, s) for s in stages]
    return result
