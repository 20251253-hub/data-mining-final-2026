"""Place new Solar-authored content in a fixed layout and resolve citation IDs.

Solar supplies the narrative and Table 3 measurements. This module checks the
measurements and adds verified source metadata and layout. The input is one
model response, never a patch to a previous report.
"""
import csv
from decimal import Decimal
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FRESH_SCHEMA_VERSION = 4

FIGURES_BY_SECTION = {
    2: ['experiment/visualization_v2/output/08_evidence_lineage.png'],
    3: ['experiment/visualization_v2/output/07_data_selection_sensitivity.png'],
    4: ['experiment/figures/02_clinical_context.png'],
    5: ['experiment/figures/04_psychiatric_evidence.png',
        'experiment/figures/06_pgx_gap.png'],
}
TABLE_SECTIONS = (1, 2, 4)
CLINICAL_EVIDENCE_IDS = {'E01', 'E03', 'E16', 'E17'}
CLINICAL_TABLE_COLUMNS = ('Study/source', 'Population and observed comparison',
                          'Observed finding', 'Interpretation limit')
CLINICAL_REVIEW_SCOPES = {'abstract_checked': 'abstract checked',
                          'full_label_section_checked': 'label section checked'}
DESIGN_FIELDS = {
    'status': 'untested observational design',
    'population': 'psychiatric outpatients',
    'index_event': 'new clinically recorded fluvoxamine prescription',
    'group_a': 'existing diazepam users',
    'group_b': 'existing lorazepam users',
    'outcome': 'standardized psychomotor performance',
    'window_days': 14,
    'greater_deterioration_in': 'group_a',
}
DESIGN_NOTE_FIELDS = ('data_status', 'adjustment', 'interpretation')
DESIGN_NOTES_MAX_WORDS = 85


def content_schema_version(content):
    if not isinstance(content, dict):
        raise ValueError('Solar content must be a JSON object.')
    version = content.get('schema_version', 1)
    if type(version) is not int or not 1 <= version <= FRESH_SCHEMA_VERSION:
        raise ValueError('Unsupported Solar content schema_version.')
    return version


def read_rows(relative_path):
    with (ROOT / relative_path).open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))


def classroom_list_counts():
    records = read_rows('data/processed/incb_records.csv')
    counts = {name: sum(row['source_sheet'].startswith(name + ' List') for row in records)
              for name in ('Yellow', 'Green')}
    if sum(counts.values()) != len(records) or not all(counts.values()):
        raise ValueError('Unexpected classroom crosswalk sheet scope.')
    return counts


def validate_list_note(note, counts):
    pairs = re.findall(r'\b(Yellow|Green)\s+List\s*:\s*(\d+)\s+rows\b', note, re.IGNORECASE)
    actual = sorted((name.title(), int(count)) for name, count in pairs)
    if actual != sorted(counts.items()):
        raise ValueError('Table 1 note must give the verified Yellow List and Green List row counts once each.')


def source_measures(counts):
    coverage = {row['source']: int(row['records'])
                for row in read_rows('experiment/results/tables/source_coverage.csv')}
    pathways = {row['pathway_id'] for row in read_rows('data/processed/public_reactome.csv')}
    guidelines = sum(bool({'Guideline', 'Practice Guideline'}.intersection(row['publication_types'].split(';')))
                     for row in read_rows('data/processed/literature_metadata.csv'))
    labels = {row['source_url'] for row in read_rows('data/curated/clinical_evidence.csv')
              if row['source_url'].startswith('https://dailymed.nlm.nih.gov/')}
    return {
        'Classroom crosswalk': [(sum(counts.values()), 'list rows')],
        'PubChem': [(coverage['PubChem'], 'chemical forms')],
        'ChEMBL': [(coverage['ChEMBL'], 'human-target binding and functional records')],
        'UniProt': [(coverage['UniProt'], 'reviewed human proteins')],
        'Reactome': [(coverage['Reactome'], 'membership rows'), (len(pathways), 'distinct pathways')],
        'Open Targets': [(coverage['Open Targets'], 'OCD evidence records')],
        'ClinPGx': [(coverage['ClinPGx'], 'drug-gene annotations')],
        'CPIC': [(coverage['CPIC'], 'drug-gene pair records')],
        'PubMed': [(coverage['PubMed'], 'publication metadata records'), (guidelines, 'guidelines')],
        'DailyMed': [(coverage['DailyMed'], 'curated evidence records'), (len(labels), 'product label')],
    }


def compose_design(design):
    if not isinstance(design, dict) or design.keys() != DESIGN_FIELDS.keys():
        raise ValueError('Section 6 requires exactly the structured follow-up design fields.')
    for key, expected in DESIGN_FIELDS.items():
        value = design[key]
        if type(value) is not type(expected) or value != expected:
            raise ValueError(f'Section 6 design field {key} differs from the planned hypothesis.')
    # The values are from the validated Solar response. The labels keep the
    # shared index and the direction attached to the right groups on the page.
    return (
        f"Follow-up: {design['status']}. Population: {design['population']}. "
        f"Groups: A, {design['group_a']}; B, {design['group_b']}. "
        f"Index event in both groups: {design['index_event']}. "
        f"Outcome: {design['outcome']}. Follow-up window: first {design['window_days']} days after the index event. "
        f"Predicted greater deterioration: {design[design['greater_deterioration_in']]}."
    )


def checked_measurement_text(measurements, expected):
    if not isinstance(measurements, list) or len(measurements) != len(expected):
        raise ValueError('Table 3 requires one measurement per frozen measure_id for that study.')
    fields = {'measure_id', 'endpoint', 'before', 'after', 'unit', 'p'}
    source_fields = {'endpoint': 'endpoint', 'before': 'baseline', 'after': 'coadministration',
                     'unit': 'units', 'p': 'published_p'}
    seen = set()
    rendered = []
    for measure in measurements:
        if not isinstance(measure, dict) or measure.keys() != fields or any(
                not isinstance(value, str) for value in measure.values()):
            raise ValueError('Table 3 measurement fields must have the specified keys and string values.')
        measure_id = measure['measure_id']
        if measure_id not in expected or measure_id in seen:
            raise ValueError(f'Table 3 unexpected or duplicate measure_id: {measure_id}.')
        seen.add(measure_id)
        source = expected[measure_id]
        for key, source_key in source_fields.items():
            value = measure[key]
            expected_value = source[source_key]
            if key in ('before', 'after'):
                matches = bool(re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value)) and \
                          Decimal(value) == Decimal(expected_value)
            else:
                matches = value == expected_value
            if not matches:
                raise ValueError(f'Table 3 measurement {measure_id} field {key} differs from the frozen source.')
        rendered.append(f"{measure['endpoint']}: {measure['before']} → {measure['after']} "
                        f"{measure['unit']} ({measure['p']})")
    return rendered


def compose(content, registry):
    version = content_schema_version(content)
    structured = version >= 2
    list_counts = classroom_list_counts() if structured else None
    used = set()

    def inline_ids(value):
        ids = set()
        for group in re.findall(r'\[([^\]]*)\]', value):
            if not re.fullmatch(r'\d+(?:\s*[,;]\s*\d+)*', group):
                raise ValueError('Undefined or malformed inline citation label.')
            ids.update(re.findall(r'\d+', group))
        if '[' in re.sub(r'\[[^\]]*\]', '', value) or ']' in re.sub(r'\[[^\]]*\]', '', value):
            raise ValueError('Unbalanced inline citation brackets.')
        if ids - registry.keys():
            raise ValueError('Inline citation ID is absent from the registry.')
        return ids

    def text(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError('Solar must supply each nonempty narrative string.')
        if '\n' in value:
            raise ValueError('Use plain single-line text.')
        used.update(inline_ids(value))
        return value.strip()

    def citations(item):
        ids = item.get('citation_ids')
        if not isinstance(ids, list) or any(not isinstance(i, str) or i not in registry for i in ids):
            raise ValueError('Every content item needs citation_ids from the supplied registry.')
        if len(ids) != len(set(ids)):
            raise ValueError('Duplicate citation IDs in one content item.')
        used.update(ids)
        # Existing valid inline source references are already Solar-authored.
        # Preserve their location, including study-specific table cells.
        existing = set()
        for key in ('text', 'caption', 'note'):
            if isinstance(item.get(key), str):
                existing.update(inline_ids(item[key]))
        for row in item.get('rows', []):
            for cell in row:
                if isinstance(cell, str):
                    existing.update(inline_ids(cell))
        missing = [i for i in ids if i not in existing]
        return ' ['+', '.join(missing)+']' if missing else ''

    def numbered(value, label, number):
        value = text(value)
        match = re.match(r'^'+label+r' (\d+)\.\s*', value)
        if match:
            if int(match[1]) != number:
                raise ValueError(f'Incorrect {label} number in Solar caption.')
            value = text(value[match.end():])
        return f'{label} {number}. '+value

    def source_rows(rows):
        expected = source_measures(list_counts)
        if len(rows) != len(expected):
            raise ValueError('Table 2 requires one structured row for each source.')
        seen = set()
        result = []
        for row in rows:
            if not isinstance(row, dict) or row.keys() != {'source', 'measures', 'connection', 'citation_ids'}:
                raise ValueError('Table 2 requires source, measures, connection and citation_ids in every row.')
            source = text(row['source'])
            if source not in expected or source in seen:
                raise ValueError('Table 2 source is unknown or duplicated: ' + source)
            seen.add(source)
            measures = row['measures']
            if not isinstance(measures, list) or any(
                    not isinstance(m, dict) or m.keys() != {'count', 'unit'}
                    or type(m['count']) is not int or not isinstance(m['unit'], str) for m in measures):
                raise ValueError(f'Table 2 {source} measures require integer counts and exact units.')
            values = [(m['count'], m['unit']) for m in measures]
            if values != expected[source]:
                raise ValueError(f'Table 2 {source} counts or units differ from the frozen extract.')
            connection = text(row['connection'])
            counts_cell = '; '.join(f'{count} {unit}' for count, unit in values)
            result.append([source, counts_cell, connection + citations({**row, 'text': connection})])
        return result

    def clinical_rows(rows):
        evidence = {row['evidence_id']: row for row in read_rows('data/curated/clinical_evidence.csv')
                    if row['evidence_id'] in CLINICAL_EVIDENCE_IDS}
        if set(evidence) != CLINICAL_EVIDENCE_IDS:
            raise ValueError('Table 3 source rows are missing or inconsistent.')
        measurements = {row['measure_id']: row for row in read_rows('data/curated/clinical_measurements.csv')
                        if row['evidence_id'] == 'E01' and row['study_id'] == evidence['E01']['independence_group']}
        if set(measurements) != {'M01', 'M02'}:
            raise ValueError('Table 3 measurement source rows are missing or inconsistent.')
        if len(rows) != len(evidence):
            raise ValueError('Table 3 requires exactly E01, E03, E17 and E16.')
        fields = {'evidence_id', 'citation_id', 'review_scope', 'source_locator', 'population',
                  'observed_finding', 'interpretation_limit', 'measurements'}
        seen = set()
        result = []
        for row in rows:
            if not isinstance(row, dict) or row.keys() != fields:
                raise ValueError('Table 3 requires exactly the structured clinical row fields.')
            evidence_id = row['evidence_id']
            if not isinstance(evidence_id, str) or evidence_id not in evidence or evidence_id in seen:
                raise ValueError('Table 3 evidence_id is unknown or duplicated.')
            source = evidence[evidence_id]
            seen.add(evidence_id)
            for key in ('review_scope', 'source_locator'):
                if row[key] != source[key]:
                    raise ValueError(f'Table 3 {evidence_id} {key} differs from the frozen source.')
            citation_id = row['citation_id']
            citation = registry.get(citation_id) if isinstance(citation_id, str) else None
            if not citation or citation.get('url') != source['source_url']:
                raise ValueError(f'Table 3 {evidence_id} citation_id does not match its source.')
            scope = CLINICAL_REVIEW_SCOPES.get(row['review_scope'])
            if scope is None:
                raise ValueError(f'Table 3 {evidence_id} has an unsupported review_scope.')
            origin = f"PMID {source['pmid']}" if source['pmid'] else 'DailyMed fluvoxamine label'
            provenance = f'{evidence_id}; {origin}; {scope}'
            # Abstract locators repeat the study design; show the check scope and PMID.
            # The full validated locator remains in the unchanged model response.
            if row['review_scope'] == 'full_label_section_checked':
                provenance += f"; {row['source_locator']}"
            provenance += citations({'citation_ids': [citation_id]})
            values = checked_measurement_text(row['measurements'], measurements if evidence_id == 'E01' else {})
            finding = text(row['observed_finding'])
            if values:
                finding = '; '.join(values) + '. ' + finding
            result.append([provenance, text(row['population']), finding, text(row['interpretation_limit'])])
        return result

    def design_notes_text(notes):
        if not isinstance(notes, dict) or notes.keys() != set(DESIGN_NOTE_FIELDS):
            raise ValueError('Section 6 design_notes requires data_status, adjustment and interpretation.')
        values = [text(notes[field]) for field in DESIGN_NOTE_FIELDS]
        if any('\r' in value or value[-1] not in '.?!' for value in values):
            raise ValueError('Section 6 design_notes entries must be single-line sentences.')
        combined = ' '.join(values)
        if len(combined.split()) > DESIGN_NOTES_MAX_WORDS:
            raise ValueError(f'Section 6 design_notes must use at most {DESIGN_NOTES_MAX_WORDS} words.')
        return combined

    sections = content.get('sections')
    if not isinstance(sections, list) or len(sections) != 6:
        raise ValueError('Solar content requires exactly six sections.')
    doc = {
        'title': text(content.get('title')),
        'abstract_heading': text(content.get('abstract_heading')),
        'abstract': text(content.get('abstract')),
        'sections': [],
        'references_heading': text(content.get('references_heading')),
    }
    if structured:
        doc['schema_version'] = version
    table_number = figure_number = 0
    for number, section in enumerate(sections, 1):
        heading = text(section.get('heading'))
        prefix = re.match(r'^(\d+)\.\s*', heading)
        if prefix:
            if int(prefix[1]) != number:
                raise ValueError('Incorrect Solar section number.')
            heading = text(heading[prefix.end():])
        blocks = []
        paragraphs = section.get('paragraphs')
        if not isinstance(paragraphs, list) or not 1 <= len(paragraphs) <= 3:
            raise ValueError('Each section requires one to three paragraphs.')
        design = None
        notes = None
        if structured:
            if number == 6:
                if version >= 3:
                    if len(paragraphs) != 2:
                        raise ValueError('Section 6 requires exactly two paragraphs: synthesis and reproducibility.')
                    notes = design_notes_text(section.get('design_notes'))
                elif len(paragraphs) != 3:
                    raise ValueError('Section 6 requires synthesis, interpretation and reproducibility paragraphs.')
                design = compose_design(section.get('design'))
            elif 'design' in section:
                raise ValueError('The structured follow-up design belongs in section 6.')
            elif version >= 3 and 'design_notes' in section:
                raise ValueError('Structured design_notes belong in section 6.')
        for paragraph_index, paragraph in enumerate(paragraphs):
            if design is not None and paragraph_index == 1:
                blocks.append({'type': 'paragraph', 'text': design})
                if notes is not None:
                    blocks.append({'type': 'paragraph', 'text': notes})
            blocks.append({'type': 'paragraph', 'text': text(paragraph.get('text'))+citations(paragraph)})
        table = section.get('table')
        if number in TABLE_SECTIONS:
            if not isinstance(table, dict):
                raise ValueError(f'Section {number} requires its new Solar-authored table.')
            columns, rows = table.get('columns'), table.get('rows')
            if not isinstance(columns, list) or not 1 <= len(columns) <= 6 or not isinstance(rows, list) or not rows:
                raise ValueError('Invalid new table dimensions.')
            columns = [text(cell) for cell in columns]
            if structured and number == 2:
                if len(columns) != 3:
                    raise ValueError('Table 2 requires source, extracted information and connection/use columns.')
                rows = source_rows(rows)
                table = {**table, 'rows': rows}
            if version >= 4 and number == 4:
                if tuple(columns) != CLINICAL_TABLE_COLUMNS:
                    raise ValueError('Table 3 requires the supplied clinical columns in their exact order.')
                rows = clinical_rows(rows)
                table = {**table, 'rows': rows}
            for row in rows:
                if not isinstance(row, list) or len(row) != len(columns):
                    raise ValueError('Table cell counts do not match columns.')
                for cell in row:
                    text(cell)
            table_number += 1
            block = {'type': 'table',
                     'caption': numbered(table.get('caption'), 'Table', table_number)+citations(table),
                     'columns': columns, 'rows': rows}
            if table.get('note'):
                block['note'] = text(table['note'])
            if structured and number == 1:
                validate_list_note(block.get('note', ''), list_counts)
            blocks.append(block)
        elif table is not None:
            raise ValueError(f'Unexpected table in section {number}.')
        figures = section.get('figures')
        paths = FIGURES_BY_SECTION.get(number, [])
        if not isinstance(figures, list) or len(figures) != len(paths):
            raise ValueError(f'Section {number} requires exactly {len(paths)} figure captions.')
        for figure, path in zip(figures, paths):
            figure_number += 1
            caption = text(figure.get('caption'))
            blocks.append({'type': 'figure', 'path': path,
                           'caption': numbered(caption, 'Figure', figure_number)+citations(figure)})
        doc['sections'].append({'heading': f'{number}. '+heading, 'blocks': blocks})
    if len(used) < 8:
        raise ValueError('Fewer than eight distinct source citations were supplied.')
    doc['references'] = [{key: registry[i][key] for key in ('id', 'text', 'url')}
                         for i in sorted(used, key=int)]
    return doc
