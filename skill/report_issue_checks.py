"""Collect the known schema-9 source-scope and duplication issues in raw manuscript fields."""

import re

QUOTED_TEXT = re.compile(r'"[^"\r\n]*"|“[^”\r\n]*”|‘[^’\r\n]*’')
CLAUSE_BREAK = re.compile(
    r'[!?;\n]|\.(?=\s|$)|(?:,\s*|\s+)\b(?:but|whereas|while)\s+|'
    r',\s*(?:however|nevertheless|instead)\s*,?\s*', re.IGNORECASE,
)
DENIAL = re.compile(
    r'\b(?:not|never|incorrect(?:ly)?|misleading|would be wrong)\b[^;:]{0,75}$|'
    r'\b(?:unclear|unknown|unresolved|cannot (?:establish|determine))\s+(?:whether|if)\b[^;:]{0,75}$',
    re.IGNORECASE,
)
INVALID_COMPOUND_OUTCOME = re.compile(
    r'\b(?:activity[- ]?)?record\s+counts?\s+(?:both\s+)?'
    r'(?:measures?|quantif(?:y|ies)|captures?|represents?)\s+(?:the\s+)?'
    r'(?:(?:screening\s+)?coverage\s+and\s+)?(?:source[- ]dependence|source[- ]exclusion\s+(?:effects?|outcomes?))\b'
    r'(?!\s+(?:is|are|was|were|has|had|can|could|will|would)\b)',
    re.IGNORECASE,
)
NUMERIC_PAIR = re.compile(
    r'(?<![\d.])(?P<before>\d+(?:\.\d+)?|\.\d+)\s*'
    r'(?:mL/min/kg|hours?|hrs?|h)?\s*(?:to|vs\.?|versus|compared\s+with|[→–]|->)\s*'
    r'(?P<after>\d+(?:\.\d+)?|\.\d+)(?![\d.])', re.IGNORECASE,
)
MEASURES = {'M01': r'\bclearance\b', 'M02': r'\bhalf[- –]life\b'}
FIGURE3_PATH = 'experiment/figures/02_clinical_context.png'
FIGURE5_PATH = 'experiment/figures/06_pgx_gap.png'
RATIOS_FROM_MULTIPLE_STUDIES = re.compile(
    r'\bratios?\s+(?:(?:are|were)\s+)?'
    r'(?:(?:calculated|derived|obtained|reported|came|come)\s+)?from\s+'
    r'(?:(?:two|2|multiple|different|separate)\s+){1,2}studies\b|'
    r'\b(?:one|a)\s+ratio\s+(?:(?:was|came|comes|is)\s+)?from\s+each\s+study\b', re.IGNORECASE,
)
QUALITATIVE_SOURCE_GIVEN_RATIOS = re.compile(
    r'\bE03\s+(?:suppl(?:y|ies|ied)|provid(?:es?|ed)|reports?|reported|yields?|yielded)\s+'
    r'(?:(?:the|a|an|one)\s+)?(?:(?:plotted|numerical|numeric|mean|calculated)\s+)*ratios?\b', re.IGNORECASE,
)
ALPRAZOLAM_ENDPOINTS_SEPARATED = re.compile(
    r'\balprazolam\s+(?:shows?\s+)?(?:observed\s+)?(?:PK|pharmacokinetic)\s+'
    r'(?:changes?\s+)?and\s+(?:observed\s+)?psychomotor\s+'
    r'(?:(?:performance|changes?|results?|outcomes?)\s+)?'
    r'(?:(?:come|came|are|were)\s+)?from\s+(?:different|separate)\s+studies\b', re.IGNORECASE,
)
GENOTYPE_SOURCE_GIVEN_PSYCHOMOTOR = re.compile(
    r'\bE16\s+(?:suppl(?:y|ies|ied)|provid(?:es?|ed)|reports?|reported|measures?|measured)\s+'
    r'(?:(?:the|a|an)\s+)?psychomotor\s+(?:findings?|results?|outcomes?|performance)\b', re.IGNORECASE,
)
DENIED_RATIO_COMPARISON = re.compile(
    r'\bno\s+$|\bcannot\s+(?:compare|pool|combine)\s+$|'
    r'\b(?:does|do|did)\s+not\s+(?:compare|pool|combine)\s+$', re.IGNORECASE,
)
ABSTRACT_PRESENTATION_LEAK = re.compile(
    r'\b(?:existing|published|reported)\s+(?:pharmacokinetic|PK)\s+findings\s+'
    r'are\s+not\s+presented\s+as\s+new\s+discoveries\b', re.IGNORECASE,
)


def affirmative_matches(pattern, value):
    for clause in CLAUSE_BREAK.split(QUOTED_TEXT.sub(' ', value)):
        for match in pattern.finditer(clause):
            if not DENIAL.search(clause[:match.start()]):
                yield clause, match


def manuscript_fields(value, path=''):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from manuscript_fields(item, f'{path}[{index}]')
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from manuscript_fields(item, f'{path}.{key}' if path else key)


def record_issue(path, message):
    return {'phase': 'claim', 'kind': 'ValueError', 'path': path, 'message': message}


def denominator_pattern(digest):
    counts = digest.get('analysis_scope_facts', {}).get('strict_assay_eligibility', {}).get('input_population', {})
    eligible, screened = (counts.get(key) for key in ('strict_eligible_records', 'human_target_activity_records'))
    if type(eligible) is not int or type(screened) is not int or not 0 < eligible < screened:
        return None
    pattern = re.compile(
        rf'\b{eligible}\s*(?:of\s+(?:the\s+)?|/\s*){screened}\s+'
        r'(?:(?:strict|quantitative)[-\s]+)?eligible\s+(?:(?:ChEMBL|activity|assay)\s+){0,2}records\b',
        re.IGNORECASE,
    )
    return pattern, eligible, screened


def duplicated_endpoints(text, digest):
    measurements = digest.get('tables', {}).get('clinical_measurements', [])
    e01 = {row['measure_id']: row for row in measurements
           if row.get('evidence_id') == 'E01' and row.get('measure_id') in MEASURES}
    for measure_id, endpoint in MEASURES.items():
        if measure_id not in e01:
            continue
        measure = e01[measure_id]
        # Numeric equality covers harmless decimal formatting without matching extra endpoints.
        pair = {float(measure['baseline']), float(measure['coadministration'])}
        if any(re.search(endpoint, clause, re.IGNORECASE)
               and {float(match['before']), float(match['after'])} == pair
               for clause, match in affirmative_matches(NUMERIC_PAIR, text)):
            yield measure['endpoint']


def authored_caption(content, section_index, figure_index):
    sections = content.get('sections')
    if not isinstance(sections, list) or len(sections) <= section_index:
        return None
    section = sections[section_index]
    figures = section.get('figures') if isinstance(section, dict) else None
    if not isinstance(figures, list) or len(figures) <= figure_index:
        return None
    item = figures[figure_index]
    value = item.get('caption') if isinstance(item, dict) else None
    return value if isinstance(value, str) else None


def figure_source_issues(content, digest):
    """Match demonstrated contradictions only where the verified source map supports the correction."""
    ownership = digest.get('figure_endpoint_ownership', {})
    numeric = ownership.get(FIGURE3_PATH, {})
    ratios = numeric.get('ratio_endpoints', [])
    caption = authored_caption(content, 3, 0)
    if (caption and len(ratios) == 2
            and {item.get('evidence_id') for item in ratios} == {'E01'}
            and len({item.get('study_id') for item in ratios}) == 1
            and numeric.get('qualitative_comparator', {}).get('evidence_id') == 'E03'
            and any(any(not DENIED_RATIO_COMPARISON.search(clause[:match.start()])
                        for clause, match in affirmative_matches(pattern, caption)) for pattern in
                    (RATIOS_FROM_MULTIPLE_STUDIES, QUALITATIVE_SOURCE_GIVEN_RATIOS))):
        yield record_issue('sections[3].figures[0].caption',
                           'Both plotted ratios are calculated from E01 reported means in one study. '
                           'E03 supplies the separate qualitative panel, not a plotted ratio.')
    endpoints = ownership.get(FIGURE5_PATH, {}).get('endpoints', {})
    caption = authored_caption(content, 4, 1)
    if (caption and endpoints.get('psychomotor') == ['E17']
            and 'E17' in endpoints.get('pair_pk', [])
            and endpoints.get('genotype_pk_variability') == ['E16']
            and any(any(affirmative_matches(pattern, caption)) for pattern in
                    (ALPRAZOLAM_ENDPOINTS_SEPARATED, GENOTYPE_SOURCE_GIVEN_PSYCHOMOTOR))):
        yield record_issue('sections[4].figures[1].caption',
                           'E17 reports PK and psychomotor findings in the same study. '
                           'E16 separately reports PK and genotype-related concentration variability; '
                           'both E16 and E17 contribute PK evidence.')


def collect_report_issues(content, digest):
    """Report each recognized issue at its authored field without altering the response."""
    if not isinstance(content, dict) or content.get('schema_version') != 9:
        return []
    issues = []
    abstract = content.get('abstract')
    if isinstance(abstract, str) and ABSTRACT_PRESENTATION_LEAK.search(abstract):
        issues.append(record_issue('abstract', 'State the published observation and the project result '
                                   'directly; this sentence describes how the manuscript presents findings.'))
    issues.extend(figure_source_issues(content, digest))
    denominator = denominator_pattern(digest)
    if denominator:
        pattern, eligible, screened = denominator
        for path, value in manuscript_fields(content):
            if any(affirmative_matches(pattern, value)):
                issues.append(record_issue(path, f'The {screened} are screened activity records; '
                                                 f'{eligible} pass strict quantitative eligibility.'))
    sections = content.get('sections')
    if isinstance(sections, list) and len(sections) > 3:
        figure_section = sections[2] if isinstance(sections[2], dict) else {}
        figures = figure_section.get('figures')
        if isinstance(figures, list) and figures and isinstance(figures[0], dict):
            caption = figures[0].get('caption')
            if isinstance(caption, str) and any(affirmative_matches(INVALID_COMPOUND_OUTCOME, caption)):
                issues.append(record_issue('sections[2].figures[0].caption',
                                           'The source-exclusion outcome counts shared screened target IDs per drug pair. '
                                           'Activity record counts describe the filter or input coverage.'))
        clinical_section = sections[3] if isinstance(sections[3], dict) else {}
        table = clinical_section.get('table')
        rows = table.get('rows') if isinstance(table, dict) else None
        if isinstance(rows, list):
            for index, row in enumerate(rows):
                if isinstance(row, dict) and row.get('evidence_id') == 'E01' and isinstance(row.get('observed_finding'), str):
                    duplicates = list(duplicated_endpoints(row['observed_finding'], digest))
                    if duplicates:
                        issues.append(record_issue(f'sections[3].table.rows[{index}].observed_finding',
                                                   'The verified measurement fields already give the numerical pairs for '
                                                   + ' and '.join(duplicates) + '. Preserve distinct observations in this cell.'))
    return sorted(issues, key=lambda issue: issue['path'])
