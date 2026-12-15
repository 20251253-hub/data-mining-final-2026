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
ASSERTION_TRANSITION = re.compile(r'(?:,\s*|\s+)\b(?:so|therefore|hence|consequently)\s+', re.I)
QUOTED_SINGLE_TEXT = re.compile(r"(?<!\w)'[^'\r\n]+'(?!\w)")
LOCAL_ASSERTION_DENIAL = re.compile(
    r"(?:\b(?:not|never|cannot|can't|incorrect|misleading|would be wrong|insufficient)\s+"
    r"(?:(?:be|sufficient\s+to|possible\s+to|appropriate\s+to|to)\s+)?"
    r'(?:show|establish|demonstrate|prove|report|state|say|claim|conclude|infer|mean|imply|assume|support)\b|'
    r'\bno\s+evidence\s+that\b)'
    r'(?:(?!\band\b)[^,:]){0,55}$', re.I,
)
PENDING_ASSERTION = re.compile(r'\bwhether\s+[^,:]{0,60}$', re.I)
UNCERTAIN_PREFIX = re.compile(r'\b(?:unknown|unclear|uncertain|unestablished)\s+whether\s+(?:the\s+)?$', re.I)
UNCERTAIN_PREDICATE = re.compile(r'^\s+(?:is|was|remains?)\s+(?:unknown|unclear|uncertain|unestablished)\b', re.I)
PARENT_PEAK = (r'\b(?:parent(?:[-– ]drug)?|diazepam)\s+(?:geometric[- ]mean\s+)?'
               r'(?:peak(?:\s+(?:plasma\s+)?concentration)?|C\s*max)\b')
PEAK_EQUALITY = re.compile(
    rf'{PARENT_PEAK}\s+(?:(?:was|were|is|remained|stayed)\s+)?'
    r'(?:unchanged|identical|equivalent|the\s+same|did\s+not\s+change|did\s+not\s+differ)\b'
    r'(?!\s+(?:significantly|statistically|detectably|by\s+a\s+statistically|at\s+a\s+statistically)\b)'
    rf'|\bno\s+(?:change|difference)\s+in\s+(?:the\s+)?{PARENT_PEAK}'
    rf'|{PARENT_PEAK}(?:\s+difference)?\s+(?:did\s+not\s+differ\s+(?:statistically\s+)?significantly|'
    r'(?:was|were)\s+(?:statistically\s+)?(?:non[-– ]?significant|not\s+(?:statistically\s+)?significant))'
    r',?\s+(?:and(?:\s+(?:therefore|thus|hence))?|so|therefore|hence|consequently)\s+'
    r'(?:it\s+)?(?:was|were|remained|is)\s+'
    r'(?:unchanged|identical|equivalent|the\s+same)\b', re.I,
)
SIGNIFICANCE_QUALIFIER = re.compile(r'^\s+that\s+(?:reached|met|attained)\s+statistical\s+significance\b', re.I)
CLASSROOM_CROSSWALK = r'\b(?:the\s+)?(?:classroom\s+)?(?:INCB(?:[-– ]PubChem)?\s+)?crosswalk\b'
EXTERNAL_PARTNER = r'(?:(?:external\s+)?fluvoxamine|(?:(?:one|an?|the)\s+)?external\s+(?:partner|drug))\b'
CROSSWALK_SUPPLIES_PARTNER = re.compile(
    rf'{CLASSROOM_CROSSWALK}\s+(?:(?:directly|also|itself)\s+)?'
    r'(?:supplied|provided|listed|contributed|included|contained|yielded|selected|identified|'
    r'supplies|provides|lists|contains|includes)\s+'
    rf'(?:(?:the\s+)?(?:six|6)\s+(?:(?:selected|INCB|classroom)\s+){{0,2}}'
    r'(?:anchors|substances|compounds)\s+(?:plus|and|along\s+with)\s+)?'
    rf'(?:{EXTERNAL_PARTNER}|(?:all\s+(?:seven|7)\b|(?:seven|7)\s+selected\s+(?:entities|compounds|substances|anchors)\b))'
    rf'|\bfluvoxamine\s+(?:was|is)\s+(?:selected|sourced|included|listed|identified)\s+(?:from|in|by)\s+{CLASSROOM_CROSSWALK}',
    re.I,
)
SEPARATE_PUBCHEM_PREDICATE = re.compile(
    r'^\s+(?:(?:was|were|is|are)\s+(?:identified|selected|retrieved|sourced|provided|verified)\s+'
    r'(?:separately\s+)?(?:in|from|by|through)|(?:came|comes)\s+(?:separately\s+)?from)\s+PubChem\b', re.I,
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
MANUSCRIPT_FOCUS = re.compile(
    r'\b(?:the|this)\s+(?:text|manuscript|paragraph|section)\s+'
    r'(?:(?:focuses?|concentrates?)\s+on\b|'
    r'(?:retains?|selects?|keeps?|presents?)\s+(?:(?:just|only)\s+)?(?:one|a\s+single)\s+'
    r'(?:channel\s+)?contrast\b)', re.IGNORECASE,
)
DATABASE_EXCLUSION = re.compile(
    r'\bsource[- ](?:group\s+)?exclusions?\s+(?:across|from|of)\s+'
    r'(?:all\s+)?(?:the\s+)?(?:nine|9)\s+(?:integrated\s+)?(?:sources|databases)\b|'
    r'\b(?:one\s+of\s+(?:the\s+)?(?:nine|9)|(?:whole|entire))\s+databases?\s+'
    r'(?:was|were|is|are)\s+(?:removed|excluded)\b|'
    r'\b(?:remove[ds]?|exclud(?:e[ds]?|ing)|removing)\s+(?:each|one)\s+(?:data\s+)?'
    r'(?:source|database)\s+(?:(?:in\s+turn|at\s+a\s+time)\s+)?(?:across|from)\s+(?:the\s+)?'
    r'(?:nine|9)\s+(?:integrated\s+)?(?:sources|databases)\b', re.I,
)
DATABASE_EXCLUSION_DENIAL = re.compile(
    r'\b(?:no|not|rather\s+than|(?:not|never)\s+(?:conduct|perform|run|apply|test|use)|'
    r'neither\s+(?:the\s+)?(?:methods?|results?)\s+nor\s+(?:the\s+)?(?:methods?|results?)\s+'
    r'(?:describe[ds]?|report(?:ed|s)?))\s+(?:the\s+)?$', re.I,
)
PEAK_CONCENTRATION = (r'(?:(?:parent(?:[- ]drug)?|diazepam)\s+)?'
                      r'(?:peak(?:\s+(?:plasma\s+)?concentration)?|C\s*max)')
REPORTED_PEAK_RATIO_TEST = re.compile(
    rf'\bgeometric[- ]mean\s+ratio\s+(?:of|for)\s+(?:the\s+)?{PEAK_CONCENTRATION}\b'
    r'\s+(?:(?:was|is)\s+)?(?:not\s+(?:statistically\s+)?significant|'
    r'(?:statistically\s+)?(?:non[- ]?)?significant)\b|'
    rf'\b(?:report(?:ed|s)|show(?:ed|s)|found|used)\s+(?:an?\s+)?'
    r'(?:(?:statistically\s+)?(?:non[- ]?)?significant\s+)?(?:between[- ]condition\s+)?'
    rf'test\s+of\s+(?:the\s+)?{PEAK_CONCENTRATION}\s+ratio\b', re.I,
)
PEAK_RATIO_METHOD_UNCERTAINTY = re.compile(
    r'\b(?:unclear|unknown|uncertain|unresolved)\s+whether\s+'
    r'(?:E01|the\s+(?:E01\s+)?(?:study|abstract))\s*$', re.I,
)
OTHER_STUDY = re.compile(
    r'\b(?:(?:another|different|separate) (?:original )?(?:study|trial|analysis)|'
    r'E(?:03|04|05|06|07|16|17)|(?:lorazepam|alprazolam)(?:[- ]drug)?)\b', re.I,
)
CONDITION_P_VALUE = re.compile(
    r'\bE01(?:\s+abstract\s+reports?)?\s+p[- ]values?\s+(?:for|concern|address|refer\s+to|test)\s+'
    r'(?:the\s+)?(?:between[- ]condition\s+differences?|condition\s+(?:differences?|comparisons?))\b'
    r'(?!\s+(?:in|for|of)\b)', re.I,
)
METABOLIC_CHANNEL_ONLY = re.compile(
    r'\b(?:the\s+)?metabolic\s+genes\b(?:(?!\b(?:whereas|but)\b)[^.;!?]){0,85}?'
    r'\b(?:appear|are|show|have)\s+only\s+(?:in\s+the\s+)?'
    r'(?:Europe\s*PMC(?:\s+channel)?|literature[- ]channel\s+scores)\b', re.I,
)
UNSUPPORTED_GENOTYPE_ABSENCE = re.compile(
    r'\bgenotyp\w+\b[^.;!?]{0,100}?\b(?:was|were|is|are)\s+(?:not|never)\s+'
    r'(?:co[- ]?)?(?:measured|tested|assessed)\b|'
    r'\b(?:E01|E03|E17|(?:the\s+)?(?:diazepam|lorazepam)[- /]fluvoxamine\s+study)\b'
    r'[^.;!?]{0,35}?\b(?:did\s+not|never)\s+(?:measure|test|assess|tested)\s+genotyp\w*\b|'
    r'\bNeither\s+E01\s+nor\s+E03\s+(?:measured|tested|assessed)\s+genotyp\w*\b',
    re.IGNORECASE,
)
GENOTYPE_PK_SEPARATED = re.compile(
    r'\balprazolam(?:[- /]fluvoxamine)?\s+(?:genotype\s+and\s+(?:PK|pharmacokinetic)|'
    r'(?:PK|pharmacokinetic)\s+and\s+genotype)\s+(?:data|observations?|measurements?)\s+'
    r'(?:(?:come|came|are|were)\s+)?from\s+(?:distinct|different|separate)\s+(?:samples?|cohorts?)\b', re.I,
)
FIGURE3_MEANS_REFERENCE = re.compile(
    r'\b(?:the\s+)?(?:E01\s+)?(?:quantitative|absolute|reported)\s+means'
    r'(?:\s+(?:for|from)\s+E01)?\s+(?:are|were)\s+'
    r'(?:(?:presented|shown|plotted|displayed)\s+)?in\s+[^.;!?]{0,70}\bFigure\s+3\b|'
    r'\bFigure\s+3\s+(?:shows?|plots?|displays?)\s+(?:the\s+)?'
    r'(?:quantitative|absolute|reported)\s+means\b', re.I,
)
PLOTTED_MEANS = re.compile(
    r'\b(?:confidence\s+intervals?|standard\s+deviations?|uncertainty)\b[^.;!?]{0,110}'
    r'\bplotted\s+means\b|\bplotted\s+means\b', re.I,
)
ANCHOR_FORM_COMPARISON = re.compile(
    r'\b(?:distinguish(?:es|ed)?|compar(?:e|es|ed)|separat(?:e|es|ed))\s+'
    r'(?:the\s+)?free[- ]base\s+and\s+salt\s+forms\s+for\s+'
    r'(?:the\s+)?(?:selected\s+)?INCB\s+(?:anchors|substances|compounds)\b', re.I,
)


def complete_sentences(value):
    # Split only terminal punctuation; decimal points and p-values remain intact.
    return [re.sub(r'\s+', ' ', part).strip().casefold()
            for part in re.split(r'(?<=[.!?])\s+(?=[A-Za-z])', value.strip())
            if part.rstrip().endswith(('.', '!', '?'))]


def reporting_scope_issues(content, digest):
    scopes = digest.get('genotype_reporting_scope', {})
    unknown = {key for key, row in scopes.items() if row.get('genotype_measured') == 'not_reported'
               and row.get('whole_study_genotype_measurement') == 'unknown'}
    if not {'E01', 'E03'}.issubset(unknown):
        return
    for path, value in manuscript_fields(content):
        # Keep a coordinated report-limit predicate from lending its study ID to a different subject.
        local_predicates = re.split(r',\s*(?:and|but)\s+|\band\s+(?=(?:the\s+)?E\d\d\b)', value, flags=re.I)
        matches = (pair for predicate in local_predicates
                   for pair in affirmative_matches(UNSUPPORTED_GENOTYPE_ABSENCE, predicate))
        for clause, match in matches:
            before, after = clause[:match.start()], clause[match.end():]
            project_subject = re.search(
                r'\b(?:this|our|the current)\s+secondary\s+analysis\s+of\s*$', before, re.I)
            project_predicate = re.match(
                r'\s+(?:in|by|for)\s+(?:this|our|the current)\s+secondary\s+analysis\b', after, re.I)
            if project_subject or project_predicate:
                continue
            explicit = any(re.search(rf'\b{key}\b', clause) for key in unknown)
            core = re.search(r'\b(?:either|both|two)\s+core\s+(?:combinations?|pairs?)\b|'
                             r'\b(?:diazepam|lorazepam)[- /]fluvoxamine\b', clause, re.I)
            if explicit or core:
                yield record_issue(path, 'The reviewed sources mark genotype measurement as not reported; '
                                   'this does not establish whole-study nonmeasurement. State the included '
                                   'abstract/label reporting limit or unknown status. E16 and E17 have distinct cohorts.')
                break


def repeated_opening_issues(content):
    abstract = content.get('abstract')
    sections = content.get('sections')
    if not isinstance(abstract, str) or not isinstance(sections, list) or not sections:
        return
    paragraphs = sections[0].get('paragraphs') if isinstance(sections[0], dict) else None
    if not isinstance(paragraphs, list) or not paragraphs or not isinstance(paragraphs[0], dict):
        return
    opening = paragraphs[0].get('text')
    if not isinstance(opening, str):
        return
    left, right = complete_sentences(abstract), complete_sentences(opening)
    for index in range(len(right) - 2):
        triplet = right[index:index + 3]
        if len(' '.join(triplet).split()) >= 35 and any(
                left[j:j + 3] == triplet for j in range(len(left) - 2)):
            yield record_issue('sections[0].paragraphs[0].text',
                               'Three consecutive complete sentences repeat the abstract verbatim. '
                               'Use the introduction for selection rationale and preserve the scientific facts and citations.')
            return


def clinical_role_citation_issues(content, digest):
    scopes = digest.get('genotype_reporting_scope', {})
    if not all(isinstance(scopes.get(key, {}).get('citation_id'), str)
               for key in ('E01', 'E03', 'E16', 'E17')):
        return
    sections = content.get('sections')
    if not isinstance(sections, list) or not sections or not isinstance(sections[0], dict):
        return
    paragraphs = sections[0].get('paragraphs')
    if not isinstance(paragraphs, list):
        return
    for index, paragraph in enumerate(paragraphs):
        if not isinstance(paragraph, dict) or not isinstance(paragraph.get('text'), str):
            continue
        value = paragraph['text']
        ids = set(paragraph.get('citation_ids', [])) if isinstance(paragraph.get('citation_ids'), list) else set()
        for group in re.findall(r'\[([\d,\s]+)\]', value):
            ids.update(re.findall(r'\d+', group))
        missing = set()
        # Examine each named case locally; a later drug's phenotype must not be assigned to the preceding case.
        for sentence in re.split(r'[;!?]|\.(?=\s|$)', value):
            anchors = list(re.finditer(r'\b(diazepam|lorazepam|alprazolam)\b', sentence, re.I))
            for position, anchor in enumerate(anchors):
                end = anchors[position + 1].start() if position + 1 < len(anchors) else len(sentence)
                case = sentence[anchor.start():end]
                prefix = sentence[max(0, anchor.start() - 35):anchor.start()]
                exact_pair = re.search(r'\bfluvoxamine\b', case[:65] + ' ' + prefix, re.I)
                if not exact_pair:
                    continue
                if position == 0:
                    case = sentence[:anchor.start()] + case
                drug = anchor[1].lower()
                evidence = re.search(r'\b(?:PK|pharmacokinetic|genotyp\w*|psychomotor|human|patient|'
                                     r'healthy[- ]volunteer\w*|healthy\s+men|outpatients?|same[- ]partner|clinical)\b', case, re.I)
                if not evidence:
                    continue
                required = []
                if drug == 'diazepam' and re.search(r'\b(?:PK|pharmacokinetic|human)\b', case, re.I):
                    required.append(('E01',))
                elif drug == 'lorazepam' and re.search(r'\b(?:PK|pharmacokinetic|comparison|comparator|cognit\w*)\b', case, re.I):
                    required.append(('E03',))
                elif drug == 'alprazolam':
                    positive_genotype = any(
                        not re.search(r'\b(?:without|no|not\s+report)\s*$', case[:m.start()], re.I)
                        and not re.match(r'(?:[- ]stratified\s+(?:outcomes?|results?)|\s+stratification)?\s*'
                                         r'(?:(?:was|were|is|are)\s+)?(?:not|never)\s+(?:reported|measured|available)',
                                         case[m.end():], re.I)
                        for m in re.finditer(r'\bgenotyp\w*\b', case, re.I))
                    if positive_genotype or re.search(r'\boutpatients?\b', case, re.I):
                        required.append(('E16',))
                    if re.search(r'\b(?:healthy[- ]volunteer\w*|healthy\s+men|psychomotor)\b', case, re.I):
                        required.append(('E17',))
                    if not required and re.search(r'\b(?:PK|pharmacokinetic)\b', case, re.I):
                        required.append(('E16', 'E17'))
                for alternatives in required:
                    citations = {scopes[key]['citation_id'] for key in alternatives}
                    if not citations.intersection(ids):
                        missing.add(' or '.join('[' + c + ']' for c in sorted(citations)))
        if missing:
            yield record_issue(f'sections[0].paragraphs[{index}].citation_ids',
                               'Clinical case-selection assertions need their supporting study in this paragraph: '
                               + ', '.join(sorted(missing)) + '. Identity citations do not establish clinical observations.')


def affirmative_matches(pattern, value):
    for clause in CLAUSE_BREAK.split(QUOTED_TEXT.sub(' ', value)):
        for match in pattern.finditer(clause):
            if not DENIAL.search(clause[:match.start()]):
                yield clause, match


def scoped_assertions(pattern, value):
    """Match an asserted result without borrowing a denial from another predicate."""
    unquoted = QUOTED_SINGLE_TEXT.sub(' ', QUOTED_TEXT.sub(' ', value))
    for clause in CLAUSE_BREAK.split(unquoted):
        for match in pattern.finditer(clause):
            before = ASSERTION_TRANSITION.split(clause[:match.start()])[-1]
            after = clause[match.end():]
            if not (LOCAL_ASSERTION_DENIAL.search(before) or UNCERTAIN_PREFIX.search(before)) and not (
                    PENDING_ASSERTION.search(before) and UNCERTAIN_PREDICATE.match(after)):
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


def cross_section_source_issues(content, digest):
    ownership = digest.get('figure_endpoint_ownership', {})
    endpoints = ownership.get(FIGURE5_PATH, {}).get('endpoints', {})
    joint_genotype_pk = ('E16' in endpoints.get('pair_pk', [])
                         and endpoints.get('genotype_pk_variability') == ['E16'])
    ratios = ownership.get(FIGURE3_PATH, {}).get('ratio_endpoints', [])
    e01_ratios = len(ratios) == 2 and {row.get('evidence_id') for row in ratios} == {'E01'}
    forms = digest.get('pubchem_form_scope', {})
    known_form_scope = (forms.get('captured_forms_per_anchor') == 1
                        and forms.get('incb_anchor_count') == 6 and forms.get('pubchem_records') == 8
                        and forms.get('external_partner') == 'fluvoxamine'
                        and forms.get('external_partner_forms') == {'free_form': '5324346', 'maleate_salt': '9560989'})
    known_parent_peak = any(row.get('evidence_id') == 'E01' and row.get('citation_id') == '1'
                            and row.get('review_scope') == 'abstract_checked'
                            and 'peak concentration did not differ significantly' in row.get('finding', '').casefold()
                            for row in digest.get('clinical_evidence', []))
    separate_partner = known_form_scope and any(
        row.get('entity_key') == 'fluvoxamine' and row.get('cid') == '5324346'
        and row.get('source_key_matches_live') == 'not_applicable_external_partner' and not row.get('source_row')
        for row in digest.get('tables', {}).get('identity', [])
    )
    for path, value in manuscript_fields(content):
        if known_parent_peak and any(
                not (match[0].casefold().startswith('no ') and SIGNIFICANCE_QUALIFIER.match(clause[match.end():]))
                for clause, match in scoped_assertions(PEAK_EQUALITY, value)):
            yield record_issue(path, 'E01 parent-drug peak concentration did not differ significantly in '
                               'the reviewed abstract. That result does not establish equality or an unchanged concentration.')
        if separate_partner and any(not SEPARATE_PUBCHEM_PREDICATE.match(clause[match.end():])
                                    for clause, match in scoped_assertions(CROSSWALK_SUPPLIES_PARTNER, value)):
            yield record_issue(path, 'The classroom crosswalk supplied the six INCB anchors. PubChem separately '
                               'supplied the identity of external fluvoxamine (CID 5324346).')
        if joint_genotype_pk and any(affirmative_matches(GENOTYPE_PK_SEPARATED, value)):
            yield record_issue(path, 'E16 jointly measured alprazolam PK and genotype in the same outpatient '
                               'sample. E17 adds PK and psychomotor observations in a different sample. '
                               'Distinguish the studies without separating endpoint types measured together.')
        wrong_quantity = False
        if e01_ratios:
            for clause, match in affirmative_matches(FIGURE3_MEANS_REFERENCE, value):
                before = clause[:match.start()]
                if not re.search(r'\bratios?\b|\bnot\s+(?:in\s+)?Figure\s+3\b', match[0], re.I) and not re.search(
                        r'\bratios?\s+of\s+(?:E01\s+)?$', before, re.I):
                    wrong_quantity = True
            if path == 'sections[3].figures[0].caption':
                wrong_quantity |= any(not re.search(r'\b(?:no|not|without)\s+$', clause[:match.start()], re.I)
                                      for clause, match in affirmative_matches(PLOTTED_MEANS, value))
        if wrong_quantity:
            yield record_issue(path, 'Table 3 gives the original E01 means. Figure 3 plots two ratios '
                               'calculated from those means and a separate qualitative E03 panel. '
                               'The E01 abstract does not report CI or SD for its means; do not call the plotted values means.')
        if known_form_scope:
            for clause, match in affirmative_matches(ANCHOR_FORM_COMPARISON, value):
                capability = re.search(r'\b(?:cannot|can\s+not|can|may|could|is able to|can be used to)'
                                       r'(?:\s+\w+ly)?\s+$|'
                                       r'\b(?:can|may|could|cannot)\s+[^,;.!?]{1,55}\s+and\s+$',
                                       clause[:match.start()], re.I)
                if not capability:
                    yield record_issue(path, 'The extract captures one PubChem form per INCB anchor. '
                                       'The paired free-form/maleate records belong to external fluvoxamine '
                                       '(CIDs 5324346/9560989). General database capability does not establish '
                                       'a paired-form comparison for the selected anchors.')
                    break


def authoring_precision_issues(content, digest):
    coverage = digest.get('analysis_scope_facts', {}).get('screened_target_coverage', {})
    methods = digest.get('clinical_comparison_scope', {}).get('E01', {})
    for path, value in manuscript_fields(content):
        if coverage.get('input_population', {}).get('source_database') == 'ChEMBL' and any(
                not DATABASE_EXCLUSION_DENIAL.search(clause[:match.start()])
                for clause, match in scoped_assertions(DATABASE_EXCLUSION, value)):
            yield record_issue(path, 'Specify the level of the source exclusion. Each test removed one study or '
                               'document group within the ChEMBL extract and counted shared target IDs; '
                               'this was separate from the integration of nine data sources.')
        if methods.get('ratio_test_reported_in_reviewed_source') is False and any(
                not PEAK_RATIO_METHOD_UNCERTAINTY.search(clause[:match.start()]) and (
                    re.search(r'\b(?:E01|diazepam|7955810)\b', clause, re.I) or not OTHER_STUDY.search(clause))
                for clause, match in scoped_assertions(REPORTED_PEAK_RATIO_TEST, value)):
            yield record_issue(path, 'The included E01 abstract reports a nonsignificant difference between '
                               'condition-specific parent-drug geometric mean peak concentrations. '
                               'It does not report a ratio test; the whole-study test method is unknown.')
        if any(scoped_assertions(MANUSCRIPT_FOCUS, value)):
            yield record_issue(path, 'This sentence describes a manuscript content decision. State the observed '
                               'source-channel distribution and its scientific interpretation directly.')


def collect_editorial_hints(content):
    """Identify demonstrated same-field repetition without treating it as a validation error."""
    hints = []
    for path, value in manuscript_fields(content):
        for pattern, name, description in (
            (CONDITION_P_VALUE, 'p_value_scope_repetition', 'E01 p-values concern condition differences'),
            (METABOLIC_CHANNEL_ONLY, 'metabolic_channel_repetition', 'the selected metabolic genes have Europe PMC-only scores'),
        ):
            matches = sum(1 for _ in scoped_assertions(pattern, value))
            if matches > 1:
                hints.append({'path': path, 'kind': name, 'message': (
                    f'This field states more than once that {description}. Keep one statement '
                    'and preserve distinct observations and source limitations.')})
    return sorted(hints, key=lambda hint: (hint['path'], hint['kind']))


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
    issues.extend(cross_section_source_issues(content, digest))
    issues.extend(reporting_scope_issues(content, digest))
    issues.extend(repeated_opening_issues(content))
    issues.extend(clinical_role_citation_issues(content, digest))
    issues.extend(authoring_precision_issues(content, digest))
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
