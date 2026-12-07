"""Add verified reproducibility and source metadata to schema 5 composition."""

from copy import deepcopy
import hashlib
from pathlib import Path
import re

if __package__:
    from .compose_report_v5 import compose as compose_v5
else:
    from compose_report_v5 import compose as compose_v5


ROOT = Path(__file__).resolve().parents[1]
FRESH_SCHEMA_VERSION = 6
COMPOSER_PATH = 'skill/compose_report_v6.py'
COMPOSER_DEPENDENCIES = ('skill/compose_report_v5.py', 'skill/compose_report.py')
OFFLINE_ENTRY_POINTS = ('experiment/run.py', 'experiment/visualization_v2/run.py')
OFFLINE_REPORT_COMMANDS = tuple('python ' + entry for entry in OFFLINE_ENTRY_POINTS)
COMMAND_TOKEN = re.compile(
    r'[\w./\\:-]+\.py\b|'
    r'\b(?:python(?:3(?:\.\d+)?)?(?:\.exe)?|py)\s+--?[\w-]+', re.IGNORECASE,
)


def composition_manifest(root):
    def sha(relative):
        return hashlib.sha256((root / relative).read_bytes()).hexdigest()

    return {
        'fresh_composition_script_sha256': sha(COMPOSER_PATH),
        'fresh_composition_dependency_sha256': {path: sha(path) for path in COMPOSER_DEPENDENCIES},
    }


def composition_matches(root, generation):
    return all(generation.get(key) == expected for key, expected in composition_manifest(root).items())


def authored_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from authored_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from authored_strings(item)


def offline_commands(content):
    """Keep executable instructions wholly owned by verified project entry points."""
    if any(not (ROOT / path).is_file() for path in OFFLINE_ENTRY_POINTS):
        raise ValueError('The verified offline report entry points must exist in the repository.')
    if any(COMMAND_TOKEN.search(text) for text in authored_strings(content)):
        raise ValueError('The composer supplies the canonical offline commands. Omit authored commands and script paths.')
    return ' Offline reproduction uses ' + ' and '.join(OFFLINE_REPORT_COMMANDS) + '.'


def figure3_scope_text(content, digest):
    scopes = digest.get('figure3_source_scope')
    if not isinstance(scopes, dict) or scopes.keys() != {'E01', 'E03'}:
        raise ValueError('Figure 3 requires verified reviewed-source scope for E01 and E03.')
    study_rows = {row['evidence_id']: row for row in content['sections'][3]['table']['rows']}
    for evidence_id, expected_scope, source_locator, citation in (
        ('E01', 'abstract_checked', 'Abstract: control versus concurrent fluvoxamine', '1'),
        ('E03', 'full_label_section_checked', 'SPL section 7.2 / Lorazepam', '15'),
    ):
        row = study_rows[evidence_id]
        scope = scopes[evidence_id]
        if (not isinstance(scope, dict) or scope != {
            'review_scope': expected_scope, 'source_locator': source_locator, 'citation_id': citation,
            'clinical_harm_incidence_estimate_available_in_reviewed_source': False,
            'whole_study_measurement': 'unknown',
        } or scope['clinical_harm_incidence_estimate_available_in_reviewed_source'] is not False
                or any(row[key] != scope[key] for key in ('review_scope', 'source_locator', 'citation_id'))):
            raise ValueError(f'Figure 3 reviewed-source scope disagrees with the verified {evidence_id} metadata.')
    return (' Reviewed evidence: the E01 abstract [1] and the E03 fluvoxamine label section 7.2 [15]. '
            'Neither reviewed extract supplies a clinical harm incidence estimate. '
            'Whether the studies measured incidence is unknown.')


def compose(content, digest):
    if not isinstance(content, dict) or type(content.get('schema_version')) is not int \
            or content['schema_version'] != FRESH_SCHEMA_VERSION:
        raise ValueError(f'New Solar content must specify schema_version {FRESH_SCHEMA_VERSION}.')
    legacy = deepcopy(content)
    legacy['schema_version'] = 5
    doc = compose_v5(legacy, digest)
    doc['schema_version'] = FRESH_SCHEMA_VERSION

    closing = doc['sections'][5]['blocks'][-1]
    closing['text'] += offline_commands(content)

    figure3 = next(block for block in doc['sections'][3]['blocks'] if block['type'] == 'figure')
    figure3['caption'] += figure3_scope_text(content, digest)
    return doc
