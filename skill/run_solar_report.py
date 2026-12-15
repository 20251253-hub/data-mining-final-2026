"""Generate report prose with the configured Solar Pro4 via OpenCode; no prose editing."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

if __package__:
    from . import compose_report_v8
    from .compose_report_v9 import (
        COMPOSER_PATH, COMPOSER_DEPENDENCIES, FRESH_SCHEMA_VERSION, compose, composition_manifest, figure_caption_body,
    )
    from .report_issue_checks import collect_editorial_hints, collect_report_issues
else:
    import compose_report_v8
    from compose_report_v9 import (
        COMPOSER_PATH, COMPOSER_DEPENDENCIES, FRESH_SCHEMA_VERSION, compose, composition_manifest, figure_caption_body,
    )
    from report_issue_checks import collect_editorial_hints, collect_report_issues

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'upstage/solar-pro4'
FIGURES = ['03_metabolic_connections.png', '02_clinical_context.png',
           '04_psychiatric_evidence.png', '06_pgx_gap.png']
REPORT_FIGURES = [
    'experiment/visualization_v2/output/08_evidence_lineage.png',
    'experiment/visualization_v2/output/07_data_selection_sensitivity.png',
    'experiment/figures/02_clinical_context.png',
    'experiment/figures/04_psychiatric_evidence.png',
    'experiment/figures/06_pgx_gap.png',
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rebuild_digest():
    local_env = {key: value for key, value in os.environ.items()
                 if key.casefold() != 'upstage_api_key'}
    subprocess.run([sys.executable, str(ROOT/'skill/build_report_digest.py')],
                   cwd=ROOT, env=local_env, check=True)


def cli_path():
    if os.name == 'nt':
        found = shutil.which('opencode.exe')
        fallback = Path(os.environ.get('APPDATA', Path.home()/'AppData/Roaming'))/'npm/node_modules/@opencode/cli/bin/opencode.exe'
        if found or fallback.is_file():
            return found or str(fallback)
    found = shutil.which('opencode')
    if not found:
        raise RuntimeError('OpenCode CLI not found; use the existing configured installation.')
    return found


def verified_input():
    path = ROOT/'report/solar_input_bundle.json'
    bundle = json.loads(path.read_text(encoding='utf-8'))
    if bundle.get('status') != 'REPORT_READY' or bundle.get('issues'):
        raise ValueError('A current REPORT_READY bundle with no issues is required.')
    verification = json.loads((ROOT/'experiment/results/verification.json').read_text(encoding='utf-8'))
    if verification.get('pass') is not True or not verification.get('offline_replay', {}).get('performed'):
        raise ValueError('Passed verification and offline replay are required.')
    for group in ['artifacts', 'instructions', 'figure_files']:
        for item in bundle[group]:
            p = (ROOT/item['path']).resolve()
            if not p.is_relative_to(ROOT) or sha(p) != item['sha256']:
                raise ValueError('Stale or invalid bundle input: '+item['path'])
    for rel, digest in verification['verified_artifacts'].items():
        if sha(ROOT/rel) != digest:
            raise ValueError('Changed artifact since verification: '+rel)
    return path


EDITORIAL_LEAK = re.compile(
    r'\bif restated\b|\bonly if discussed\b|\brequire(?:s)? (?:their own |its own |a )?citation\b|'
    r'\bfindings belong in\b|\bcitation_ids\b|'
    r'\b(?:are|were) described in (?:two )?separate clauses\b|'
    r'\b(?:can|may|could) be stated (?:only )?once\b|'
    r'\bno additional columns (?:are|were) appended when describing\b|'
    r'\bscores (?:are not|were not|aren[’\']t|weren[’\']t|have not been) repeated\b|'
    r'\bcitation policy and (?:these )?writing instructions are not explained\b|'
    r'\bannotation levels,? if used,? (?:have|use) (?:source|citation)\b|'
    r'\ba comparison without a predicted direction (?:is|would be) incomplete\b|'
    r'\binstructor requirement\b|'
    r'\bnon[-‐‑ ]?significance (?:is not|should not be|must not be) (?:expressed|phrased|worded) '
    r'as ["“‘\']?(?:unchanged|no difference)\b|'
    r'\berror bars (?:are not|should not be|must not be) invented\b|'
    r'\bwithout (?:invented|fabricated) error bars\b|'
    r'\bconnection(?:s|\s*/\s*use)?\s+(?:describes?|explains?)\b[^.!?;\n]{0,100}'
    r'\b(?:not|rather than)\s+(?:(?:just|merely)\s+)?(?:a\s+)?citation numbers?\b|'
    r'\b(?:clinical papers|database APIs) are cited[^.!?\n]{0,120}not in this coverage table\b',
    re.IGNORECASE,
)
COMBINATION_SEARCH_CLAIM = re.compile(
    r'\b(?:zero|0) comparable (?:assay )?contexts (?:is|was|represents|constitutes) '
    r'(?:an? |the )?search result (?:for|of) (?:the )?combination (?:trials?|tests?|experiments?)\b',
    re.IGNORECASE,
)
SCORES_FROM_RECORD_COUNT = re.compile(
    r'\bscores?\b(?P<predicate>[^.!?;\n]{0,120}?)\b(?:derived|calculated|computed) '
    r'from (?:the )?302 (?:Open Targets )?evidence (?:records?|rows?)\b',
    re.IGNORECASE,
)
NEGATED_PREDICATE = re.compile(
    r'\b(?:not|never|cannot|\w+n[’\']t)\s+(?:be\s+)?'
    r'(?:(?:directly|solely|locally|independently|simply)\s+)?$',
    re.IGNORECASE,
)
OVERBROAD_COMPARISON_ABSENCE = re.compile(
    r'\bno direct (?:head-to-head trial|comparative trial) effect estimate '
    r'exists for any (?:of these )?pairs?\b', re.IGNORECASE,
)
EXTERNAL_MATCH_FAILURE = re.compile(
    r'\bfluvoxamine\b[^.!?\n]{0,220}\b(?:did not pass|failed) '
    r'(?:an? )?INCB/PubChem full-key match\b', re.IGNORECASE,
)
UNSUPPORTED_SMALL_PK = re.compile(
    r'\b(?:small|minor|negligible)\s+(?:within[- ]subject\s+)?'
    r'(?:diazepam\s+)?(?:PK|pharmacokinetic)\s+(?:change|effect)\b', re.IGNORECASE,
)
UNSUPPORTED_LOCUS_STATUS = re.compile(
    r'\b(?:are|is)\s+not\s+(?:established|known|recognized)\s+'
    r'(?:OCD|obsessive[- ]compulsive disorder)\s+susceptibility\s+(?:loci|locus)\b',
    re.IGNORECASE,
)
POOLED_DIAZEPAM_PGX = re.compile(
    r'\b(?:pharmacogenetic|PGx)\s+evidence\s+(?:exists\s+)?'
    r'(?:for\s+|from\s+separate\s+settings:\s*)'
    r'diazepam\s+CYP2C19\s*(?:[/&]|\band\b)\s*CYP3A4\b', re.IGNORECASE,
)
PGX_GENE_LIST_WITH_CYP3A4 = re.compile(
    r'(?:^|[.!?;]\s+)\s*(?:drug[- ]specific\s+)?(?:pharmacogenetic|PGx)\s+evidence\s+'
    r'exists\s+for\s+'
    r'(?:(?:CYP2C19|CYP2D6|UGT2B15)\s*(?:,\s*(?:and\s+)?|[/&]\s*|and\s+))*'
    r'CYP3A4\b(?:\s+inhibition)?(?=\s*(?:[,.;!?\[]|$))',
    re.IGNORECASE,
)
FLUVOXAMINE_TWO_SALTS = re.compile(
    r'(?:^|[.!?;\n])(?P<context>[^.!?;\n]*?)\bfluvoxamine\s+'
    r'(?:(?:was|is)\s+represented\s+)?(?:in|as)\s+(?:two|2)\s+salt forms\b',
    re.IGNORECASE,
)
CLAUSE_NEGATION = re.compile(r"\b(?:no|not|never|cannot|\w+n[’']t)\b", re.IGNORECASE)
MISPLACED_LABEL_RETELLING = re.compile(
    r'\bPanel B (?:shows|displays) five typed chemical[-–]gene relations:'
    r'[^.!?\n]{0,450}\band E02 retells E01\b', re.IGNORECASE,
)
UNQUALIFIED_UNIQUE_ALPRAZOLAM_STUDY = re.compile(
    r'\bE16\b[^.!?\n]{0,35}\bis the only exact alprazolam[-–— ]fluvoxamine pair study'
    r'(?=[.;]|\s+and\b)', re.IGNORECASE,
)
UNCHANGED_PARENT_PEAK = re.compile(
    r'(?:^|[.;\n])\s*(?:the )?parent(?:[- ]drug)? peak(?: concentration)? '
    r'(?:(?:was|is|remained) )?unchanged\b', re.IGNORECASE,
)
UNREPORTED_ORDER_AS_NONRANDOMIZED = re.compile(r'\border not randomized\b', re.IGNORECASE)
WRONG_DIAZEPAM_COMPARATOR = re.compile(
    r'\bsingle diazepam (?:vs\.?|versus) repeated fluvoxamine(?=$|[.;\n])', re.IGNORECASE,
)
UNREPORTED_HARM_AS_UNMEASURED = re.compile(
    r'(?:^|[.;!?]|\bbut\b)\s*(?:'
    r'(?:the )?(?:included|reviewed) (?:clinical )?studies (?:do|did) not measure clinical harm incidence|'
    r'clinical harm incidence (?:was|were) not measured)\b', re.IGNORECASE,
)
NEITHER_STUDY_ESTIMATED_HARM = re.compile(
    r'\bneither (?:study|of the (?:two )?studies) '
    r'(?:measured|estimated|assessed|evaluated) clinical harm incidence\b', re.IGNORECASE,
)
NO_MEASURED_HARM_INCIDENCE = re.compile(
    r'\b(?:no (?:clinical )?harm incidence\s+(?:was|were)|'
    r'(?:clinical )?harm incidence\s+(?:was|were)\s+not)\s+(?:measured|assessed|evaluated|estimated)\b'
    r'(?!\s+(?:in|by)\s+(?:this|our)\s+(?:public[- ]data\s+)?(?:analysis|project)\b)|'
    r'\b(?:(?:these|those|the|both|either)\s+)?(?:(?:included|reviewed|two|clinical)\s+)*'
    r'stud(?:y|ies)\s+(?:did|do|does)\s+not\s+(?:measure|assess|evaluate|estimate)\s+(?:clinical )?harm incidence\b|'
    r'\bno clinical harm (?:was|were) observed\b|\bclinical harm incidence (?:was|were) (?:zero|0)\b',
    re.IGNORECASE,
)
MEASUREMENT_UNCERTAINTY_PREFIX = re.compile(
    r'\b(?:cannot|could not|does not|did not)\s+establish\s+whether\s+$', re.IGNORECASE,
)
OVERBROAD_AC50_CONTEXT_UNIQUENESS = re.compile(
    r'\b(?:the )?(?:only|sole) comparable (?:shared )?(?:assay )?context '
    r'(?:appeared|arose|occurred|was found|emerged) (?:under|in|with) '
    r'(?:an? |the )?AC50[- ]inclusive\b', re.IGNORECASE,
)
AC50_ONLY_WHEN_ALLOWED = re.compile(
    r'\b(?:the )?(?:only|sole) comparable (?:shared )?(?:assay )?context\s+'
    r'(?:appeared|arose|occurred|was found|emerged)\s+only\s+when\s+AC50\s+values\s+were\s+allowed\b',
    re.IGNORECASE,
)
STRICT_AND_AC50_COMPARISON = re.compile(
    r'^\s*comparing\s+the\s+strict\s+and\s+AC50[- ]inclusive\s+profiles,\s*$',
    re.IGNORECASE,
)
CROSS_STUDY_MEAN_POOLING = re.compile(
    r'\b(?:aggregation of|pooling of|pool(?:s|ed|ing)?|aggregat(?:es|ed|ing)) '
    r'(?:the )?reported means (?:from|across) '
    r'(?:the (?:two |different )?studies|(?:different )?studies|different (?:small )?groups)\b',
    re.IGNORECASE,
)
CLAIM_DENIAL_PREFIX = re.compile(
    r'\b(?:no|not|never|without)\s+(?:(?:directly|numerically)\s+)?$|'
    r'\b(?:(?:cannot|could not|does not|did not) (?:establish|show|conclude|say)|'
    r'(?:would be|is) (?:incorrect|misleading) to (?:say|conclude))\s+(?:that\s+)?$',
    re.IGNORECASE,
)
E03_SMALLER_COGNITIVE_DECREMENT = re.compile(
    r'\b(?:the )?(?:E03|label(?:[- ]described)?(?: study)?|lorazepam[-– ]fluvoxamine study)\b'
    r'(?P<before_report>[^.!?;\n]{0,100}?)\b(?:reports?|reported|found|showed|described)\b'
    r'(?P<before_finding>[^.!?;\n]{0,130}?)\b(?:(?:descriptively|significantly) )?'
    r'smaller (?:mean|average) cognitive decrements?\b', re.IGNORECASE,
)
E03_WRONG_LABEL_ASSERTION = re.compile(
    r'\b(?:(?:the|a)\s+)?(?:lorazepam(?:[’\']s)?\s+(?:product\s+)?label|label\s+for\s+lorazepam)\s+'
    r'(?:description\s+)?'
    r'(?:describ(?:e|es|ed)|report(?:s|ed)?|summari[sz](?:e|es|ed))\b', re.IGNORECASE,
)
QUOTED_SOURCE_WORDING = re.compile(r'"[^"\n]*"|“[^”\n]*”|‘[^’\n]*’|(?<!\w)\'[^\'\n]*\'(?!\w)')
SOURCE_ASSERTION_DENIAL = re.compile(
    r'\b(?:(?:not true|not correct|false)\s+that|'
    r'(?:incorrect|misleading|wrong)\s+to\s+(?:claim|state|assert)\s+(?:that)?|rather\s+than|'
    r'cannot\s+confirm|(?:do|does|did)\s+not\s+require)\s*$',
    re.IGNORECASE,
)
ALL_ANCHORS_TO_CHEMBL = re.compile(
    r'\b(?:trace[ds]?|map(?:s|ped)?|link(?:s|ed)?) (?:each|all) (?:of the )?'
    r'(?:selected )?(?:INCB )?anchors? (?:through|via) PubChem to ChEMBL\b', re.IGNORECASE,
)
OT_QUERY_COUNT_AS_RETURNED = re.compile(
    r'\breturn(?:s|ed| of)?\s+(?:all\s+)?(?:12|twelve)\s+'
    r'(?:queried\s+)?(?:stable\s+)?(?:Ensembl\s+)?(?:IDs|identifiers)\b', re.IGNORECASE,
)
SUMMARY_CHEMBL_SCOPE = re.compile(
    r'\b(?:(?:matching|correspondence|linkage)\s+across\s+INCB,\s*PubChem,?\s+and\s+ChEMBL|'
    r'INCB[- ]to[- ]PubChem\s+and\s+PubChem[- ]to[- ]ChEMBL\s+(?:record\s+)?matching)\s+'
    r'for\s+(?:all\s+)?(?:the\s+)?selected\s+(?:INCB\s+)?anchors\b'
    r'(?=\s*(?:\[[\d,;\s]+\]\s*)*(?:[.!?;]|$))', re.IGNORECASE,
)
PAIR_ENDPOINTS_WRONG_STUDY_SPLIT = re.compile(
    r'\bpair\s+PK\s+and\s+pair\s+cognition\s+(?:come\s+from|were\s+(?:reported|assessed)\s+in)'
    r'\s+(?:separate|different)\s+studies\b', re.IGNORECASE,
)
STRICT_VALIDATED_FLAGS_ONLY = re.compile(
    r'\b(?:manually\s+)?validated\s+flags?\s+only\b', re.IGNORECASE,
)
BLANK_VALIDITY_ALTERNATIVE = re.compile(r'\bblank(?:\s+validity(?:\s+status)?)?\s+or\s+$', re.IGNORECASE)
FIRST_PARAGRAPH_DRAFTING = re.compile(r"\bthe first paragraph (?:does not|doesn't) claim\b", re.IGNORECASE)
CANDIDATE_SOURCE_IDS = {'3', '7', '12', '13', '14'}
OFFLINE_REPORT_COMMANDS = ('python experiment/run.py', 'python experiment/visualization_v2/run.py')


def validate_claim_boundaries(text, *, legacy_harm_scope=True, legacy_peak_scope=True):
    """Reject known generation regressions. Source-based review remains necessary."""
    if EDITORIAL_LEAK.search(text):
        raise ValueError('Writing instructions leaked into the report narrative.')
    if COMBINATION_SEARCH_CLAIM.search(text):
        raise ValueError('Comparable individually tested assay contexts are not a combination-trial search result.')
    if OVERBROAD_COMPARISON_ABSENCE.search(text):
        raise ValueError('The absent head-to-head estimate concerns the two regimens, not each pair itself.')
    if EXTERNAL_MATCH_FAILURE.search(text):
        raise ValueError('Fluvoxamine crosswalk matching is not applicable, not a failed identity match.')
    if UNSUPPORTED_SMALL_PK.search(text):
        raise ValueError('The diazepam study sample is small; the observed PK magnitude was not classified as small.')
    if UNSUPPORTED_LOCUS_STATUS.search(text):
        raise ValueError('Low or missing association scores do not establish susceptibility-locus status.')
    if POOLED_DIAZEPAM_PGX.search(text) or PGX_GENE_LIST_WITH_CYP3A4.search(text):
        raise ValueError('E05 genotyped CYP2C19; CYP3A4 was pharmacologically inhibited, not genotyped.')
    for match in FLUVOXAMINE_TWO_SALTS.finditer(text):
        if not CLAUSE_NEGATION.search(match['context']):
            raise ValueError('The extract contains fluvoxamine free form and maleate salt.')
    if MISPLACED_LABEL_RETELLING.search(text):
        raise ValueError('E02 retells E01 in Panel C; the five Panel B chemical-gene rows are C01 through C05.')
    if UNQUALIFIED_UNIQUE_ALPRAZOLAM_STUDY.search(text):
        raise ValueError('E16 and E17 both studied the exact alprazolam-fluvoxamine pair; E16 is the genotyped study.')
    if legacy_peak_scope and UNCHANGED_PARENT_PEAK.search(text):
        raise ValueError('E01 parent peak difference was nonsignificant, which does not establish unchanged concentration.')
    if UNREPORTED_ORDER_AS_NONRANDOMIZED.search(text):
        raise ValueError('E16 randomization was not reported; its order cannot be classified as nonrandomized.')
    if WRONG_DIAZEPAM_COMPARATOR.search(text):
        raise ValueError('E01 compared diazepam under control and coadministration conditions, not two separate drugs.')
    if legacy_harm_scope and UNREPORTED_HARM_AS_UNMEASURED.search(text):
        raise ValueError('The source extracts do not report clinical harm incidence or establish whether it was measured.')
    for pattern, message in (
        (NEITHER_STUDY_ESTIMATED_HARM,
         'The source extracts do not establish what either study measured or estimated in full.'),
        (OVERBROAD_AC50_CONTEXT_UNIQUENESS,
         'Scope the single shared context to the AC50-inclusive profile. The flagged profile has a different context.'),
        (CROSS_STUDY_MEAN_POOLING,
         'Across-study pooling was not performed. E01 supplies the ratios and E03 is summarized separately.'),
    ):
        if pattern is NEITHER_STUDY_ESTIMATED_HARM and not legacy_harm_scope:
            continue
        for match in pattern.finditer(text):
            if not CLAIM_DENIAL_PREFIX.search(text[:match.start()]):
                raise ValueError(message)
    for match in SCORES_FROM_RECORD_COUNT.finditer(text):
        if not NEGATED_PREDICATE.search(match['predicate']):
            raise ValueError('Open Targets association scores were returned separately from the 302 evidence records.')
    for match in E03_SMALLER_COGNITIVE_DECREMENT.finditer(text):
        prefix = re.split(r'[.!?;\n]', text[:match.start()])[-1]
        if not (CLAIM_DENIAL_PREFIX.search(prefix) or CLAIM_DENIAL_PREFIX.search(match['before_report']) or re.search(
                r'\b(?:no|not|no evidence of)\s+(?:an?\s+)?$', match['before_finding'], re.IGNORECASE)):
            raise ValueError('E03 describes no larger mean cognitive decrement, which does not establish a smaller one.')
    for match in ALL_ANCHORS_TO_CHEMBL.finditer(text):
        prefix = re.split(r'[.!?;\n]', text[:match.start()])[-1]
        if not (CLAIM_DENIAL_PREFIX.search(prefix) or re.search(
                r'\b(?:ChEMBL subset|(?:two|2) core anchors)\b', prefix, re.IGNORECASE)):
            raise ValueError('ChEMBL collection covers diazepam and lorazepam plus external fluvoxamine.')


def validate_directional_hypothesis(section):
    """Check the stated direction of this project's prespecified hypothesis."""
    endpoint = re.compile(r'\b(?:14|fourteen|psychomotor|diazepam|lorazepam)\b', re.IGNORECASE)
    decline_direction = re.compile(
        r'\b(?:greater|larger|more[-\s]+pronounced)\s+(?:first[-‐‑– ]14[-‐‑– ]day\s+)?'
        r'(?:(?:standardized\s+)?psychomotor(?:\s+performance)?\s+)?'
        r'(?:deterioration|decline|worsening|impairment)\b|'
        r'\b(?:deteriorates?|declines?|worsens?)\s+(?:'
        r'more\b(?!\s+(?:slowly|gradually|slightly|rarely|infrequently|or\s+less)\b)|to\s+a\s+greater\s+extent\b)',
        re.IGNORECASE,
    )
    comparator = re.compile(
        r'\bdiazepam\b[^.!?;]*\b(?:vs\.?|versus|than|compared\s+(?:to|with))\s+[^.!?;]*\blorazepam\b',
        re.IGNORECASE,
    )
    # Limit negation to the predicate's local prefix, not a later qualification about the evidence.
    negated = re.compile(
        r'\b(?:no|not|never)\s+(?:(?:any|necessarily|predict(?:ed)?|expect(?:ed)?|anticipate(?:d)?|'
        r'to|show|have|be|associated|with|evidence|of|for|an?)\s+){0,6}$',
        re.IGNORECASE,
    )
    for block in section['blocks']:
        if block['type'] != 'paragraph':
            continue
        paragraph = block['text']
        terms = {'14' if term.lower() == 'fourteen' else term.lower() for term in endpoint.findall(paragraph)}
        if len(terms) != 4:
            continue
        if not (re.search(r'\bpsychiatric\b', paragraph, re.IGNORECASE)
                and re.search(r'\boutpatients?\b', paragraph, re.IGNORECASE)):
            continue
        for sentence in re.split(r'(?<!\bvs)[.!?;]', paragraph, flags=re.IGNORECASE):
            if comparator.search(sentence) and any(not negated.search(sentence[:m.start()])
                                                   for m in decline_direction.finditer(sentence)):
                return
    raise ValueError('Section 6 must predict greater deterioration in 14-day psychomotor performance '
                     'for diazepam users compared with lorazepam users in psychiatric outpatients.')


def validate_primary_measurement_coverage(section):
    """Preserve source quantities in Results; this does not replace semantic review."""
    fields = []
    for block in section['blocks']:
        fields.extend(block[key] for key in ('text', 'caption', 'note') if key in block)
        fields.extend(block.get('columns', []))
        fields.extend(cell for row in block.get('rows', []) for cell in row)
    text = ' '.join(fields)
    values = {float(value) for value in re.findall(r'(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', text)}
    with (ROOT/'data/curated/clinical_measurements.csv').open(encoding='utf-8-sig', newline='') as source:
        measurements = [row for row in csv.DictReader(source) if row['evidence_id'] == 'E01']
    if {row['measure_id'] for row in measurements} != {'M01', 'M02'}:
        raise ValueError('E01 primary measurement source rows are missing or unexpected.')
    for row in measurements:
        if not {float(row['baseline']), float(row['coadministration'])}.issubset(values):
            raise ValueError(f"E01 absolute values for {row['endpoint']} must appear in Results text or table.")
        if row['units'] == 'mL/min/kg':
            units_present = all(re.search(pattern, text, re.IGNORECASE) for pattern in [
                r'\b(?:mL|millilit(?:er|re)s?)\b', r'\b(?:min|minutes?)\b', r'\b(?:kg|kilograms?)\b'])
        elif row['units'] == 'hours':
            units_present = re.search(r'\b(?:hours?|hrs?|h)\b', text, re.IGNORECASE)
        else:
            raise ValueError('E01 source uses an unsupported measurement unit.')
        if not units_present:
            raise ValueError(f"E01 original unit {row['units']} must accompany the absolute measurements.")
        p_values = re.findall(
            r'\bp(?:[-\s]values?)?\s*(?:(?:are|were|of)\s+)?'
            r'(?:<|below\b|less\s+than\b)\s*'
            r'((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)', text, re.IGNORECASE)
        if not any(float(value) == float(row['published_p'].split('<')[1]) for value in p_values):
            raise ValueError('E01 reported p-value must appear with the primary results.')


def citation_ids(text):
    groups = re.findall(r'\[(\d+(?:\s*[,;]\s*\d+)*)\]', text)
    return {source_id for group in groups for source_id in re.findall(r'\d+', group)}


def validate_body_citations(sections):
    """Check required citation placement and coverage, leaving source fit for review."""
    for section_number, section in enumerate(sections[:5], 1):
        paragraphs = [block for block in section['blocks'] if block['type'] == 'paragraph']
        if not paragraphs:
            raise ValueError(f'Section {section_number} requires a body paragraph with a source citation.')
        section_ids = set()
        for paragraph_number, block in enumerate(paragraphs, 1):
            ids = citation_ids(block['text'])
            if not ids:
                raise ValueError(f'Section {section_number} paragraph {paragraph_number} requires a source citation.')
            section_ids.update(ids)
        if section_number == 1:
            missing = CANDIDATE_SOURCE_IDS - section_ids
            if missing:
                raise ValueError('Section 1 body is missing candidate source citations: '
                                 + ', '.join(sorted(missing, key=int)) + '.')


def validate_pgx_prose(section):
    """Check visible coverage of the three distinct PGx sources in Section 5 prose."""
    def adjacent(gene, relation):
        return (rf'(?:\b{gene}\b[^.!?;\n]{{0,55}}\b{relation}\b|'
                rf'\b{relation}\b[^.!?;\n]{{0,55}}\b{gene}\b)')

    genotype = r'(?:genotyp\w+|alleles?|variants?)'
    other_partner = (r'\b(?:valproate|rifampin|rifampicin)\b|'
                     r'\b(?:other|different|distinct) (?:study |drug )?partners?\b|'
                     r'\b(?:not|without|rather than|instead of|different from) fluvoxamine\b')
    requirements = (
        ('E05', '4', 'diazepam/diltiazem, CYP2C19 genotype, and CYP3A4 inhibition',
         (r'\bdiazepam\b', r'\bdiltiazem\b', adjacent('CYP2C19', genotype),
          adjacent('CYP3A4', r'(?:inhibit\w+|blockade)'))),
        ('E04', '6', 'lorazepam/UGT2B15 genotype-clearance with another partner',
         (r'\blorazepam\b', adjacent('UGT2B15', genotype), r'\bclearance\b', other_partner)),
        ('E06', '10', 'fluvoxamine/CYP2D6 guideline evidence',
         (r'\bfluvoxamine\b', r'\bCYP2D6\b', r'\b(?:guidelines?|guidance|CPIC)\b')),
    )
    paragraphs = [block['text'] for block in section['blocks'] if block['type'] == 'paragraph']
    for evidence, citation, description, patterns in requirements:
        if not any(citation in citation_ids(text) and
                   all(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)
                   for text in paragraphs):
            raise ValueError(f'Section 5 prose must explain {evidence}: {description} [{citation}].')


def validate_reproducibility_paragraph(block):
    """Check the last, model-written paragraph of the current structured report."""
    text = block['text'] if block['type'] == 'paragraph' else ''
    subject = r'(?:manuscript|report|narrative|prose|English text)'
    for clause in re.split(r'[!?;]|\.(?=\s|$)', text):
        model = re.search(r'\bSolar\s+Pro\s*4\b', clause, re.IGNORECASE)
        if not model or not re.search(rf'\b{subject}\b', clause, re.IGNORECASE):
            continue
        if re.search(rf'\bno (?:English )?{subject}\b', clause, re.IGNORECASE):
            continue
        if re.search(r'\bnot\s+(?:by\s+)?$', clause[:model.start()], re.IGNORECASE):
            continue
        actions = re.finditer(r'\b(?:authored|author|authorship|drafted|drafting|generated|generation|'
                              r'produced|wrote|written)\b', clause, re.IGNORECASE)
        if any(not CLAIM_DENIAL_PREFIX.search(clause[:action.start()]) for action in actions):
            break
    else:
        raise ValueError('The final reproducibility paragraph must identify Solar Pro4 authorship of the report.')
    for command in OFFLINE_REPORT_COMMANDS:
        pattern = r'\b' + r'\s+'.join(map(re.escape, command.split())) + r'(?![\w/-]|\.[\w])'
        if not re.search(pattern, text, re.IGNORECASE):
            raise ValueError(f'The final reproducibility paragraph must include {command}.')


def validate_fresh_clinical_table_note(content):
    """New responses place study-specific review scope in rows; stored reports still replay."""
    if content['sections'][3]['table'].get('note') != '':
        raise ValueError('New Table 3 notes must be empty. Keep source limitations in the visible study rows.')


def report_claim_text(doc):
    yield doc['abstract']
    for section in doc['sections']:
        for block in section['blocks']:
            yield from (block[key] for key in ('text', 'note', 'caption') if key in block)
            for row in block.get('rows', []):
                yield from row


INTERNAL_PROJECT_FIELD = re.compile(
    r'\b(?:chembl_form_coverage|figure3_source_scope|report_facts|design_notes|protein_disease_identifier_links)\b',
    re.IGNORECASE,
)
ASSAY_STRICT_SCOPE = (
    r'(?:under|within|among|using|in)\s+(?:the\s+)?(?:strict(?:\s+quantitative)?[- ](?:filter|profile|subset)|'
    r'(?:50\s+)?strict[- ]eligible\s+(?:activity\s+)?records)\b'
)
SCREENED_TARGETS = r'shared\s+(?:screened[- ]+)?targets?(?:[- ]+overlap)?\b'
SOURCE_REMOVAL = r'source[- ](?:group[- ])?(?:dependence|removal|exclusion)'
STRICT_SOURCE_SCOPE_CONFLATION = re.compile(
    rf'\b{SOURCE_REMOVAL}\s+(?:of|for)\s+{SCREENED_TARGETS}\s+{ASSAY_STRICT_SCOPE}'
    r'(?!\s+(?:was|were)\s+not\s+(?:evaluated|assessed|tested)\b)|'
    rf'\b{ASSAY_STRICT_SCOPE},?\s+(?:removing|excluding)\s+'
    rf'(?:PMID\s*:?\s*\d+|(?:the\s+|a\s+)?source\s+group)\s+'
    rf'(?:lowered|reduced|changed)\s+{SCREENED_TARGETS}|'
    rf'\b{SCREENED_TARGETS}\s+{ASSAY_STRICT_SCOPE}\s+'
    rf'(?:depends? on|depended on|was sensitive to)\s+(?:the\s+)?{SOURCE_REMOVAL}\b',
    re.IGNORECASE,
)
E03_AMBIGUOUS_LABEL_OWNER = re.compile(
    r'\b(?:(?:the|a)\s+)?lorazepam(?:[’\']s)?\s+(?:product\s+)?label\s+'
    r'(?:description|study|summary)\b', re.IGNORECASE,
)
OBSERVED_REPORT_DRAFT_ECHO = re.compile(
    r'\b(?:shown|displayed)\s+as\s+verified[- ‐‑]range statements\b|'
    r'\b(?:should|must)\s+not\s+be\s+(?:presented|combined)\s+as\s+a\s+single\s+pharmacogenetic\s+finding\b|'
    r'\bclinical\s+values\s+and\s+(?:the\s+)?(?:next|follow[- ]up)\s+design\s+'
    r'(?:belong|are\s+placed)\s+(?:to|in)\s+sections?\s+4\s+and\s+6\b',
    re.IGNORECASE,
)
CPIC_PAIR_ACTIONABILITY = re.compile(
    r'\b(?:CPIC\s+(?:drug[-– ]gene\s+)?(?:pairs?|pair\s+(?:records|entries|listings))|'
    r'drug[-– ]gene\s+pairs?(?:\s+records)?)\s+'
    r'(?:confirm|establish|guarantee|demonstrate)(?:s)?\s+'
    r'(?:guideline\s+scope\s+and\s+)?(?:clinical\s+)?actionability\b', re.IGNORECASE,
)
CPIC_UNRESOLVED_QUESTION = re.compile(
    r'\bwhether\s+' + CPIC_PAIR_ACTIONABILITY.pattern +
    r'\s+(?:is|remains)\s+(?:unresolved|unknown|uncertain|not\s+established)\b', re.IGNORECASE,
)


def report_visible_text(doc):
    yield from (doc[key] for key in ('title', 'abstract_heading', 'references_heading'))
    for section in doc['sections']:
        yield section['heading']
        for block in section['blocks']:
            yield from block.get('columns', [])
    yield from report_claim_text(doc)


def validate_document(doc, expected_figures=None):
    # The default retains the historical four-figure composition contract.
    # New generation explicitly supplies the current five-figure contract.
    if expected_figures is None:
        expected_figures = ['experiment/figures/'+f for f in FIGURES]
    current_contract = expected_figures == REPORT_FIGURES
    def string(x):
        if not isinstance(x, str) or not x.strip():
            raise ValueError('Expected a nonempty report text string.')
    for name in ['title', 'abstract', 'abstract_heading', 'references_heading']:
        string(doc.get(name))
    if not isinstance(doc.get('sections'), list) or not 5 <= len(doc['sections']) <= 7:
        raise ValueError('Expected 5–7 substantive sections.')
    if current_contract and len(doc['sections']) != 6:
        raise ValueError('New generation requires exactly six substantive sections.')
    figures=[]
    figure_sections=[]
    captions=[]
    table_captions=[]
    for section_number, section in enumerate(doc['sections'], 1):
        string(section.get('heading'))
        if not isinstance(section.get('blocks'), list) or not section['blocks']:
            raise ValueError('Missing section blocks.')
        for block in section['blocks']:
            kind=block.get('type')
            if kind == 'paragraph':
                string(block.get('text'))
            elif kind == 'table':
                string(block.get('caption'))
                table_captions.append(block['caption'])
                columns=block.get('columns', [])
                if not 1 <= len(columns) <= 6 or not block.get('rows'):
                    raise ValueError('Invalid table dimensions.')
                for cell in columns:
                    string(cell)
                for row in block['rows']:
                    if len(row) != len(columns) or not all(isinstance(cell,str) for cell in row):
                        raise ValueError('Invalid table row.')
                if current_contract and section_number == 2 and len(columns) >= 3:
                    for row_number, row in enumerate(block['rows'], 1):
                        # This catches missing prose, including bare citation IDs. Review still checks role accuracy.
                        if not re.search(r'\b[A-Za-z]+\b', row[2]):
                            raise ValueError(f'Table 2 row {row_number} connection/use must include descriptive role text.')
            elif kind == 'figure':
                string(block.get('caption'))
                figures.append(block.get('path'))
                figure_sections.append(section_number)
                captions.append(block['caption'])
            else:
                raise ValueError('Unknown report block type: '+str(kind))
    if figures != expected_figures:
        raise ValueError('Figure paths or order differ from the report contract.')
    if current_contract:
        if figure_sections != [2, 3, 4, 5, 5]:
            raise ValueError('Figures must occur in sections 2, 3, 4, 5 and 5.')
        if re.search(r'\bC03\b|\bex[ -]vivo\b.*\bprobe\b', captions[0], re.IGNORECASE):
            caption_sources = {n for group in re.findall(r'\[([0-9,;\s]+)\]', captions[0])
                               for n in re.findall(r'\d+', group)}
            if '11' not in caption_sources:
                raise ValueError('Figure 1 ex vivo probe relation requires its source citation [11].')
        numbering = [('Table', table_captions)]
        if doc.get('schema_version') not in (8, 9):
            numbering.append(('Figure', captions))
        for name, values in numbering:
            if any(not value.startswith(f'{name} {i}.') for i, value in enumerate(values, 1)):
                raise ValueError(f'{name} captions must be numbered sequentially.')
        for number, caption in enumerate(captions, 1):
            if doc.get('schema_version') == 8:
                compose_report_v8.figure_caption_body(caption, number, require_label=True)
            elif doc.get('schema_version') == 9:
                figure_caption_body(caption, number, require_label=True)
            elif re.match(rf'Figure {number}\.\s*Figure\s+{number}(?=[\s.:]|$)', caption, re.IGNORECASE):
                raise ValueError(f'Figure {number} caption repeats its leading label.')
    refs=doc.get('references', [])
    if not refs or len({ref.get('id') for ref in refs}) != len(refs):
        raise ValueError('References missing or IDs duplicated.')
    for ref in refs:
        string(ref.get('id')); string(ref.get('text'))
        if ref.get('url') and not ref['url'].startswith('https://'):
            raise ValueError('Reference URL must use HTTPS.')
    if sum(b['type']=='table' for s in doc['sections'] for b in s['blocks'])!=3:
        raise ValueError('Expected exactly three report tables; revise the generation instructions.')
    fields = list(report_claim_text(doc))
    for value in fields:
        validate_claim_boundaries(value, legacy_harm_scope=doc.get('schema_version') not in (6, 7, 8, 9),
                                  legacy_peak_scope=doc.get('schema_version') != 9)
    text = ' '.join(fields)
    cited={n for group in re.findall(r'\[([0-9,;\s]+)\]',text) for n in re.findall(r'\d+',group)}
    if cited!={ref['id'] for ref in refs} or len(cited)<8:
        raise ValueError('All reference IDs must appear in the text and resolve to the registry.')
    if current_contract:
        validate_body_citations(doc['sections'])
        # New reports validate the author-supplied design before composition.
        # Older saved reports preserve their existing prose-based check.
        if doc.get('schema_version', 1) == 1:
            validate_directional_hypothesis(doc['sections'][5])
        elif doc.get('schema_version') in (3, 4, 5, 6, 7, 8, 9):
            validate_pgx_prose(doc['sections'][4])
            validate_reproducibility_paragraph(doc['sections'][5]['blocks'][-1])
        validate_primary_measurement_coverage(doc['sections'][3])


def affirmative_claim(pattern, field, allowed_prefix=None):
    """Detect the observed affirmative wording in a local clause."""
    text = QUOTED_SOURCE_WORDING.sub(' ', field)
    for match in pattern.finditer(text):
        prefix = re.split(r'[.!?;\n]', text[:match.start()])[-1]
        if not (CLAIM_DENIAL_PREFIX.search(prefix) or SOURCE_ASSERTION_DENIAL.search(prefix)
                or (allowed_prefix and allowed_prefix.search(prefix))):
            return True
    return False


def validate_fresh_response(content, doc):
    """Checks applied to a new model response, separate from stored replay."""
    validate_document(doc, expected_figures=REPORT_FIGURES)
    validate_fresh_clinical_table_note(content)
    schema = content.get('schema_version')
    if schema in (7, 8, 9) and any(INTERNAL_PROJECT_FIELD.search(text) for text in report_visible_text(doc)):
        raise ValueError('The visible manuscript contains an internal project field name.')
    for field in report_claim_text(doc):
        if affirmative_claim(E03_WRONG_LABEL_ASSERTION, field) or (
            schema in (7, 8, 9) and affirmative_claim(E03_AMBIGUOUS_LABEL_OWNER, field)
        ):
            raise ValueError('E03 is reported in the fluvoxamine product label [15], section 7.2; '
                             'lorazepam is the comparator drug.')
        if schema in (5, 6, 7, 8, 9):
            if affirmative_claim(OT_QUERY_COUNT_AS_RETURNED, field):
                raise ValueError('The Open Targets query count is not the returned matching ID count.')
            if affirmative_claim(SUMMARY_CHEMBL_SCOPE, field):
                raise ValueError('The report must preserve the limited ChEMBL identity scope.')
            if affirmative_claim(PAIR_ENDPOINTS_WRONG_STUDY_SPLIT, field):
                raise ValueError('E03 reports PK and cognition in the same study; E17 reports PK and psychomotor outcomes together.')
            if affirmative_claim(STRICT_VALIDATED_FLAGS_ONLY, field, BLANK_VALIDITY_ALTERNATIVE):
                raise ValueError('Strict eligibility accepts blank or Manually validated validity status.')
            if affirmative_claim(FIRST_PARAGRAPH_DRAFTING, field):
                raise ValueError('Remove drafting instructions from the report and state the evidence directly.')
            if affirmative_claim(AC50_ONLY_WHEN_ALLOWED, field, STRICT_AND_AC50_COMPARISON):
                raise ValueError('Scope the single shared context to the AC50-inclusive profile; the flagged profile has a different context.')
        if schema in (6, 7, 8, 9) and any(
            affirmative_claim(pattern, field, MEASUREMENT_UNCERTAINTY_PREFIX)
            for pattern in (NO_MEASURED_HARM_INCIDENCE, NEITHER_STUDY_ESTIMATED_HARM)
        ):
            raise ValueError('The reviewed sources provide no clinical harm incidence estimate or basis for asserting what the studies measured.')
        if schema in (7, 8, 9) and affirmative_claim(STRICT_SOURCE_SCOPE_CONFLATION, field):
            raise ValueError('Source-group exclusions use all screened activity records, not the strict assay subset.')
        if schema in (7, 8, 9) and OBSERVED_REPORT_DRAFT_ECHO.search(field):
            raise ValueError('Remove drafting instructions from the report and state the evidence directly.')
        if schema in (8, 9) and affirmative_claim(CPIC_PAIR_ACTIONABILITY, CPIC_UNRESOLVED_QUESTION.sub(' ', field)):
            raise ValueError('CPIC pair membership does not establish actionability without guideline evidence.')


def validate_generated_content(content, doc, evidence):
    issues = collect_report_issues(content, evidence)
    if issues:
        raise ValueError(' '.join(f'{issue["path"]}: {issue["message"]}' for issue in issues))
    validate_generated_structure(content, doc, evidence)


def validate_generated_structure(content, doc, evidence):
    validate_fresh_response(content, doc)
    registry = {item['id']: item for item in evidence['citation_registry']}
    for ref in doc['references']:
        expected = registry.get(ref['id'], {})
        if any(ref.get(k) != expected.get(k) for k in ('id', 'text', 'url')):
            raise ValueError('Report reference does not exactly match the evidence registry: ' + ref['id'])


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def narrative_word_counts(content):
    """Measure authored prose without treating the writing target as a gate."""
    if not isinstance(content, dict) or type(content.get('schema_version')) is not int \
            or content['schema_version'] != FRESH_SCHEMA_VERSION:
        return None
    abstract, sections = content.get('abstract'), content.get('sections')
    if not isinstance(abstract, str) or not abstract.strip() or not isinstance(sections, list) or len(sections) != 6:
        return None
    by_section = []
    for section in sections:
        paragraphs = section.get('paragraphs') if isinstance(section, dict) else None
        if not isinstance(paragraphs, list) or not paragraphs:
            return None
        texts = [paragraph.get('text') if isinstance(paragraph, dict) else None for paragraph in paragraphs]
        if any(not isinstance(text, str) or not text.strip() for text in texts):
            return None
        by_section.append(sum(len(text.split()) for text in texts))
    notes = sections[5].get('design_notes')
    if not isinstance(notes, dict) or notes.keys() != {'data_status', 'adjustment', 'interpretation'} or any(
            not isinstance(text, str) or not text.strip() for text in notes.values()):
        return None
    notes_words = sum(len(text.split()) for text in notes.values())
    paragraphs_words = sum(by_section)
    return {
        'abstract_words': len(abstract.split()), 'section_paragraph_words': by_section,
        'paragraphs_words': paragraphs_words, 'design_notes_words': notes_words,
        'combined_words': paragraphs_words + notes_words, 'target_words': {'min': 1200, 'max': 1350},
    }


def draft_diagnostics(raw: bytes, digest_bytes: bytes):
    """Diagnose an authenticated draft without repairing or replacing its text."""
    evidence = json.loads(digest_bytes)
    result = {
        'schema_version': 3, 'draft_sha256': hashlib.sha256(raw).hexdigest(),
        'digest_sha256': hashlib.sha256(digest_bytes).hexdigest(), 'status': 'pass', 'issues': [],
        'narrative_word_counts': None, 'editorial_hints': None,
    }
    phase = 'decode'
    try:
        content = json.loads(raw)
        result['narrative_word_counts'] = narrative_word_counts(content)
        if result['narrative_word_counts'] is not None:
            result['editorial_hints'] = collect_editorial_hints(content)
        phase = 'compose'
        result['issues'].extend(collect_report_issues(content, evidence))
        doc = compose(content, evidence)
        phase = 'validate'
        validate_generated_structure(content, doc, evidence)
    except (ValueError, TypeError, KeyError, IndexError, StopIteration) as error:
        result['issues'].append({
            'phase': phase, 'kind': type(error).__name__, 'message': ' '.join(str(error).split())[:300],
        })
    if result['issues']:
        result['status'] = 'invalid_json' if phase == 'decode' else 'invalid_report'
    return result


STAGE_RAW_PATHS = {'draft': 'report/solar_draft.txt', 'final': 'report/solar_content.json'}


def run_solar_stage(cli, run, name, timeout, workflow, save_manifest):
    if __package__:
        from .generation_provenance import STAGE_INPUTS, STAGE_INSTRUCTIONS, verify_private_stage
    else:
        from generation_provenance import STAGE_INPUTS, STAGE_INSTRUCTIONS, verify_private_stage

    stage_dir = run / name
    stage_dir.mkdir()
    inputs = STAGE_INPUTS[name]
    for relative in inputs:
        snapshot = stage_dir / 'inputs' / relative
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, snapshot)
    receipt = {
        'name': name, 'status': 'started', 'private_directory': stage_dir.relative_to(ROOT).as_posix(),
        'raw_path': STAGE_RAW_PATHS[name],
        'input_hashes': {path: sha(stage_dir / 'inputs' / path) for path in inputs},
    }
    workflow['stages'].append(receipt)
    stage_env = {key: value for key, value in os.environ.items() if not key.upper().startswith('OPENCODE_')}
    for kind in ('config', 'data', 'cache', 'state'):
        stage_env['XDG_' + kind.upper() + '_HOME'] = str(stage_dir / ('opencode_' + kind))
    attachments = [arg for path in inputs for arg in ('--file', str(ROOT / path))]
    command = [cli, 'run', '--standalone', '--model', MODEL, '--agent', 'solar-report',
               '--format', 'json', '--title', f'INCB English report {run.name} {name}',
               *attachments, STAGE_INSTRUCTIONS[name]]
    print(f'Starting Solar {name} stage; private log: {receipt["private_directory"]}', flush=True)
    workflow['model_attempts_started'] += 1
    save_manifest()
    with (stage_dir / 'events.jsonl').open('wb') as output, (stage_dir / 'stderr.log').open('wb') as errors:
        result = subprocess.run(command, cwd=ROOT, env=stage_env, stdout=output, stderr=errors, timeout=timeout)
    events = []
    for line in (stage_dir / 'events.jsonl').read_text(encoding='utf-8-sig').splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    ids = {event['sessionID'] for event in events if event.get('sessionID')}
    if result.returncode or len(ids) != 1 or any(event.get('type') == 'error' for event in events):
        raise RuntimeError(f'The Solar {name} stage did not return one successful session; see private logs.')
    session = ids.pop()
    receipt['session_id'] = session
    exported = subprocess.run([cli, 'session', 'export', session, '--standalone'],
                              cwd=ROOT, env=stage_env, capture_output=True, timeout=90)
    (stage_dir / 'session_export.json').write_bytes(exported.stdout)
    (stage_dir / 'export.stderr.log').write_bytes(exported.stderr)
    if exported.returncode:
        raise RuntimeError(f'Could not export the Solar {name} session for verification.')
    receipt['private_export_sha256'] = sha(stage_dir / 'session_export.json')
    record = json.loads(exported.stdout)
    assistant = [message for message in record['messages'] if message.get('type') == 'assistant']
    if not assistant:
        raise ValueError(f'No assistant response in the Solar {name} export.')
    final = assistant[-1]
    raw = ''.join(part.get('text', '') for part in final.get('content', []) if part.get('type') == 'text').encode('utf-8')
    (stage_dir / 'solar_response.txt').write_bytes(raw)
    receipt.update(raw_sha256=hashlib.sha256(raw).hexdigest(), finish=final.get('finish'),
                   response_models=[message.get('model') for message in assistant])
    verify_private_stage(ROOT, receipt)
    receipt['status'] = 'verified'
    save_manifest()
    return raw, record.get('info', {})


def draft_then_final(cli, run, timeout, workflow, digest_bytes, save_manifest):
    draft, _ = run_solar_stage(cli, run, 'draft', timeout, workflow, save_manifest)
    (ROOT / STAGE_RAW_PATHS['draft']).write_bytes(draft)
    diagnostics = json_bytes(draft_diagnostics(draft, digest_bytes))
    (ROOT / 'report/solar_draft_diagnostics.json').write_bytes(diagnostics)
    return run_solar_stage(cli, run, 'final', timeout, workflow, save_manifest)


def main():
    if __package__:
        from .generation_provenance import WORKFLOW_NAME, verify_workflow
    else:
        from generation_provenance import WORKFLOW_NAME, verify_workflow

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout', type=int, default=900, help='Timeout in seconds for each Solar stage.')
    args = parser.parse_args()
    report = ROOT / 'report'
    prior_outputs = ('solar_draft.txt', 'solar_draft_diagnostics.json', 'solar_content.json',
                     'solar_report.json', 'generation_manifest.json', 'private')
    if any((report / name).exists() for name in prior_outputs):
        raise ValueError('Start Solar authoring in a fresh staged project with no prior manuscript or state.')
    bundle = verified_input()
    rebuild_digest()
    digest = report / 'solar_evidence_digest.json'
    digest_bytes = digest.read_bytes()
    evidence = json.loads(digest_bytes)
    cli = cli_path()
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run = report / 'private' / stamp
    run.mkdir(parents=True)
    fixed_sources = [
        bundle, digest, *(ROOT / path for path in (COMPOSER_PATH, *COMPOSER_DEPENDENCIES)),
        *(ROOT / 'skill' / name for name in ('solar_request.md', 'solar_final_request.md', 'generation_provenance.py',
                                           'build_report_digest.py', 'report_issue_checks.py', 'SKILL.md', 'report_brief.md',
                                           'visualization_revision_brief.md')), ROOT / 'opencode.json', Path(__file__),
    ]
    workflow = {
        'name': WORKFLOW_NAME, 'planned_stages': ['draft', 'final'], 'model_attempts_started': 0, 'stages': [],
    }
    meta = {
        'schema_version': 1, 'status': 'started', 'started_at_utc': stamp, 'requested_model': MODEL,
        'official_model_documentation': 'https://console.upstage.ai/docs/models/solar-pro-4',
        'cli_documentation': 'https://opencode.ai/docs/cli/commands/',
        'opencode_version': subprocess.check_output([cli, '--version'], text=True).strip(),
        'input_hashes': {path.relative_to(ROOT).as_posix(): sha(path) for path in fixed_sources},
        'report_figure_paths': REPORT_FIGURES, 'model_version_pinned': False, 'workflow': workflow,
        'authorship_scope': ('Both stages use Solar Pro4. The final fresh Solar session authors the complete English '
                            'research manuscript after reviewing its same-trial draft against the frozen evidence. '
                            'Code supplies verified display metadata, source counts, neutral table titles, the technical '
                            'reproducibility footer, and citation and layout formatting. No prior trial is an input.'),
    }
    def save_manifest():
        receipt = run / 'generation_manifest.json'
        temporary = receipt.with_suffix('.tmp')
        temporary.write_bytes(json_bytes(meta))
        temporary.replace(receipt)

    save_manifest()
    try:
        raw, info = draft_then_final(cli, run, args.timeout, workflow, digest_bytes, save_manifest)
        final = workflow['stages'][-1]
        meta.update(session_id=final['session_id'], response_models=final['response_models'],
                    finish=final['finish'], private_run_directory=final['private_directory'],
                    private_export_sha256=final['private_export_sha256'], fresh_content_sha256=final['raw_sha256'],
                    tokens=info.get('tokens'), reported_cost_usd=info.get('cost'))
        content = json.loads(raw)
        doc = compose(content, evidence)
        validate_generated_content(content, doc, evidence)
        if any(sha(ROOT / name) != fingerprint for name, fingerprint in meta['input_hashes'].items()):
            raise ValueError('A verified generation input changed during Solar authoring.')
        (ROOT / STAGE_RAW_PATHS['final']).write_bytes(raw)
        meta.update(**composition_manifest(ROOT))
        verify_workflow(ROOT, meta, require_exports=True)
        destination = report / 'solar_report.json'
        destination.write_bytes(json_bytes(doc))
        (run / 'final' / 'solar_report.json').write_bytes(destination.read_bytes())
        meta.update(status='generated_pending_scientific_and_layout_review',
                    output_path=destination.relative_to(ROOT).as_posix(), output_sha256=sha(destination),
                    sections=len(doc['sections']), references=len(doc['references']))
        keys = ('status', 'requested_model', 'session_id', 'output_sha256', 'sections', 'references', 'tokens', 'reported_cost_usd')
        print(json.dumps({key: meta[key] for key in keys}, ensure_ascii=False), flush=True)
    except Exception as error:
        if workflow['stages'] and workflow['stages'][-1]['status'] == 'started':
            workflow['stages'][-1]['status'] = 'failed'
        meta.update(status='failed', error_type=type(error).__name__, error_summary=str(error))
        raise
    finally:
        save_manifest()
        if meta['status'].startswith('generated'):
            (report / 'generation_manifest.json').write_bytes(json_bytes(meta))


if __name__=='__main__':
    main()
