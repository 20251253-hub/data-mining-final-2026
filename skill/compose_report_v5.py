"""Validate source-bound report facts around the frozen schema 1–4 composer."""

from copy import deepcopy
import hashlib
import re

if __package__:
    from .compose_report import compose as compose_core
else:
    from compose_report import compose as compose_core


FRESH_SCHEMA_VERSION = 5
COMPOSER_PATH = 'skill/compose_report_v5.py'
CORE_PATH = 'skill/compose_report.py'
FACT_FIELDS = {
    'ot_ids': {'queried': int, 'matched': int, 'no_return': int},
    'strict_filter': {
        'endpoints': list, 'relation': str, 'unit': str, 'positive_only': bool,
        'allowed_validity': list, 'exclude_potential_duplicates': bool,
    },
    'e01_design': {'evidence_id': str, 'comparison_design': str},
    'identity_scope': {'incb_pubchem': list, 'chembl': list, 'external_partner': str},
}


def composition_manifest(root):
    """Bind the new wrapper and the imported composer independently."""
    def sha(relative):
        return hashlib.sha256((root / relative).read_bytes()).hexdigest()

    return {
        'fresh_composition_script_sha256': sha(COMPOSER_PATH),
        'fresh_composition_dependency_sha256': {CORE_PATH: sha(CORE_PATH)},
    }


def composition_matches(root, generation):
    return all(generation.get(key) == expected for key, expected in composition_manifest(root).items())


def checked_facts(supplied, verified):
    """Reject incorrect claims before adding the verified values to visible slots."""
    for values in (supplied, verified):
        if not isinstance(values, dict) or values.keys() != FACT_FIELDS.keys():
            raise ValueError('Schema 5 facts require exactly ot_ids, strict_filter, e01_design and identity_scope.')
        for group, fields in FACT_FIELDS.items():
            record = values[group]
            if not isinstance(record, dict) or record.keys() != fields.keys():
                raise ValueError(f'Schema 5 facts.{group} requires the complete field set.')
            for key, expected_type in fields.items():
                value = record[key]
                if type(value) is not expected_type:
                    raise ValueError(f'Schema 5 facts.{group}.{key} has an incorrect type.')
                if expected_type is list and (any(type(item) is not str for item in value)
                                              or len(value) != len(set(value))):
                    raise ValueError(f'Schema 5 facts.{group}.{key} requires distinct strings.')
    for group, fields in FACT_FIELDS.items():
        for key, expected_type in fields.items():
            value, expected = supplied[group][key], verified[group][key]
            equal = set(value) == set(expected) if expected_type is list else value == expected
            if not equal:
                raise ValueError(f'Schema 5 facts.{group}.{key} differs from the verified evidence.')
    return verified


def omit_redundant_ot_measure(content, queried):
    """Leave the rendered query counts to the dedicated stable-ID field."""
    sections = content.get('sections')
    if not isinstance(sections, list) or len(sections) != 6 or not isinstance(sections[1], dict):
        return
    table = sections[1].get('table')
    if not isinstance(table, dict) or not isinstance(table.get('rows'), list):
        return
    for row in table['rows']:
        if not isinstance(row, dict) or row.get('source') != 'Open Targets':
            continue
        measures = row.get('measures')
        if not isinstance(measures, list):
            continue
        redundant = [
            index for index, measure in enumerate(measures)
            if isinstance(measure, dict) and measure.keys() == {'count', 'unit'}
            and type(measure['count']) is int and measure['count'] == queried
            and measure['unit'] == 'queried Ensembl IDs'
        ]
        if len(redundant) == 1:
            measures.pop(redundant[0])


def compose(content, digest):
    if not isinstance(content, dict) or type(content.get('schema_version')) is not int \
            or content['schema_version'] != FRESH_SCHEMA_VERSION:
        raise ValueError(f'New Solar content must specify schema_version {FRESH_SCHEMA_VERSION}.')
    facts = checked_facts(content.get('facts'), digest.get('report_facts'))
    registry = {entry['id']: entry for entry in digest['citation_registry']}
    core_content = deepcopy(content)
    core_content.pop('facts')
    core_content['schema_version'] = 4
    omit_redundant_ot_measure(core_content, facts['ot_ids']['queried'])
    doc = compose_core(core_content, registry)
    doc['schema_version'] = FRESH_SCHEMA_VERSION
    sections = doc['sections']

    def first_block(section, kind):
        block = next((block for block in sections[section - 1]['blocks'] if block['type'] == kind), None)
        if block is None:
            raise ValueError(f'Schema 5 requires a {kind} in Section {section} to display verified facts.')
        return block

    ot = facts['ot_ids']
    ot_row = next(row for row in first_block(2, 'table')['rows'] if row[0] == 'Open Targets')
    ot_row[1] += (f". Stable-ID query: {ot['queried']} queried Ensembl IDs, "
                  f"{ot['matched']} matched, {ot['no_return']} with no returned association.")

    policy = facts['strict_filter']
    endpoints = '/'.join(policy['endpoints'])
    validity = ' or '.join('blank' if not flag else f'"{flag}"' for flag in policy['allowed_validity'])
    positive = 'positive ' if policy['positive_only'] else ''
    duplicates = ' Potential duplicates excluded.' if policy['exclude_potential_duplicates'] else ''
    first_block(3, 'figure')['caption'] += (
        f" Strict eligibility: human-target binding/functional {endpoints} records, relation "
        f"'{policy['relation']}', {positive}values in {policy['unit']}, and {validity} validity status."
        f"{duplicates}"
    )

    design = facts['e01_design']
    e01 = next(row for row in first_block(4, 'table')['rows']
               if row[0].startswith(design['evidence_id'] + ';'))
    checked_comparison = ' '.join(design['comparison_design'].casefold().rstrip('.!?').split())
    written_clauses = {' '.join(part.split()) for part in re.split(r'[.!?;:]', e01[1].casefold())}
    if checked_comparison not in written_clauses:
        separator = ' ' if e01[1].endswith(('.', '?', '!')) else '. '
        e01[1] += separator + design['comparison_design']

    scope = facts['identity_scope']
    anchors, chembl = ', '.join(scope['incb_pubchem']), ', '.join(scope['chembl'])
    synthesis = first_block(6, 'paragraph')
    synthesis['text'] = (
        f"Identity correspondence. INCB–PubChem: {anchors}. ChEMBL: {chembl} "
        f"({scope['external_partner']} is the external partner). " + synthesis['text']
    )
    return doc
