"""Compose source-verified clinical context and preserve authored figure captions."""

import csv
from copy import deepcopy
import hashlib
import io
from pathlib import Path
import re

if __package__:
    from .compose_report_v7 import COMPOSER_DEPENDENCIES as V7_DEPENDENCIES, compose as compose_v7
else:
    from compose_report_v7 import COMPOSER_DEPENDENCIES as V7_DEPENDENCIES, compose as compose_v7

ROOT = Path(__file__).resolve().parents[1]
FRESH_SCHEMA_VERSION = 9
COMPOSER_PATH = 'skill/compose_report_v9.py'
COMPOSER_DEPENDENCIES = ('skill/compose_report_v7.py', *V7_DEPENDENCIES)
FIGURE_LABEL = re.compile(r'^Figure\s+(\d+)', re.IGNORECASE)
WHOLE_FIGURE_LABEL = re.compile(r'^Figure\s+(\d+)(?=[\s.:]|$)', re.IGNORECASE)
CITATION = re.compile(r'\[[0-9,;\s]+\]')
CLINICAL_SOURCE = 'data/curated/clinical_evidence.csv'
CLINICAL_IDS = {'E01', 'E03', 'E16', 'E17'}
CONTEXT_FIELDS = ('n', 'population', 'comparison_design', 'source_url', 'pmid',
                  'independence_group', 'review_scope', 'source_locator')
ROW_FIELDS = {'evidence_id', 'citation_id', 'review_scope', 'source_locator',
              'observed_finding', 'interpretation_limit', 'measurements'}


def composition_manifest(root):
    def sha(relative):
        return hashlib.sha256((root / relative).read_bytes()).hexdigest()

    return {
        'fresh_composition_script_sha256': sha(COMPOSER_PATH),
        'fresh_composition_dependency_sha256': {path: sha(path) for path in COMPOSER_DEPENDENCIES},
    }


def composition_matches(root, generation):
    return all(generation.get(key) == expected for key, expected in composition_manifest(root).items())


def indexed_context_rows(rows):
    selected = [row for row in rows if isinstance(row, dict) and row.get('evidence_id') in CLINICAL_IDS]
    result = {row['evidence_id']: row for row in selected}
    if len(selected) != len(CLINICAL_IDS) or result.keys() != CLINICAL_IDS:
        raise ValueError('Clinical contexts require exactly one E01, E03, E16 and E17 source row.')
    return result


def clinical_contexts(digest):
    """Match the digest's reader-facing study design to the bound curated CSV."""
    source_bytes = (ROOT / CLINICAL_SOURCE).read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != digest.get('source_hashes', {}).get(CLINICAL_SOURCE):
        raise ValueError('Clinical context source SHA-256 differs from the verified digest.')
    with io.StringIO(source_bytes.decode('utf-8-sig'), newline='') as source:
        originals = indexed_context_rows(csv.DictReader(source))
    recorded = indexed_context_rows(digest.get('clinical_evidence', []))
    registry = {item['id']: item for item in digest['citation_registry']}
    cells = {}
    for evidence_id, row in originals.items():
        projected = recorded[evidence_id]
        if any(not isinstance(row.get(key), str) or row[key] != projected.get(key) for key in CONTEXT_FIELDS):
            raise ValueError(f'{evidence_id} study context differs from the frozen source projection.')
        if not row['n'].isdigit() or int(row['n']) <= 0 or not row['population'].strip() or not row['comparison_design'].strip():
            raise ValueError(f'{evidence_id} needs a verified sample, population and comparison design.')
        citation = registry.get(projected.get('citation_id'), {})
        if citation.get('url') != row['source_url'] or (row['pmid'] and citation.get('pmid') != row['pmid']):
            raise ValueError(f'{evidence_id} citation differs from the verified study source.')
        cells[evidence_id] = {
            **{key: projected[key] for key in ('citation_id', 'review_scope', 'source_locator')},
            'population': f"{row['n']} {row['population']}. {row['comparison_design']}",
        }
    return cells


def figure_caption_body(caption, number, *, require_label=False):
    """Return the body of an explicit outer label, or None for unlabelled text."""
    if not isinstance(caption, str) or not caption.strip() or '\n' in caption or '\r' in caption:
        raise ValueError(f'Figure {number} requires a nonempty single-line caption.')
    value = caption.strip()
    label = FIGURE_LABEL.match(value)
    if label is None:
        if require_label:
            raise ValueError(f'Rendered caption is missing the Figure {number} label.')
        return None
    if label[1] != str(number):
        raise ValueError(f'Incorrect authored figure number; expected Figure {number}.')
    remainder = value[label.end():]
    if not remainder or remainder[0] not in ' \t.:':
        raise ValueError(f'Figure {number} requires a caption sentence or title after its label.')
    body = remainder.lstrip()
    if body.startswith(('.', ':')):
        body = body[1:].lstrip()
    if not any(character.isalpha() for character in CITATION.sub('', body)):
        raise ValueError(f'Figure {number} has an empty caption after its label.')
    inner = WHOLE_FIGURE_LABEL.match(body)
    if inner and inner[1] == str(number):
        raise ValueError(f'Figure {number} caption repeats its leading label.')
    return body


def add_clinical_context(table, digest):
    rows = table['rows']
    if not isinstance(rows, list) or not all(isinstance(row, dict) and row.keys() == ROW_FIELDS for row in rows):
        raise ValueError('Table 3 requires the exact authored clinical fields; population and design are source supplied.')
    indexed = indexed_context_rows(rows)
    if len(rows) != len(indexed):
        raise ValueError('Table 3 requires exactly the four verified clinical rows.')
    contexts = clinical_contexts(digest)
    for evidence_id, row in indexed.items():
        context = contexts[evidence_id]
        if any(row[key] != context[key] for key in ('citation_id', 'review_scope', 'source_locator')):
            raise ValueError(f'Table 3 {evidence_id} source or citation differs from its verified study.')
        row['population'] = context['population']


def compose(content, digest):
    if not isinstance(content, dict) or type(content.get('schema_version')) is not int \
            or content['schema_version'] != FRESH_SCHEMA_VERSION:
        raise ValueError(f'New Solar content must specify schema_version {FRESH_SCHEMA_VERSION}.')
    prepared = deepcopy(content)
    sections = prepared.get('sections')
    if not isinstance(sections, list) or len(sections) != 6 or not all(isinstance(s, dict) for s in sections):
        raise ValueError('Schema 9 requires exactly six authored sections.')
    if not isinstance(sections[3].get('table'), dict):
        raise ValueError('Schema 9 requires a structured clinical table.')
    add_clinical_context(sections[3]['table'], digest)
    captions = []
    for section in sections:
        figures = section.get('figures')
        if not isinstance(figures, list) or not all(isinstance(item, dict) for item in figures):
            raise ValueError('Schema 9 requires authored figure caption objects.')
        for figure in figures:
            number = len(captions) + 1
            caption = figure.get('caption')
            body = figure_caption_body(caption, number)
            canonical = f'Figure {number}. {body}' if body is not None else None
            captions.append((caption.strip(), canonical))
            if canonical is not None:
                figure['caption'] = canonical
    prepared['schema_version'] = 7
    doc = compose_v7(prepared, digest)
    doc['schema_version'] = FRESH_SCHEMA_VERSION
    rendered = (block for section in doc['sections'] for block in section['blocks'] if block['type'] == 'figure')
    for number, (block, (original, canonical)) in enumerate(zip(rendered, captions, strict=True), 1):
        if canonical is not None:
            if not block['caption'].startswith(canonical):
                raise ValueError(f'Cannot restore authored formatting for Figure {number}.')
            block['caption'] = original + block['caption'][len(canonical):]
        figure_caption_body(block['caption'], number, require_label=True)
    return doc
