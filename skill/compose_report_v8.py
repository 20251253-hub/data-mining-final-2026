"""Preserve correctly numbered authored captions through the frozen v7 composer."""

from copy import deepcopy
import hashlib
import re

if __package__:
    from .compose_report_v7 import compose as compose_v7
else:
    from compose_report_v7 import compose as compose_v7

FRESH_SCHEMA_VERSION = 8
COMPOSER_PATH = 'skill/compose_report_v8.py'
COMPOSER_DEPENDENCIES = (
    'skill/compose_report_v7.py', 'skill/compose_report_v6.py',
    'skill/compose_report_v5.py', 'skill/compose_report.py',
)
FIGURE_LABEL = re.compile(r'^Figure\s+(\d+)', re.IGNORECASE)
CITATION = re.compile(r'\[[0-9,;\s]+\]')


def composition_manifest(root):
    def sha(relative):
        return hashlib.sha256((root / relative).read_bytes()).hexdigest()

    return {
        'fresh_composition_script_sha256': sha(COMPOSER_PATH),
        'fresh_composition_dependency_sha256': {path: sha(path) for path in COMPOSER_DEPENDENCIES},
    }


def composition_matches(root, generation):
    return all(generation.get(key) == expected for key, expected in composition_manifest(root).items())


def figure_caption_body(caption, number, *, require_label=False):
    """Return the body of a matching authored label, or None for unlabelled text."""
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
    if not any(c.isalpha() for c in CITATION.sub('', body)):
        raise ValueError(f'Figure {number} has an empty caption after its label.')
    if FIGURE_LABEL.match(body):
        raise ValueError(f'Figure {number} caption repeats its leading label.')
    return body


def compose(content, digest):
    if not isinstance(content, dict) or type(content.get('schema_version')) is not int \
            or content['schema_version'] != FRESH_SCHEMA_VERSION:
        raise ValueError(f'New Solar content must specify schema_version {FRESH_SCHEMA_VERSION}.')
    prepared = deepcopy(content)
    figures = []
    sections = prepared.get('sections')
    if not isinstance(sections, list) or not all(isinstance(s, dict) for s in sections):
        raise ValueError('Schema 8 requires authored sections.')
    for section in sections:
        items = section.get('figures')
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ValueError('Schema 8 requires authored figure caption objects.')
        for figure in items:
            number = len(figures) + 1
            caption = figure.get('caption')
            body = figure_caption_body(caption, number)
            figures.append((caption.strip(), body))
            if body is not None:
                figure['caption'] = body

    prepared['schema_version'] = 7
    doc = compose_v7(prepared, digest)
    doc['schema_version'] = FRESH_SCHEMA_VERSION
    rendered = (b for section in doc['sections'] for b in section['blocks'] if b['type'] == 'figure')
    for number, (block, (original, body)) in enumerate(zip(rendered, figures, strict=True), 1):
        if body is not None:
            composed_prefix = f'Figure {number}. {body}'
            if not block['caption'].startswith(composed_prefix):
                raise ValueError(f'Cannot restore authored formatting for Figure {number}.')
            block['caption'] = original + block['caption'][len(composed_prefix):]
        figure_caption_body(block['caption'], number, require_label=True)
    return doc
