"""Preserve and inspect the supplied starting dataset without changing it."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import shutil
import openpyxl

ROOT = Path(__file__).resolve().parents[1]


def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(rows[0])
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    original = ROOT / '공지사항물질파일'
    source = ROOT / 'data/source'
    source.mkdir(parents=True, exist_ok=True)
    manifest = []
    for path in sorted(original.iterdir()):
        if not path.is_file():
            continue
        dest = source / path.name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f'Existing snapshot differs: {dest.name}')
        if not dest.exists():
            shutil.copyfile(path, dest)
        manifest.append(dict(original_path=path.relative_to(ROOT).as_posix(),
                             snapshot_path=dest.relative_to(ROOT).as_posix(),
                             bytes=path.stat().st_size, sha256=digest,
                             redistribution='course-supplied; permission unspecified; local originals excluded from Git'))
    write_csv(ROOT / 'data/provenance/input_manifest.csv', manifest)
    workbook_path = next(source.glob('*.xlsx'))
    workbook = openpyxl.load_workbook(workbook_path, read_only=True, data_only=True)
    columns = ['incb_ids_code', 'incb_schedule', 'source_name', 'other_names', 'source_cas',
               'source_chemical_name', 'source_pdf_page', 'pubchem_iupac', 'formula', 'molecular_weight',
               'source_smiles', 'source_inchikey', 'source_inchi', 'cid', 'pubchem_url',
               'lookup_route', 'lookup_key', 'source_review_note']
    records = []
    for sheet in workbook.worksheets[:2]:
        for rownum, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), 2):
            record = dict(zip(columns, values))
            record.update(source_sheet=sheet.title, source_row=rownum,
                          source_file=workbook_path.relative_to(ROOT).as_posix())
            name, ids = str(record['source_name']), str(record['incb_ids_code'])
            if ids.startswith('NX '):
                entity_type = 'calculated_reporting_combination'
            elif name.startswith('CPS '):
                entity_type = 'statistical_reporting_entry'
            elif name.upper() in {'CANNABIS', 'COCA LEAF', 'OPIUM', 'CONCENTRATE OF POPPY STRAW'}:
                entity_type = 'plant_or_mixture'
            else:
                entity_type = 'named_substance_not_independently_verified'
            record['entity_type'] = entity_type
            record['identity_status'] = ('explicitly_unresolved' if record['source_review_note'] else
                                         'unresolved_no_link' if not record['cid'] else
                                         'provided_link_not_independently_verified')
            records.append(record)
    write_csv(ROOT / 'data/processed/incb_records.csv', records)
    anchors = {'DIAZEPAM': 'main_anchor', 'LORAZEPAM': 'comparison_anchor',
               'ALPRAZOLAM': 'PGx_extension_anchor', 'CODEINE': 'activation_counterexample',
               'METHADONE': 'alternative_anchor', 'METHYLPHENIDATE': 'alternative_anchor'}
    selected = []
    for record in records:
        if record['source_name'] in anchors:
            selected.append(dict(record, role=anchors[record['source_name']],
                                 entity_key=record['source_name'].lower()))
    partner = {key: None for key in records[0]}
    partner.update(source_name='FLUVOXAMINE', cid=5324346, role='psychiatric_drug_partner',
                   entity_key='fluvoxamine', entity_type='named_substance_not_independently_verified',
                   identity_status='external_partner_pending_live_identity_check',
                   source_file='https://pubchem.ncbi.nlm.nih.gov/compound/5324346')
    selected.append(partner)
    public_path=ROOT/'data/processed/public_pubchem.csv'
    if public_path.exists():
        with public_path.open(encoding='utf-8',newline='') as f:
            public={int(r['cid']):r for r in csv.DictReader(f)}
        for item in selected:
            record=public.get(int(item['cid']))
            if record:
                if item['entity_key']=='fluvoxamine':
                    item['identity_status']='external_partner_live_pubchem_structure'
                elif item['source_inchikey']==record['inchikey']:
                    item['identity_status']='source_full_inchikey_matches_live_pubchem'
                else:
                    item['identity_status']='live_identity_mismatch_requires_review'
    write_csv(ROOT / 'data/processed/selected_compounds.csv', selected)
    stats = {'source_rows': len(records), 'sheets': {},
             'row_count_is_not_unique_compound_count': True,
             'known_unresolved_ids': ['PM 017', 'PT 002']}
    for sheet in workbook.worksheets[:2]:
        rows = [r for r in records if r['source_sheet'] == sheet.title]
        stats['sheets'][sheet.title] = {'data_rows': len(rows), 'with_cid': sum(bool(r['cid']) for r in rows),
                                      'schedules': {s: sum(r['incb_schedule'] == s for r in rows)
                                                    for s in sorted({r['incb_schedule'] for r in rows})}}
    (ROOT / 'data/provenance/workbook_audit.json').write_text(json.dumps(stats, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
