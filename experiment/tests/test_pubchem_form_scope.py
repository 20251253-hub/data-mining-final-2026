"""The PubChem extract separates anchor correspondence from partner form coverage."""

from copy import deepcopy
import csv
from pathlib import Path
import unittest

from skill import build_report_digest as digest_builder


ROOT = Path(__file__).resolve().parents[2]


def rows(relative):
    with (ROOT / relative).open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))


class PubChemFormScopeTests(unittest.TestCase):
    def setUp(self):
        self.pubchem = rows('data/processed/public_pubchem.csv')
        self.identity = rows('experiment/results/tables/identity_audit.csv')

    def test_one_form_per_anchor_and_two_only_for_external_partner(self):
        original = deepcopy((self.pubchem, self.identity))
        self.assertEqual(digest_builder.pubchem_form_scope(self.pubchem, self.identity), {
            'incb_anchor_count': 6, 'captured_forms_per_anchor': 1, 'pubchem_records': 8,
            'external_partner': 'fluvoxamine',
            'external_partner_forms': {'free_form': '5324346', 'maleate_salt': '9560989'},
        })
        self.assertEqual((self.pubchem, self.identity), original)

    def test_missing_or_duplicate_cids_and_audit_rows_reject(self):
        for source in (self.pubchem[:-1], [*self.pubchem[:-1], self.pubchem[0]]):
            with self.assertRaisesRegex(ValueError, 'eight unique'):
                digest_builder.pubchem_form_scope(source, self.identity)
        for audit in (self.identity[:-1], [*self.identity[:-1], self.identity[0]]):
            with self.assertRaisesRegex(ValueError, 'seven unique'):
                digest_builder.pubchem_form_scope(self.pubchem, audit)

    def test_base_name_or_full_inchikey_disagreement_rejects(self):
        for field, changed in (('input_name', 'lorazepam'), ('inchikey', self.pubchem[1]['inchikey'])):
            source = deepcopy(self.pubchem)
            next(row for row in source if row['cid'] == '3016')[field] = changed
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'diazepam'):
                digest_builder.pubchem_form_scope(source, self.identity)

    def test_salt_reassignment_or_partner_list_membership_rejects(self):
        for field, changed in (('input_name', 'diazepam maleate'), ('inchikey', self.pubchem[2]['inchikey'])):
            source = deepcopy(self.pubchem)
            next(row for row in source if row['cid'] == '9560989')[field] = changed
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'maleate'):
                digest_builder.pubchem_form_scope(source, self.identity)
        audit = deepcopy(self.identity)
        next(row for row in audit if row['entity_key'] == 'fluvoxamine')['incb_ids_code'] = 'PD 006'
        with self.assertRaisesRegex(ValueError, 'external partner'):
            digest_builder.pubchem_form_scope(self.pubchem, audit)

    def test_closing_anchor_crosswalk_identity_is_still_required(self):
        audit = deepcopy(self.identity)
        next(row for row in audit if row['entity_key'] == 'diazepam')['source_key_matches_live'] = 'no'
        with self.assertRaisesRegex(ValueError, 'diazepam'):
            digest_builder.pubchem_form_scope(self.pubchem, audit)
