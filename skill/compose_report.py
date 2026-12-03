"""Place new Solar-authored content in a fixed layout and resolve citation IDs.

No narrative or empirical table cells are supplied by this module. The input is
one new model response, never a previous report or a patch to one.
"""
import re

FIGURES_BY_SECTION = {
    2: ['experiment/visualization_v2/output/08_evidence_lineage.png'],
    3: ['experiment/visualization_v2/output/07_data_selection_sensitivity.png'],
    4: ['experiment/figures/02_clinical_context.png'],
    5: ['experiment/figures/04_psychiatric_evidence.png',
        'experiment/figures/06_pgx_gap.png'],
}
TABLE_SECTIONS = (1, 2, 4)


def compose(content, registry):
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
        for paragraph in paragraphs:
            blocks.append({'type': 'paragraph', 'text': text(paragraph.get('text'))+citations(paragraph)})
        table = section.get('table')
        if number in TABLE_SECTIONS:
            if not isinstance(table, dict):
                raise ValueError(f'Section {number} requires its new Solar-authored table.')
            columns, rows = table.get('columns'), table.get('rows')
            if not isinstance(columns, list) or not 1 <= len(columns) <= 6 or not isinstance(rows, list) or not rows:
                raise ValueError('Invalid new table dimensions.')
            columns = [text(cell) for cell in columns]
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
