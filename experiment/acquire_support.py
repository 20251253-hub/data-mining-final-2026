"""Bounded literature/label/PGx lookups; offline parsing is the default.

Full abstracts/labels are local verification caches and excluded from Git. The
reproducible distributable outputs contain identifiers and manually curated facts.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/support'
PROV = ROOT / 'data/provenance/support_requests.jsonl'
PMIDS = ['7955810', '15961980', '37032427', '33387367', '38863207', '10197892',
         '39382893', '28087982', '35008465', '40720122', '11560871', '37361233', '12698310', '8005185']
LABEL_SETID = '35b377d9-5b7a-4d8e-b6c1-4291d02f5dae'


def fetch(name, url, params=None):
    path = RAW / name
    if path.exists():
        return path
    RAW.mkdir(parents=True, exist_ok=True)
    PROV.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(name=name, url=url, params=params or {}, retrieved_at=datetime.now(timezone.utc).isoformat())
    try:
        response = requests.get(url, params=params, timeout=(10, 35),
                                headers={'User-Agent': 'INCB-course-data-project/1.0', 'Accept': '*/*'})
        entry.update(status=response.status_code, content_type=response.headers.get('Content-Type', ''),
                     bytes=len(response.content), final_url=response.url)
        if response.status_code in {429, 503}:
            time.sleep(2)
            response = requests.get(url, params=params, timeout=(10, 35))
            entry.update(status=response.status_code, bytes=len(response.content),
                         retry=True, final_url=response.url,
                         content_type=response.headers.get('Content-Type', ''))
        response.raise_for_status()
        if name.endswith('.json'):
            response.json()
        elif name.endswith('.xml'):
            ET.fromstring(response.content)
        path.write_bytes(response.content)
        entry.update(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(response.content).hexdigest(), success=True)
    except (requests.RequestException, ValueError, ET.ParseError) as exc:
        entry.update(success=False, error=f'{type(exc).__name__}: {str(exc)[:240]}')
    with PROV.open('a', encoding='utf-8') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    print(json.dumps({k: entry.get(k) for k in ['name', 'status', 'success', 'bytes', 'error']}), flush=True)
    return path if path.exists() else None


def parse_literature():
    rows = []
    seen=set()
    for path in sorted(RAW.glob('pubmed_*.xml')):
        tree = ET.fromstring(path.read_bytes())
        for article in tree.findall('./PubmedArticle'):
            ids = {i.attrib.get('IdType'): i.text for i in article.findall('./PubmedData/ArticleIdList/ArticleId')}
            med = article.find('./MedlineCitation')
            title = ''.join(med.find('./Article/ArticleTitle').itertext())
            year = med.findtext('./Article/Journal/JournalIssue/PubDate/Year') or med.findtext('./Article/Journal/JournalIssue/PubDate/MedlineDate')
            pmid = med.findtext('./PMID')
            if pmid in seen: continue
            seen.add(pmid)
            rows.append(dict(pmid=pmid, doi=ids.get('doi', ''), pmcid=ids.get('pmc', ''),
                             title=title, publication_date=year or '',
                             journal=med.findtext('./Article/Journal/Title') or '',
                             publication_types=';'.join(p.text or '' for p in med.findall('./Article/PublicationTypeList/PublicationType')),
                             abstract_available=bool(med.findall('./Article/Abstract/AbstractText')),
                             source_url=f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/',
                             raw_cache='local-only:'+path.relative_to(ROOT).as_posix()))
    out = ROOT / 'data/processed/literature_metadata.csv'
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = ['pmid','doi','pmcid','title','publication_date','journal','publication_types','abstract_available','source_url','raw_cache']
    with out.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fields); w.writeheader(); w.writerows(sorted(rows, key=lambda r: int(r['pmid'])))
    missing = sorted(set(PMIDS) - {r['pmid'] for r in rows})
    return {'expected_pmids': len(PMIDS), 'retrieved_pmids': len(rows), 'missing_pmids': missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    if args.fetch:
        fetch('pubmed_selected.xml', 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi',
              {'db': 'pubmed', 'id': ','.join(PMIDS), 'retmode': 'xml'})
        for suffix,pmid in [('alprazolam_pgx','12698310'),('alprazolam_pd','8005185')]:
            fetch(f'pubmed_{suffix}.xml', 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi',
                  {'db':'pubmed','id':pmid,'retmode':'xml'})
        fetch('fluvoxamine_label.xml', f'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{LABEL_SETID}.xml')
        fetch('cpic_pairs.json', 'https://api.cpicpgx.org/v1/pair_view',
              {'drugname': 'in.(fluvoxamine,diazepam,lorazepam,codeine,methadone)',
               'select': 'genesymbol,drugname,cpiclevel,clinpgxlevel,guidelinename'})
        for drug in ['diazepam', 'lorazepam', 'fluvoxamine']:
            fetch(f'clinpgx_drug_{drug}.json', 'https://api.clinpgx.org/v1/data/drug',
                  {'name': drug, 'view': 'base'})
            time.sleep(0.55)
        for drug, gene in [('diazepam', 'CYP2C19'), ('lorazepam', 'UGT2B15'), ('fluvoxamine', 'CYP2D6')]:
            fetch(f'clinpgx_summary_{drug}.json', 'https://api.clinpgx.org/v1/data/summaryAnnotation',
                  {'relatedChemicals.name': drug, 'location.genes.symbol': gene, 'view': 'base'})
            time.sleep(0.55)
    summary = parse_literature()
    p = ROOT / 'data/provenance/support_summary.json'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
