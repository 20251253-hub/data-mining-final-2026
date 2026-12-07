"""Compose fixed report metadata around independently authored science."""

from copy import deepcopy
import hashlib

if __package__:
    from .compose_report import classroom_list_counts, source_measures
    from .compose_report_v6 import compose as compose_v6
else:
    from compose_report import classroom_list_counts, source_measures
    from compose_report_v6 import compose as compose_v6


FRESH_SCHEMA_VERSION = 7
COMPOSER_PATH = 'skill/compose_report_v7.py'
COMPOSER_DEPENDENCIES = ('skill/compose_report_v6.py', 'skill/compose_report_v5.py', 'skill/compose_report.py')
TABLE_TITLES = {
    1: 'Identifiers for selected INCB substances',
    2: 'Database extracts and linking fields',
    4: 'Human studies and limits of interpretation',
}
PROVENANCE_FOOTER = (
    'Solar Pro4 authored the English research manuscript from the frozen evidence and report-writing skill. '
    'Python computed the numerical results and generated the figures. Fresh manuscript authoring is separate '
    'from analytical reproduction.'
)
TABLE_FIELDS = {'columns', 'rows', 'note', 'citation_ids'}
CONCLUSION_FIELDS = {'heading', 'paragraphs', 'design', 'design_notes', 'table', 'figures'}
PARAGRAPH_FIELDS = {'text', 'citation_ids'}


def composition_manifest(root):
    def sha(relative):
        return hashlib.sha256((root / relative).read_bytes()).hexdigest()

    return {
        'fresh_composition_script_sha256': sha(COMPOSER_PATH),
        'fresh_composition_dependency_sha256': {path: sha(path) for path in COMPOSER_DEPENDENCIES},
    }


def composition_matches(root, generation):
    return all(generation.get(key) == expected for key, expected in composition_manifest(root).items())


def add_table_metadata(sections):
    for number, title in TABLE_TITLES.items():
        table = sections[number - 1].get('table')
        if not isinstance(table, dict):
            raise ValueError(f'Schema 7 requires a table in Section {number}.')
        if table.keys() - {'caption'} != TABLE_FIELDS:
            raise ValueError('Schema 7 table fields are columns, rows, note and citation_ids, plus an optional blank caption.')
        supplied_title = table.get('caption', '')
        if not isinstance(supplied_title, str) or supplied_title.strip():
            raise ValueError('Table titles are fixed display metadata; omit authored table captions.')
        table['caption'] = title

    measures = source_measures(classroom_list_counts())
    rows = sections[1]['table'].get('rows')
    if not isinstance(rows, list):
        raise ValueError('Table 2 requires one role row for each source.')
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {'source', 'connection', 'citation_ids'}:
            raise ValueError('Table 2 rows require source, connection and citation_ids only; omit authored measures.')
        source = row['source']
        if not isinstance(source, str) or source not in measures or source in seen:
            raise ValueError('Table 2 source is unknown or duplicated.')
        seen.add(source)
        row['measures'] = [{'count': count, 'unit': unit} for count, unit in measures[source]]
    if seen != measures.keys():
        raise ValueError('Table 2 requires one role row for each source.')


def compose(content, digest):
    if not isinstance(content, dict) or type(content.get('schema_version')) is not int \
            or content['schema_version'] != FRESH_SCHEMA_VERSION:
        raise ValueError(f'New Solar content must specify schema_version {FRESH_SCHEMA_VERSION}.')
    prepared = deepcopy(content)
    sections = prepared.get('sections')
    if not isinstance(sections, list) or len(sections) != 6 or not all(isinstance(s, dict) for s in sections):
        raise ValueError('Schema 7 requires exactly six sections.')
    conclusion = sections[5]
    if conclusion.keys() != CONCLUSION_FIELDS:
        raise ValueError('Schema 7 Section 6 fields must match the synthesis and design structure.')
    synthesis = conclusion['paragraphs']
    if not isinstance(synthesis, list) or len(synthesis) != 1:
        raise ValueError('Section 6 requires exactly one authored scientific synthesis paragraph.')
    if not isinstance(synthesis[0], dict) or synthesis[0].keys() != PARAGRAPH_FIELDS:
        raise ValueError('Schema 7 synthesis paragraph fields are text and citation_ids.')
    add_table_metadata(sections)
    synthesis.append({'text': PROVENANCE_FOOTER, 'citation_ids': []})
    prepared['schema_version'] = 6
    doc = compose_v6(prepared, digest)
    doc['schema_version'] = FRESH_SCHEMA_VERSION
    return doc
