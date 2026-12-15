"""Select verified evidence facts and a fixed citation registry for Solar."""
import csv
from collections import Counter
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
if __package__:
    from .run_solar_report import REPORT_FIGURES
else:
    from run_solar_report import REPORT_FIGURES

ROOT=Path(__file__).resolve().parents[1]

ANALYSIS_SCOPE_FACTS = {
    'identity_correspondence': {
        'unit': 'selected INCB-to-PubChem identifiers',
        'check': 'crosswalk-to-returned InChIKey correspondence',
        'scope_limit': 'identity robustness to source exclusion was not tested',
        'source_tables': ['experiment/results/tables/identity_audit.csv'],
    },
    'strict_assay_eligibility': {
        'unit': 'activity records and, separately, matched contexts of individually assayed drugs',
        'check': 'strict filter applied to separate compound activity records',
        'scope_limit': 'no assay of a coadministration regimen is counted',
        'source_tables': ['experiment/results/tables/quantitative_filter_sensitivity.csv',
                          'experiment/results/tables/sensitivity_matched_contexts.csv'],
    },
    'screened_target_coverage': {
        'unit': 'shared screened target IDs for each drug pair',
        'check': 'coverage before and after exclusion of one study/document group within the ChEMBL extract',
        'scope_limit': 'all screened activity records, including inactive records; separate from the strict-eligible subset '
                       'and from deletion of databases in the integrated project',
        'source_tables': ['experiment/results/tables/leave_one_source_group_out.csv'],
        'exclusion_group': {
            'unit': 'within-ChEMBL study/document group',
            'key_precedence': ['PMID', 'DOI', 'ChEMBL document ID'],
        },
        'outcome_unit': 'shared screened target IDs for each drug pair',
    },
    'clinical_claim_support': {
        'unit': 'included evidence records supporting each clinical claim',
        'check': 'source-support availability after exclusion',
        'scope_limit': 'no new effect estimate or imputation',
        'source_tables': ['experiment/results/tables/clinical_claim_sensitivity.csv'],
    },
}

# These stored phrases include authoring instructions or internal field names.
# The source files and their hashes stay intact. The model receives evidence facts.
CLINICAL_LIMIT_PROJECTIONS = {
    'E13': (
        'Not a mixture study or human toxicity evidence; '
        'high experimental concentrations must not be extrapolated to human exposure.',
        'The data concern individual drugs in recombinant receptor assays and mice. '
        'The concentrations do not establish human exposure or toxicity.',
    ),
    'E17': (
        'Healthy volunteers and short follow-up; no genotype-stratified clinical outcomes. '
        'Do not pool with E16 as if the same patients or study.',
        'Healthy volunteers and short follow-up. The abstract does not report clinical outcomes by genotype. '
        'E16 and E17 are separate studies with different participants, so they do not yield a joint '
        'genotype-stratified clinical estimate.',
    ),
}
DESIGN_PLACEHOLDER_IDS = {f'E{i:02}' for i in range(6, 16)}
DESIGN_PLACEHOLDER = 'See source_locator; preserve the source-specific design and review scope.'
SENSITIVITY_TRANSFORMATION_PROJECTIONS = {
    'Sum per-drug record counts within each alternative profile.':
        'The record total for each alternative profile sums its per-drug record counts.',
    'Use one profile-level context count, never sum the repeated drug rows.':
        'Each context count belongs to one profile and is repeated on the source drug rows.',
    'Show every one-source-group exclusion; select and label the minimum for each pair.':
        'The plot shows every one-source-group exclusion and labels the minimum for each pair.',
}
FIGURE3_REVIEWED_SOURCE_FIELDS = (
    'review_scope', 'source_locator', 'citation_id', 'source_url', 'endpoint', 'finding', 'limitation',
)
# Adjudicated E01 abstract and E03 label section 7.2 projections from the
# frozen clinical evidence. A source change needs renewed review.
FIGURE3_REVIEWED_SOURCE_HASHES = {
    'E01': '21d574c496771e0dc11b9d3ea5fbf48f877bf260bbb11e62e49975152a992939',
    'E03': 'cb6632c10e1de39c68479da62fb5f0111a82dfde5ea359c44c53927cb6245b31',
}


def measurement_facts(rows):
    """Present reported uncertainty separately from the curation directive."""
    directive = 'CI/SD not supplied in abstract; do not invent error bars'
    factual_limit = 'Confidence intervals and standard deviations were not reported in the included abstract.'
    return [
        dict(row, uncertainty=factual_limit) if row['uncertainty'] == directive else row
        for row in rows
    ]


def report_facts(summary, identity, activity_audit, clinical):
    counts = summary['counts']
    external_partner, = {
        row['entity_key'] for row in identity if row['role'] == 'psychiatric_drug_partner'
    }
    e01, = [row for row in clinical if row['evidence_id'] == 'E01']
    return {
        'ot_ids': {
            'queried': counts['ocd_queried_ensembl_ids'],
            'matched': counts['ocd_matched_ensembl_ids'],
            'no_return': counts['ocd_ensembl_ids_without_returned_association'],
        },
        'strict_filter': summary['strict_activity_filter'],
        'e01_design': {'evidence_id': e01['evidence_id'], 'comparison_design': e01['comparison_design']},
        'identity_scope': {
            'incb_pubchem': sorted({row['entity_key'] for row in identity
                                    if row['incb_ids_code'] and row['source_key_matches_live'] == 'yes'}),
            'chembl': sorted({row['drug'] for row in activity_audit if int(row['all_human_target_BF_records']) > 0}),
            'external_partner': external_partner,
        },
    }


def pubchem_form_scope(pubchem, identity):
    """Confirm form coverage in this extract against the existing identity audit."""
    captured = {row['cid']: row for row in pubchem}
    if len(pubchem) != 8 or len(captured) != 8 or any(re.fullmatch(r'[1-9][0-9]*', cid) is None for cid in captured):
        raise ValueError('The PubChem extract must contain eight unique CIDs.')
    audited = {row['entity_key']: row for row in identity}
    audited_cids = {row['cid'] for row in identity}
    anchors = {'alprazolam', 'codeine', 'diazepam', 'lorazepam', 'methadone', 'methylphenidate'}
    if len(identity) != 7 or len(audited_cids) != 7 or audited.keys() != anchors | {'fluvoxamine'}:
        raise ValueError('PubChem form coverage needs seven unique audited entities and CIDs.')
    for name, row in audited.items():
        compound = captured.get(row['cid'], {})
        if (compound.get('input_name') != name or not row['inchikey']
                or compound.get('inchikey') != row['inchikey']):
            raise ValueError(f'The PubChem name or full InChIKey differs from the {name} identity audit.')
        if name in anchors and (not row['incb_ids_code'] or row['role'] == 'psychiatric_drug_partner'
                                or row['source_key_matches_live'] != 'yes' or row['source_inchikey'] != row['inchikey']):
            raise ValueError(f'The selected {name} anchor needs a verified classroom crosswalk identity.')
    partner = audited['fluvoxamine']
    classroom_fields = ('incb_ids_code', 'incb_schedule', 'source_sheet', 'source_row', 'source_pdf_page')
    if (partner['cid'] != '5324346' or partner['inchikey'] != 'CJOFXWAVKWHTFT-XSFVSMFZSA-N'
            or partner['role'] != 'psychiatric_drug_partner' or any(partner[key] for key in classroom_fields)
            or partner['source_file'] != 'https://pubchem.ncbi.nlm.nih.gov/compound/5324346'
            or partner['source_key_matches_live'] != 'not_applicable_external_partner'):
        raise ValueError('The fluvoxamine free form must be the separate external partner.')
    salt_cid = '9560989'
    salt = captured.get(salt_cid, {})
    if (set(captured) - audited_cids != {salt_cid} or salt.get('input_name') != 'fluvoxamine maleate'
            or salt.get('inchikey') != 'LFMYNZPAVPMEGP-PIDGMYBPSA-N'):
        raise ValueError('Only the verified fluvoxamine maleate record may supplement the audited identities.')
    return {'incb_anchor_count': len(anchors), 'captured_forms_per_anchor': 1, 'pubchem_records': len(captured),
            'external_partner': 'fluvoxamine', 'external_partner_forms': {'free_form': partner['cid'], 'maleate_salt': salt_cid}}


def chembl_form_coverage(molecules, form_coverage, activity_audit, total):
    """Bind form-specific activity counts to verified ChEMBL parent identities."""
    by_source = {r['molecule_chembl_id']: r for r in molecules}
    coverage_ids = {r['source_molecule'] for r in form_coverage}
    if len(molecules) != 4 or len(form_coverage) != 4 or len(by_source) != 4 or set(by_source) != coverage_ids:
        raise ValueError('ChEMBL activity coverage must match four distinct verified source forms.')

    result = []
    per_parent = Counter()
    for row in form_coverage:
        source = row['source_molecule']
        parent = row['parent_molecule']
        molecule = by_source[source]
        identity = molecule['identity_status']
        parent_row = by_source.get(parent)
        if (identity != 'exact_full_inchikey_match' or molecule['chembl_parent_chembl_id'] != parent
                or parent_row is None or parent_row['chembl_parent_chembl_id'] != parent):
            raise ValueError(f'ChEMBL identity or parent link disagrees for {source}.')
        drug = parent_row['pref_name'].lower()
        if source == parent:
            form = 'free form' if drug == 'fluvoxamine' else 'captured form'
        elif drug == 'fluvoxamine' and molecule['pref_name'].lower() == 'fluvoxamine maleate':
            form = 'maleate'
        else:
            raise ValueError(f'ChEMBL source form is unexpected for {source}.')
        count = int(row['activity_records'])
        if count <= 0:
            raise ValueError(f'ChEMBL activity count must be positive for {source}.')
        per_parent[drug] += count
        result.append({'source_molecule': source, 'parent_molecule': parent, 'drug': drug, 'form': form,
                       'activity_records': count, 'identity_status': identity})

    expected = {r['drug']: int(r['all_human_target_BF_records']) for r in activity_audit}
    if (len(activity_audit) != 3 or set(expected) != {'diazepam', 'lorazepam', 'fluvoxamine'}
            or per_parent != expected or sum(per_parent.values()) != total):
        raise ValueError('ChEMBL activity counts disagree with the parent-drug audit or total.')
    return result


def reviewed_figure3_source(clinical, evidence):
    matching = [row for row in clinical if row['evidence_id'] == evidence]
    if len(matching) != 1:
        raise ValueError(f'Expected one reviewed clinical evidence record for {evidence}.')
    projection = {field: matching[0][field] for field in FIGURE3_REVIEWED_SOURCE_FIELDS}
    serialized = json.dumps(projection, sort_keys=True, separators=(',', ':')).encode('utf-8')
    if hashlib.sha256(serialized).hexdigest() != FIGURE3_REVIEWED_SOURCE_HASHES[evidence]:
        raise ValueError(f'Figure 3 review scope or source provenance changed for {evidence}.')
    return projection


def figure3_source_scope(clinical):
    """Record the limits of the E01 abstract and E03 label excerpts reviewed."""
    result = {}
    for evidence in FIGURE3_REVIEWED_SOURCE_HASHES:
        projection = reviewed_figure3_source(clinical, evidence)
        result[evidence] = {
            **{field: projection[field] for field in ('review_scope', 'source_locator', 'citation_id')},
            'clinical_harm_incidence_estimate_available_in_reviewed_source': False,
            'whole_study_measurement': 'unknown',
        }
    return result


def clinical_comparison_scope(clinical):
    """Project the adjudicated statistic of the included E01 abstract without adding a measurement."""
    reviewed = reviewed_figure3_source(clinical, 'E01')
    return {'E01': {
        **{field: reviewed[field] for field in ('citation_id', 'review_scope', 'source_locator', 'source_url')},
        'reported_comparison': 'between-condition comparison of parent-drug geometric mean peak concentrations',
        'reported_result': 'did not differ significantly',
        'ratio_test_reported_in_reviewed_source': False,
        'whole_study_test_method': 'unknown',
    }}


def genotype_reporting_scope(clinical, registry):
    """Separate reporting in the reviewed extract from study-wide knowledge."""
    expected = {
        'E01': ('not_reported', '7955810', 8, '1', 'abstract_checked',
                'Abstract: control versus concurrent fluvoxamine'),
        'E03': ('not_reported', '', 12, '15', 'full_label_section_checked', 'SPL section 7.2 / Lorazepam'),
        'E16': ('yes', '12698310', 23, '5', 'abstract_checked',
                'Abstract: within-patient monotherapy and coadministration observations'),
        'E17': ('not_reported', '8005185', 60, '2', 'abstract_checked',
                'Abstract: three parallel groups, repeated administration'),
    }
    selected = [row for row in clinical if row['evidence_id'] in expected]
    by_id = {row['evidence_id']: row for row in selected}
    if len(selected) != len(expected) or by_id.keys() != expected.keys():
        raise ValueError('Genotype reporting scope requires four unique clinical rows: E01, E03, E16 and E17.')
    citations = {item['id']: item for item in registry}
    if len(citations) != len(registry):
        raise ValueError('Genotype reporting scope requires unique registry citation IDs.')
    result = {}
    for evidence_id, (status, pmid, n, citation_id, scope, locator) in expected.items():
        row = by_id[evidence_id]
        if pmid:
            study_id, url = f'PMID:{pmid}', f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/'
        else:
            # This key identifies the label-described group. Its original publication is unknown.
            study_id = 'DailyMed:lorazepam_N12'
            url = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae'
        source = {'genotype_measured': status, 'pmid': pmid, 'n': str(n), 'citation_id': citation_id,
                  'review_scope': scope, 'source_locator': locator, 'source_url': url, 'independence_group': study_id}
        if any(row.get(key) != value for key, value in source.items()):
            raise ValueError(f'{evidence_id} genotype reporting or reviewed source metadata differs from the curated scope.')
        cited = citations.get(citation_id, {})
        if cited.get('url') != url or cited.get('pmid', '') != pmid:
            raise ValueError(f'{evidence_id} citation differs from the reviewed genotype source.')
        del source['independence_group']
        result[evidence_id] = {**source, 'study_id': study_id, 'n': n,
                               'whole_study_genotype_measurement': 'observed' if status == 'yes' else 'unknown'}
    return result


def figure_endpoint_ownership(clinical, measurements, ratios, registry, alprazolam, matrix):
    """Join displayed endpoint types to their checked measurement and study sources."""
    ids = {'E01', 'E03', 'E16', 'E17'}
    clinical_rows = [row for row in clinical if row['evidence_id'] in ids]
    studies = {row['evidence_id']: row for row in clinical_rows}
    citations = {item['id']: item for item in registry}
    if len(clinical_rows) != len(ids) or studies.keys() != ids or len(citations) != len(registry):
        raise ValueError('Figure endpoint ownership needs unique clinical evidence and citation IDs.')

    def study(evidence_id):
        row = studies[evidence_id]
        cited = citations.get(row['citation_id'], {})
        if cited.get('url') != row['source_url'] or cited.get('pmid', '') != row['pmid']:
            raise ValueError(f'Figure source citation differs for {evidence_id}.')
        if row['pmid'] and row['independence_group'] != f"PMID:{row['pmid']}":
            raise ValueError(f'Figure source study identity differs for {evidence_id}.')
        return {'study_id': row['independence_group'], 'pmid': row['pmid'], 'n': int(row['n']),
                'source_url': row['source_url'], 'endpoint': row['endpoint'], 'review_scope': row['review_scope'],
                'citation_id': row['citation_id']}

    primary, comparator = (study(e) for e in ('E01', 'E03'))
    if (primary['study_id'] != 'PMID:7955810' or primary['n'] != 8
            or comparator['pmid'] or comparator['study_id'] != 'DailyMed:lorazepam_N12' or comparator['n'] != 12):
        raise ValueError('Figure 3 requires the E01 numerical study and a separate label-described E03 group.')
    measure_ids = {'M01', 'M02'}
    original_measures = {row['measure_id']: row for row in measurements}
    plotted_measures = {row['measure_id']: row for row in ratios}
    if (len(original_measures) != len(measurements) or len(plotted_measures) != len(ratios)
            or original_measures.keys() != measure_ids or plotted_measures.keys() != measure_ids):
        raise ValueError('Figure 3 requires unique plotted and curated M01 and M02 measurements.')
    expected_endpoints = {'M01': 'apparent oral clearance', 'M02': 'elimination half-life'}
    numeric_points = []
    for measure_id, endpoint in expected_endpoints.items():
        original, plotted = original_measures[measure_id], plotted_measures[measure_id]
        fields = ('evidence_id', 'study_id', 'drug', 'endpoint', 'baseline', 'coadministration', 'units',
                  'summary_statistic', 'n', 'published_p')
        if (any(original[key] != plotted[key] for key in fields)
                or (original['evidence_id'], original['study_id'], original['endpoint'], int(original['n']))
                != ('E01', primary['study_id'], endpoint, primary['n'])
                or plotted['summary_statistic'] != 'reported mean'
                or plotted['is_individual_patient_data'].casefold() != 'false'):
            raise ValueError(f'Figure 3 {measure_id} is not the checked E01 reported-mean measurement.')
        try:
            baseline = Decimal(original['baseline'])
            coadministration = Decimal(original['coadministration'])
            actual_ratio = Decimal(plotted['ratio_of_reported_means'])
            if (not all(x.is_finite() and x > 0 for x in (baseline, coadministration, actual_ratio))
                    or actual_ratio != Decimal(format(coadministration / baseline, '.10g'))):
                raise ValueError(f'Figure 3 calculated mean ratio differs for {measure_id}.')
        except InvalidOperation as error:
            raise ValueError(f'Figure 3 input values are invalid for {measure_id}.') from error
        numeric_points.append({'measure_id': measure_id, 'endpoint': endpoint, 'evidence_id': 'E01',
                               'study_id': primary['study_id'], 'ratio_of_reported_means': plotted['ratio_of_reported_means']})

    endpoint_ids = {'pair_pk': ['E16', 'E17'], 'psychomotor': ['E17'], 'genotype_pk_variability': ['E16']}
    projected_studies = {evidence_id: study(evidence_id) for evidence_id in ('E16', 'E17')}
    comparable = {evidence_id: {key: value for key, value in context.items() if key != 'citation_id'}
                  for evidence_id, context in projected_studies.items()}
    if alprazolam != {'endpoints': endpoint_ids, 'studies': comparable}:
        raise ValueError('Figure 5 endpoint ownership differs from the two verified study sources.')
    plotted_rows = [row for row in matrix if row['drug'] == 'alprazolam']
    if len(plotted_rows) != 1 or plotted_rows[0]['evidence_ids'].split(';') != list(projected_studies):
        raise ValueError('Figure 5 matrix requires one jointly attributed alprazolam row.')
    plot_keys = {'direct_pair_PK': ('pair_pk', r'observed_change_(E\d+)_and_(E\d+)'),
                 'direct_pair_cognition': ('psychomotor', r'psychomotor_change_(E\d+)'),
                 'drug_specific_PGx': ('genotype_pk_variability', r'pair_PK_genotype_measured_(E\d+)'),
                 'exact_pair_genotype_outcome': ('genotype_pk_variability', r'PK_variability_only_(E\d+)')}
    for column, (key, pattern) in plot_keys.items():
        match = re.fullmatch(pattern, plotted_rows[0][column])
        if match is None or list(match.groups()) != endpoint_ids[key]:
            raise ValueError(f'Figure 5 displayed source ownership differs in {column}.')
    return {
        REPORT_FIGURES[2]: {'ratio_endpoints': numeric_points,
                            'qualitative_comparator': {'evidence_id': 'E03', 'study_id': comparator['study_id'],
                                                       'citation_id': comparator['citation_id'],
                                                       'review_scope': comparator['review_scope'],
                                                       'underlying_publication_identified': False},
                            'studies': {'E01': primary, 'E03': comparator}},
        REPORT_FIGURES[4]: {'endpoints': alprazolam['endpoints'], 'studies': projected_studies},
    }


def analysis_scope_facts(summary, audit, profiles, profile_counts, leaveout):
    """Audit the input populations of strict matching and full-screen exclusions."""
    counts = summary['counts']
    screened = sum(int(row['all_human_target_BF_records']) for row in audit)
    audit_strict = {row['drug']: int(row['quantitative_eligible']) for row in audit}
    strict = [row for row in profiles if row['profile'] == 'strict_primary']
    profile_strict = {row['drug']: int(row['records']) for row in strict}
    retained = sum(profile_strict.values())
    contexts = int(profile_counts['strict_primary'])
    if (len(audit_strict) != len(audit) or len(profile_strict) != len(strict) or profile_strict != audit_strict
            or (screened, retained, contexts) != (counts['human_target_BF_activities'],
                counts['quantitative_eligible_records'], counts['matched_multi_drug_assay_contexts'])):
        raise ValueError('Strict context and activity audit populations disagree.')
    if {row['scope'] for row in leaveout} != {'all_screened_targets_including_inactive'}:
        raise ValueError('Source-group exclusions must use all screened activity records, including inactive records.')
    if any(not re.fullmatch(r'(?:PMID:\d+|DOI:\S+|DOCUMENT:CHEMBL\d+)', row['excluded_source_group'])
           for row in leaveout):
        raise ValueError('Source-group exclusions must identify a PMID, DOI or ChEMBL document group.')
    scope = {name: dict(facts) for name, facts in ANALYSIS_SCOPE_FACTS.items()}
    scope['strict_assay_eligibility']['input_population'] = {
        'human_target_activity_records': screened,
        'strict_eligible_records': retained,
        'aligned_individual_assay_contexts': contexts,
    }
    scope['strict_assay_eligibility']['count_units'] = {
        'human_target_activity_records': 'activity records',
        'strict_eligible_records': 'activity records',
        'aligned_individual_assay_contexts': 'matched assay contexts',
    }
    scope['screened_target_coverage']['input_population'] = {
        'source_database': 'ChEMBL',
        'human_target_activity_records': screened,
        'inactive_records_included': True,
        'source_exclusions': len(leaveout),
    }
    return scope


def build_digest():
    verification=json.loads((ROOT/'experiment/results/verification.json').read_text(encoding='utf-8'))
    if verification.get('pass') is not True:
        raise ValueError('Run the analysis verification first.')
    used={}
    def bind_verified_source(rel):
        path=ROOT/rel
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if verification['verified_artifacts'].get(rel)!=digest:
            raise ValueError('Source differs from verification: '+rel)
        used[rel]=digest
        return path
    def rows(rel,fields=None):
        path=bind_verified_source(rel)
        with path.open(encoding='utf-8-sig',newline='') as f:
            content=list(csv.DictReader(f))
        return [{k:row[k] for k in fields} for row in content] if fields else content
    bind_verified_source('experiment/analyze.py')
    summary=json.loads(bind_verified_source('experiment/results/analysis_summary.json').read_text(encoding='utf-8'))
    literature=rows('data/processed/literature_metadata.csv',['pmid','title','publication_date','journal','doi','source_url'])
    registry=[]
    for n,paper in enumerate(literature,1):
        registry.append({'id':str(n),'pmid':paper['pmid'],
                         'text':f"{paper['title']} {paper['journal']}. {paper['publication_date']}. PMID {paper['pmid']}."+(f" DOI: {paper['doi']}." if paper['doi'] else ''),
                         'url':paper['source_url']})
    sources=[
        ('DailyMed: fluvoxamine maleate tablets, SPL set 35b377d9-5b7a-4d8e-b6c1-4291d02f5dae; sections 1.1, 5.8, 7.1, 7.2 and 14.1.','https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae'),
        ('NIH/NLM PubChem. PUG REST: selected compound identity records.','https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest'),
        ('EMBL-EBI ChEMBL. Data API; release 37, selected molecule, assay, target, activity and document records.','https://www.ebi.ac.uk/chembl/api/data/docs'),
        ('UniProt. API queries; selected reviewed human protein records.','https://www.uniprot.org/help/api_queries'),
        ('Reactome. Content Service; selected UniProt-to-pathway memberships.','https://reactome.org/ContentService/'),
        ('Open Targets Platform. GraphQL API; direct OCD evidence for MONDO_0008114.','https://platform-docs.opentargets.org/data-access/graphql-api'),
        ('ClinPGx. API: selected drug-gene summary annotations.','https://api.clinpgx.org/openapi.json'),
        ('CPIC. Data API documentation: pair records.','https://github.com/cpicpgx/cpic-data/wiki#pair'),
        ('INCB. Green List, 36th edition, 2025; supplied classroom INCB-PubChem crosswalk.','https://www.incb.org/incb/en/psychotropics/green-list.html'),
        ('INCB. Yellow List, 65th edition, July 2026; supplied classroom INCB-PubChem crosswalk.','https://www.incb.org/incb/en/narcotic-drugs/Yellowlist/yellow-list.html'),
        ('NCBI/NLM. Entrez Programming Utilities Help: EFetch retrieval of PubMed records by PMID in XML.','https://www.ncbi.nlm.nih.gov/sites/books/NBK25499/')]
    for title,url in sources:
        registry.append({'id':str(len(registry)+1),'text':title,'url':url})
    pmids={x['pmid']:x['id'] for x in registry if x.get('pmid')}
    clinical=rows('data/curated/clinical_evidence.csv')
    for item in clinical:
        item['citation_id']='15' if 'dailymed.nlm.nih.gov' in item['source_url'] else pmids.get(item['pmid'],'')
        evidence_id = item['evidence_id']
        if evidence_id in CLINICAL_LIMIT_PROJECTIONS:
            original, factual_limit = CLINICAL_LIMIT_PROJECTIONS[evidence_id]
            if item['limitation'] == original:
                item['limitation'] = factual_limit
        if evidence_id in DESIGN_PLACEHOLDER_IDS and item['comparison_design'] == DESIGN_PLACEHOLDER:
            item['comparison_design'] = ''
    tables={}
    selected=['candidate_screen','clinical_measurements','mechanistic_edges']
    for name in selected:
        tables[name]=rows('data/curated/'+name+'.csv')
    identity=rows('experiment/results/tables/identity_audit.csv')
    pubchem_forms = pubchem_form_scope(rows('data/processed/public_pubchem.csv', ['cid', 'input_name', 'inchikey']), identity)
    identity_fields=[
        'entity_key','incb_ids_code','incb_schedule','source_pdf_page','source_row','cid','inchikey',
        'identity_status','lookup_date_utc','source_key_matches_live']
    tables['identity']=[{key: row[key] for key in identity_fields} for row in identity]
    for name in ['source_coverage','source_form_coverage','activity_filter_audit','activity_status_counts',
                 'quantitative_filter_sensitivity','clinical_claim_sensitivity','clinical_evidence_matrix',
                 'clinical_measurement_ratios','pgx_evidence_map','psychiatric_association_scores','psychiatric_evidence_sources']:
        tables[name]=rows('experiment/results/tables/'+name+'.csv')
    molecules = rows('data/processed/public_molecules.csv',
                     ['molecule_chembl_id', 'pref_name', 'chembl_parent_chembl_id', 'identity_status'])
    chembl_total, = [int(row['records']) for row in tables['source_coverage'] if row['source'] == 'ChEMBL']
    if chembl_total != summary['counts']['human_target_BF_activities']:
        raise ValueError('ChEMBL activity total disagrees with the analysis summary.')
    tables['chembl_form_coverage'] = chembl_form_coverage(
        molecules, tables['source_form_coverage'], tables['activity_filter_audit'], chembl_total)
    for name in ('clinical_measurements', 'clinical_measurement_ratios'):
        tables[name] = measurement_facts(tables[name])
    linkage=rows('experiment/results/tables/protein_disease_identifier_links.csv')
    tables['protein_disease_identifier_links']=linkage
    linkage_sources={
        'data/processed/public_uniprot.csv', 'data/processed/public_ot_associations.csv',
        'data/provenance/public_retrieval_summary.json', 'data/provenance/public_requests.jsonl',
    }
    linkage_sources.update(row[key] for row in linkage for key in ('uniprot_raw_path','ot_query_raw_path'))
    for rel in sorted(linkage_sources):
        bind_verified_source(rel)
    paths=rows('experiment/results/tables/chemical_gene_pathway_links.csv')
    tables['concrete_path_examples']=[r for r in paths if r['pathway_id']=='R-HSA-211981']
    loo=rows('experiment/results/tables/leave_one_source_group_out.csv')
    # Keep the minimum-coverage and baseline information for each screened pair.
    pairs=sorted({(r['drug_a'],r['drug_b']) for r in loo})
    tables['source_exclusion_examples']=[min([r for r in loo if (r['drug_a'],r['drug_b'])==pair],key=lambda r:int(r['remaining_shared_targets'])) for pair in pairs]
    tables['sensitivity_matched_contexts']=rows('experiment/results/tables/sensitivity_matched_contexts.csv')
    # Context counts belong to a filter PROFILE, not to each listed drug.
    # Project them into separate tables so a repeated profile count cannot be
    # mistaken for per-drug membership. Preserve the original source values.
    profiles=tables['quantitative_filter_sensitivity']
    counts={}
    for row in profiles:
        previous=counts.setdefault(row['profile'],row['multi_drug_contexts_in_profile'])
        if previous!=row['multi_drug_contexts_in_profile']:
            raise ValueError('Inconsistent profile-level context counts.')
    tables['profile_context_counts']=[{'profile':p,'matched_contexts':count} for p,count in counts.items()]
    tables['quantitative_filter_sensitivity']=[{k:v for k,v in r.items() if k!='multi_drug_contexts_in_profile'} for r in profiles]
    members={}
    for row in tables['sensitivity_matched_contexts']:
        key=tuple(row[k] for k in ['profile','assay_chembl_id','target_chembl_id','standard_type','standard_units','study_key'])
        members.setdefault(key,set()).add(row['drug'])
    tables['shared_context_members']=[dict(zip(['profile','assay_chembl_id','target_chembl_id','standard_type','standard_units','study_key'],key),
                                          member_drugs=sorted(drugs)) for key,drugs in members.items()]
    for profile,count in counts.items():
        if sum(key[0]==profile for key in members)!=int(count):
            raise ValueError('Shared context membership disagrees with the profile count.')
    tables['metabolic_gene_edges']=rows('experiment/results/tables/metabolic_gene_edges.csv')
    # Validate and retain the exact supplemental figure inputs/outputs. These
    # figures are built from already-verified tables, without new observations.
    extra_figures=[]
    figure_dir=ROOT/'experiment/visualization_v2/output'
    for manifest_name,image_name in [('lineage_manifest.json','08_evidence_lineage.png'),
                                     ('sensitivity_manifest.json','07_data_selection_sensitivity.png')]:
        manifest_path=figure_dir/manifest_name
        info=json.loads(manifest_path.read_text(encoding='utf-8'))
        used[manifest_path.relative_to(ROOT).as_posix()]=hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        scripts=info.get('build_script',{}) if manifest_name=='lineage_manifest.json' else {
            'experiment/visualization_v2/build_sensitivity.py':info['code_sha256']}
        for rel,digest in scripts.items():
            if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=digest:
                raise ValueError('Supplemental figure build script changed: '+rel)
            used[rel]=digest
        for rel,digest in info['input_sha256'].items():
            if verification['verified_artifacts'].get(rel)!=digest or hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=digest:
                raise ValueError('Supplemental figure source differs from verification: '+rel)
            used[rel]=digest
        output_paths=set()
        for name,digest in info['output_sha256'].items():
            path=ROOT/name if '/' in name else figure_dir/name
            if not path.resolve().is_relative_to(figure_dir.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                raise ValueError('Supplemental figure output changed: '+name)
            used[path.relative_to(ROOT).as_posix()]=digest
            output_paths.add(path.resolve())
        required=[image_name,'lineage_sources.csv' if manifest_name=='lineage_manifest.json' else 'source_exclusion_summary.csv']
        if not {(figure_dir/name).resolve() for name in required}.issubset(output_paths):
            raise ValueError('Supplemental manifest omits a consumed image or source table: '+manifest_name)
        if manifest_name == 'sensitivity_manifest.json':
            info['transformations'] = [
                SENSITIVITY_TRANSFORMATION_PROJECTIONS.get(detail, detail)
                for detail in info['transformations']
            ]
            info['rendering'].pop('report_layout_note', None)
        extra_figures.append({'path':(figure_dir/image_name).relative_to(ROOT).as_posix(),'manifest':info})
    for name in ['source_exclusion_summary','lineage_sources']:
        with (figure_dir/(name+'.csv')).open(encoding='utf-8-sig',newline='') as source:
            tables[name]=list(csv.DictReader(source))
    manifest=json.loads(bind_verified_source('experiment/results/figure_manifest.json').read_text(encoding='utf-8'))
    for path, table in ((REPORT_FIGURES[2], 'clinical_measurement_ratios'), (REPORT_FIGURES[4], 'clinical_evidence_matrix')):
        matching = [figure for figure in manifest['figures'] if figure['path'] == path]
        if len(matching) != 1 or matching[0]['source_table'] != f'experiment/results/tables/{table}.csv':
            raise ValueError(f'Unexpected plotted source table for {path}.')
    endpoint_ownership = figure_endpoint_ownership(
        clinical, tables['clinical_measurements'], tables['clinical_measurement_ratios'], registry,
        summary['alprazolam_endpoint_ownership'], tables['clinical_evidence_matrix'],
    )
    return {'status':'REPORT_READY','selection_method':'Verified rows and columns selected; profile counts deduplicated, matching context members grouped, and selected presentation directions projected as factual source scope. No empirical estimates changed.',
         'source_hashes':used,'instructions':[(ROOT/'skill/SKILL.md').read_text(encoding='utf-8'),(ROOT/'skill/report_brief.md').read_text(encoding='utf-8'),(ROOT/'skill/visualization_revision_brief.md').read_text(encoding='utf-8')],
         'report_figure_paths':REPORT_FIGURES,'additional_figures':extra_figures,
         'citation_registry':registry,'clinical_evidence':clinical,'tables':tables,'figures':manifest['figures'],
         'analysis_summary':summary,
         'analysis_scope_facts':analysis_scope_facts(summary, tables['activity_filter_audit'], profiles, counts, loo),
         'figure3_source_scope':figure3_source_scope(clinical),
         'clinical_comparison_scope':clinical_comparison_scope(clinical),
         'genotype_reporting_scope':genotype_reporting_scope(clinical, registry),
         'figure_endpoint_ownership':endpoint_ownership,
         'pubchem_form_scope':pubchem_forms,
         'report_facts':report_facts(summary, identity, tables['activity_filter_audit'], clinical),
         'source_cautions':{'INCB':'373 classroom list rows: Yellow 197 + Green 176. The classroom crosswalk supplied the six INCB anchors. '
                                  'PubChem separately supplied the identity of external fluvoxamine (CID 5324346).',
            'PubChem':'The extract contains one captured record per selected INCB anchor. The external fluvoxamine partner appears as free form and maleate.',
            'ChEMBL':'Fluvoxamine free form CHEMBL814 (93 activities) and maleate CHEMBL1409 (54) remain distinguishable; maleate maps to parent CHEMBL814.',
            'Reactome':'19 protein-pathway membership rows are not necessarily 19 distinct pathways; membership is not activation.',
            'CPIC':'Pair records list drug–gene pairs and recorded evidence fields. Clinical actionability requires evidence from the applicable guideline.',
            'DailyMed':'Four curated evidence records (E02/E03/E14/E15) from one fluvoxamine product label. These are not four labels or exactly four unique sections. E02 retells E01.',
            'OCD':'Clinical-precedence evidence can reuse drug-target/indication information and is not independent disease-causal evidence. Missing sources remain missing.'}}


def main():
    out = build_digest()
    path=ROOT/'report/solar_evidence_digest.json'
    path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'path':path.relative_to(ROOT).as_posix(),'bytes':path.stat().st_size,'references':len(out['citation_registry']),'source_tables':len(out['source_hashes'])}))


if __name__=='__main__':
    main()
