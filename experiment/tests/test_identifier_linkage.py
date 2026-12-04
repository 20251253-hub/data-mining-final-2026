"""Keep identity links grounded in returned Ensembl IDs and source rows."""

import json
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from experiment.analyze import OCD_DISEASE_ID, protein_disease_identifier_links
from experiment import verify as verify_analysis
from skill.prepare_solar_input import is_verifiable_path, verification_issues


MATCHED = 'ENSG00000100197'
ALTERNATE = 'ENSG00000275211'
QUERY = {'source_request': 'assoc-request', 'raw_path': 'data/raw/public/opentargets/example.json'}


def protein(accession='P10635', symbol='CYP2D6', ids=(MATCHED + '.24',)):
    return {
        'accession': accession, 'gene_symbol': symbol, 'ensembl_gene_ids': json.dumps(ids),
        'source_request': 'protein-request', 'raw_path': 'data/raw/public/uniprot/example.json',
    }


def association(gene_id=MATCHED, symbol='CYP2D6', disease=OCD_DISEASE_ID, scope='direct_only'):
    return {
        'gene_symbol': symbol, 'ensembl_gene_id': gene_id, 'disease_id': disease,
        'association_scope': scope, 'datasource_scores': '[{"id":"europepmc","score":0.21}]',
        **QUERY,
    }


class ProteinDiseaseIdentifierLinkageTests(unittest.TestCase):
    def links(self, proteins, associations, queried=(MATCHED, ALTERNATE)):
        return protein_disease_identifier_links(
            pd.DataFrame(proteins),
            pd.DataFrame(associations, columns=association()),
            set(queried),
            QUERY,
        )

    def test_versioned_id_matches_and_other_xref_remains_visible(self):
        linked, missing = self.links(
            [protein(ids=(MATCHED + '.24', ALTERNATE + '.4'))], [association()],
        ).to_dict('records')
        self.assertEqual(linked['ensembl_gene_id_stable'], MATCHED)
        self.assertEqual(linked['uniprot_ensembl_gene_id_raw'], MATCHED + '.24')
        self.assertEqual(linked['ot_ensembl_gene_id_raw'], MATCHED)
        self.assertEqual(linked['uniprot_csv_row'], 2)
        self.assertEqual(json.loads(linked['ot_association_csv_rows']), [2])
        self.assertEqual(linked['link_status'], 'matched_stable_id')
        self.assertEqual(linked['association_channel_count'], 1)
        self.assertEqual(linked['uniprot_accession_stable_id_count'], 2)
        self.assertEqual(missing['ensembl_gene_id_stable'], ALTERNATE)
        self.assertEqual(missing['link_status'], 'no_returned_association')
        self.assertEqual(missing['association_channel_count'], '')
        self.assertEqual(missing['ot_query_request'], QUERY['source_request'])

    def test_symbol_identity_alone_cannot_join_distinct_ensembl_ids(self):
        row = self.links([protein()], [association(gene_id=ALTERNATE)]).iloc[0]
        self.assertEqual(row.link_status, 'no_returned_association')
        self.assertEqual(row.ot_association_row_count, 0)
        self.assertEqual(row.association_channel_count, '')

    def test_stable_id_with_conflicting_symbol_is_not_an_accepted_link(self):
        row = self.links([protein()], [association(symbol='DISAGREES')]).iloc[0]
        self.assertEqual(row.link_status, 'gene_symbol_mismatch')
        self.assertEqual(row.ot_gene_symbol, 'DISAGREES')
        self.assertEqual(json.loads(row.ot_association_csv_rows), [2])
        self.assertEqual(row.association_channel_count, '')

    def test_duplicate_association_rows_are_audited_without_selecting_one(self):
        row = self.links([protein()], [association(), association(gene_id=MATCHED + '.2')]).iloc[0]
        self.assertEqual(row.link_status, 'ambiguous_ot_association')
        self.assertEqual(row.ot_association_row_count, 2)
        self.assertEqual(json.loads(row.ot_association_csv_rows), [2, 3])
        self.assertEqual(row.ot_ensembl_gene_id_raw, '')
        self.assertEqual(row.association_channel_count, '')

    def test_conflicting_uniprot_accessions_remain_ambiguous(self):
        rows = self.links([protein(), protein(accession='Q12345', symbol='DISAGREES')], [association()])
        self.assertEqual(rows.link_status.tolist(), ['ambiguous_uniprot_stable_id'] * 2)
        self.assertEqual(rows.association_channel_count.tolist(), ['', ''])

    def test_missing_and_malformed_cross_references_remain_distinct(self):
        rows = self.links(
            [protein(ids=()), protein(accession='Q12345', ids=(MATCHED + '.24.extra',))],
            [association()],
        )
        self.assertEqual(rows.link_status.tolist(), ['missing_uniprot_ensembl_id', 'invalid_uniprot_ensembl_id'])
        self.assertEqual(rows.uniprot_ensembl_gene_id_raw.tolist(), ['', MATCHED + '.24.extra'])
        self.assertEqual(rows.association_channel_count.tolist(), ['', ''])

    def test_other_disease_or_indirect_rows_do_not_establish_an_ocd_link(self):
        row = self.links(
            [protein()], [association(disease='MONDO_0000000'), association(scope='indirect')],
        ).iloc[0]
        self.assertEqual(row.link_status, 'no_returned_association')
        self.assertEqual(row.ot_association_row_count, 0)
        self.assertEqual(row.association_channel_count, '')


class LinkageBundleSourceBoundaryTests(unittest.TestCase):
    def test_direct_scope_is_checked_against_query_not_just_its_label(self):
        root = Path(__file__).resolve().parents[2]
        manifest = json.loads((root / 'data/provenance/public_retrieval_summary.json').read_bytes())
        ledger = [json.loads(line) for line in
                  (root / 'data/provenance/public_requests.jsonl').read_text(encoding='utf-8').splitlines()]
        by_request = {row['request_id']: row for row in ledger}
        request = by_request[manifest['open_targets_associations']['source_request']]
        original = request['body']['query']
        self.assertIn('enableIndirect:false', original)
        csv = lambda relative: pd.read_csv(root / relative, keep_default_na=False)
        for indirect, expected in ((False, True), (True, False)):
            with self.subTest(indirect=indirect):
                request['body']['query'] = original.replace('enableIndirect:false', 'enableIndirect:true') if indirect else original
                checks = {}
                verify_analysis.verify_identifier_links(csv, checks.__setitem__, manifest, by_request)
                self.assertEqual(checks['identifier_link_query_scope'], expected)

    def test_linkage_sources_are_allowed_without_admitting_private_or_redirected_inputs(self):
        for path in (
            'data/provenance/public_requests.jsonl',
            'data/provenance/public_retrieval_summary.json',
            'data/raw/public/uniprot/example.json',
            'data/raw/public/opentargets/example.json',
        ):
            with self.subTest(allowed=path):
                self.assertTrue(is_verifiable_path(path))
        for path in (
            'data/provenance/private.json', 'data/raw/support/example.json',
            'report/private/session.json', 'data/raw/public/uniprot/example.py',
            'data/raw/public/uniprot/../../../../report/private/session.json',
            'C:/data/raw/public/uniprot/example.json',
        ):
            with self.subTest(rejected=path):
                self.assertFalse(is_verifiable_path(path))

    def test_allowed_linkage_response_still_requires_its_recorded_hash(self):
        relative = 'data/raw/public/opentargets/example.json'
        original = b'{"data":{"disease":null}}\n'
        recorded = {relative: hashlib.sha256(original).hexdigest()}
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / relative
            path.parent.mkdir(parents=True)
            path.write_bytes(original)
            self.assertEqual(verification_issues(root, recorded, [], 1024), [])
            path.write_bytes(original + b' ')
            self.assertEqual(verification_issues(root, recorded, [], 1024),
                             ['SHA-256 differs from verified_artifacts: ' + relative])


if __name__ == '__main__':
    unittest.main()
