"""Acquire and normalize bounded public evidence for the INCB course project."""

import argparse
import csv
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from http_cache import JsonCache, RetrievalError, write_text


ROOT = Path(__file__).resolve().parents[1]
CHEMBL = "https://www.ebi.ac.uk/chembl/api/data"
PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
UNIPROT = "https://rest.uniprot.org/uniprotkb/search"
REACTOME = "https://reactome.org/ContentService/data/mapping/UniProt"
OT = "https://api.platform.opentargets.org/api/v4/graphql"
DISEASE = "MONDO_0008114"
MAIN = {"CHEMBL12": 3016, "CHEMBL580": 3958, "CHEMBL814": 5324346, "CHEMBL1409": 9560989}
CORE_CIDS = {3016: "diazepam", 3958: "lorazepam", 5324346: "fluvoxamine", 5284371: "codeine",
             4095: "methadone", 4158: "methylphenidate", 2118: "alprazolam"}
MALEATE_ID = "CHEMBL1409"
VERIFIED_MALEATE_KEY = "LFMYNZPAVPMEGP-PIDGMYBPSA-N"
GENES = "CYP2C19 CYP3A4 CYP2D6 UGT2B15 SLC6A4 GABRA1 GABRA2 GABRA3 GABRA5 GABRB2 GABRG2".split()
REACTOME_GENES = "CYP2C19 CYP3A4 SLC6A4 GABRA1 UGT2B15".split()
SOURCE_FORMS = ",".join(MAIN)
MAX_ACTIVITY_ROWS = 4000
MAX_ROWS = 8000
ASSOCIATION_PAGE_SIZE = 50
EVIDENCE_PAGE_SIZE = 100
MAX_EVIDENCE_ROWS = 400
OT_SCHEMA = '''query PublicSchema { diseaseType: __type(name: "Disease") { fields { name args { name defaultValue type { kind name ofType { kind name ofType { kind name } } } } } } evidenceType: __type(name: "Evidence") { fields { name } } }'''

SCHEMAS = {
    "pubchem": "cid input_name iupac_name inchikey inchi smiles connectivity_smiles molecular_formula molecular_weight cas_synonyms cas_source_request cas_raw_path",
    "molecules": "molecule_chembl_id pref_name molecule_type max_phase chembl_parent_chembl_id parent_chembl_id active_chembl_id pubchem_cid chembl_inchikey pubchem_inchikey identity_status standard_inchi canonical_smiles molecule_synonyms pubchem_source_request pubchem_raw_path",
    "mechanisms": "mec_id molecule_chembl_id parent_chembl_id parent_molecule_chembl_id target_chembl_id action_type mechanism_of_action direct_interaction molecular_mechanism disease_efficacy mechanism_comment selectivity_comment binding_site_comment site_id record_id mechanism_refs",
    "activities": "activity_id molecule_chembl_id parent_chembl_id parent_molecule_chembl_id target_chembl_id target_organism target_tax_id target_pref_name assay_chembl_id assay_type assay_description assay_variant_accession assay_variant_mutation document_chembl_id document_journal document_year activity_comment text_value relation type value upper_value units standard_text_value standard_relation standard_type standard_value standard_upper_value standard_units standard_flag pchembl_value data_validity_comment data_validity_description potential_duplicate activity_properties src_id record_id bao_endpoint bao_format bao_label",
    "target_components": "target_chembl_id pref_name target_type organism tax_id component_id component_type accession gene_symbol component_description relationship target_component_synonyms target_component_xrefs",
    "assays": "assay_chembl_id assay_type assay_type_description assay_test_type assay_category assay_group description target_chembl_id document_chembl_id assay_organism assay_tax_id assay_strain assay_cell_type cell_chembl_id assay_tissue tissue_chembl_id assay_subcellular_fraction confidence_score confidence_description relationship_type relationship_description bao_format bao_label assay_parameters variant_sequence src_id",
    "documents": "document_chembl_id pubmed_id doi title journal year doc_type volume issue first_page last_page src_id",
    "uniprot": "gene_symbol accession uniprot_entry_id entry_type taxon_id protein_name protein_existence gene_ids ensembl_gene_ids ensembl_xrefs function_text function_evidence",
    "reactome": "gene_symbol accession pathway_id pathway_version pathway_name species is_inferred is_in_disease pathway_release_date reference_resource record_type",
    "ot_disease": "disease_id disease_name description",
    "ot_associations": "disease_id gene_symbol ensembl_gene_id association_scope association_score datasource_scores",
    "ot_evidence": "evidence_id requested_disease_id source_disease_id disease_from_source gene_symbol ensembl_gene_id evidence_scope datasource_id datatype_id score resource_score target_from_source_id literature urls",
}

SOURCE_DOCS = {
    "pubchem": "https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest",
    "chembl": "https://www.ebi.ac.uk/chembl/api/data/docs",
    "uniprot": "https://www.uniprot.org/help/api_queries",
    "reactome": "https://reactome.org/ContentService/",
    "opentargets": "https://platform-docs.opentargets.org/data-access/graphql-api",
}


def linked(row, ref):
    return {**row, "source_request": ref[0], "raw_path": ref[1]}


def chembl_id(value):
    return isinstance(value, str) and re.fullmatch(r"CHEMBL\d+", value) is not None


def table_fields(name, row):
    return {field: row.get(field) for field in SCHEMAS[name].split()}


def valid_cas(value):
    if not re.fullmatch(r"[1-9]\d{1,6}-\d{2}-\d", value):
        return False
    digits = value.replace("-", "")
    return sum(i * int(n) for i, n in enumerate(reversed(digits[:-1]), 1)) % 10 == int(digits[-1])


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Acquisition:
    def __init__(self, cache):
        self.cache = cache
        self.rows = defaultdict(list)
        self.gaps = []
        self.summary = {"source_documentation": SOURCE_DOCS, "limits": {
            "network_attempts_total": cache.max_requests, "normalized_rows": MAX_ROWS, "activity_rows": MAX_ACTIVITY_ROWS,
            "concurrency": 1, "timeout_seconds": 25, "transient_retry_limit_per_request": 1,
            "minimum_request_start_interval_seconds": cache.interval_seconds, "open_targets_evidence_rows": MAX_EVIDENCE_ROWS,
        }, "scope": {
            "chembl_molecule_chembl_ids": list(MAIN), "chembl_activity_target_organism": "Homo sapiens",
            "chembl_activity_assay_types": ["B", "F"], "uniprot_gene_symbols": GENES,
            "reactome_gene_symbols": REACTOME_GENES, "open_targets_disease": DISEASE,
            "open_targets_query_scope": "direct only; enableIndirect explicitly false",
        }, "field_semantics": {
            "parent_chembl_id": "Analysis linkage after exact full InChIKey verification of source form and ChEMBL-defined parent against PubChem",
            "parent_molecule_chembl_id": "Original ChEMBL source field; retained independently of analysis linkage",
            "target_organism": "ChEMBL target organism filter; assay organism is a separate field",
            "target_components": "One row per target component; targets without a component are retained with blank component columns. Normalized component cross-references are limited to UniProt and HGNC, with full source cross-references retained in raw JSON",
            "reactome": "Pathways mapped by exact reviewed human UniProt accession; mapping does not estimate enrichment",
            "open_targets_association_score": "Source-defined direct disease/target association score; datasource scores preserved",
            "open_targets_evidence": "Direct evidence for selected genes in API-returned order, with advertised counts and a 400-row cap",
            "list_and_object_fields": "Serialized as compact JSON in CSV cells; empty scalar cells represent unavailable values",
        }}

    def read(self, source, label, url, *, params=None, body=None):
        data, request_id, path = self.cache.get(source, label, url, params=params, body=body)
        return data, (request_id, path)

    def add(self, name, row, ref):
        if sum(map(len, self.rows.values())) >= MAX_ROWS:
            raise RetrievalError(f"Overall normalized row limit ({MAX_ROWS}) reached")
        self.rows[name].append(linked(row, ref))

    def run_stage(self, label, stage, *args):
        try:
            return stage(*args)
        except (RetrievalError, KeyError, TypeError, ValueError) as exc:
            self.gaps.append({"stage": label, "detail": str(exc)})
            return None

    def chembl(self, resource, label, params=None):
        return self.read("chembl", label, f"{CHEMBL}/{resource}.json", params=params)

    def status(self):
        data, ref = self.chembl("status", "status")
        self.summary["chembl_release"] = linked({k: data[k] for k in ("chembl_db_version", "chembl_release_date", "status")}, ref)

    def chembl_molecules(self):
        data, ref = self.chembl("molecule", "molecules", {"molecule_chembl_id__in": SOURCE_FORMS, "limit": 4})
        observed = {row["molecule_chembl_id"]: row for row in data["molecules"]}
        if set(observed) != set(MAIN) or data["page_meta"]["total_count"] != len(MAIN):
            self.gaps.append({"stage": "chembl_molecules", "detail": "Source form identifiers or expected count did not reconcile"})
        return observed, ref

    def pubchem(self, salt_key):
        cids = dict(CORE_CIDS)
        result = self.run_stage("pubchem_maleate", self.read, "pubchem", "maleate-cid",
                                f"{PUBCHEM}/compound/inchikey/{salt_key}/cids/JSON")
        if result is not None:
            lookup, lookup_ref = result
            salt = lookup["IdentifierList"]["CID"]
            self.summary["maleate_pubchem_search"] = linked({"inchikey": salt_key, "returned_cids": salt}, lookup_ref)
            if salt == [MAIN[MALEATE_ID]]:
                cids[salt[0]] = "fluvoxamine maleate"
            else:
                self.gaps.append({"stage": "pubchem_maleate", "detail": "Exact structure lookup did not resolve the expected unique maleate CID"})

        path = f"{PUBCHEM}/compound/cid/{','.join(map(str, cids))}"
        properties = "MolecularFormula,MolecularWeight,CanonicalSMILES,IsomericSMILES,InChI,InChIKey,IUPACName"
        data, ref = self.read("pubchem", "properties", f"{path}/property/{properties}/JSON")
        synonyms = self.run_stage("pubchem_synonyms", self.read, "pubchem", "synonyms", f"{path}/synonyms/JSON")
        syn_data, syn_ref = synonyms or ({"InformationList": {"Information": []}}, (None, None))
        by_cid = {row["CID"]: row["Synonym"] for row in syn_data["InformationList"]["Information"]}
        for row in data["PropertyTable"]["Properties"]:
            cid = row["CID"]
            if cid not in cids:
                raise RetrievalError(f"Unexpected PubChem CID {cid}")
            self.add("pubchem", {"cid": cid, "input_name": cids[cid], "iupac_name": row["IUPACName"],
                "inchikey": row["InChIKey"], "inchi": row["InChI"], "smiles": row.get("SMILES", row.get("IsomericSMILES")),
                "connectivity_smiles": row.get("ConnectivitySMILES", row.get("CanonicalSMILES")),
                "molecular_formula": row["MolecularFormula"], "molecular_weight": row["MolecularWeight"],
                "cas_synonyms": sorted({value for value in by_cid.get(cid, []) if valid_cas(value)}),
                "cas_source_request": syn_ref[0], "cas_raw_path": syn_ref[1]}, ref)
        observed = {row["cid"] for row in self.rows["pubchem"]}
        self.summary["pubchem_counts"] = {"requested_cids": list(cids), "property_records": len(self.rows["pubchem"]),
            "synonym_records": len(by_cid), "missing_properties": sorted(set(cids) - observed),
            "missing_synonyms": sorted(set(cids) - set(by_cid)),
            "cas_semantics": "Checksum-valid CAS-like depositor synonyms; registry assignment is independently adjudicated"}
        if observed != set(cids) or set(by_cid) != set(cids):
            self.gaps.append({"stage": "pubchem", "detail": "Requested and returned property or synonym CID sets differ"})

    def normalize_molecules(self, observed, ref):
        pubchem = {row["cid"]: row for row in self.rows["pubchem"]}
        full_matches = {}
        for chembl, row in observed.items():
            key = (row.get("molecule_structures") or {}).get("standard_inchi_key")
            other = pubchem.get(MAIN[chembl], {})
            full_matches[chembl] = bool(key and key == other.get("inchikey"))
        parent_map = {}
        for chembl, row in observed.items():
            structure = row.get("molecule_structures") or {}
            hierarchy = row.get("molecule_hierarchy") or {}
            parent = hierarchy.get("parent_chembl_id")
            accepted_parent = parent if full_matches[chembl] and full_matches.get(parent) else None
            parent_map[chembl] = accepted_parent
            other = pubchem.get(MAIN[chembl], {})
            status = "exact_full_inchikey_match" if full_matches[chembl] else "missing_or_mismatched_full_inchikey"
            if not accepted_parent:
                self.gaps.append({"stage": "molecule_identity", "detail": f"{chembl}: {status}; parent linkage withheld"})
            self.add("molecules", {"molecule_chembl_id": chembl, "pref_name": row.get("pref_name"),
                "molecule_type": row.get("molecule_type"), "max_phase": row.get("max_phase"),
                "chembl_parent_chembl_id": parent, "parent_chembl_id": accepted_parent,
                "active_chembl_id": hierarchy.get("active_chembl_id"), "pubchem_cid": other.get("cid"),
                "chembl_inchikey": structure.get("standard_inchi_key"), "pubchem_inchikey": other.get("inchikey"),
                "identity_status": status, "standard_inchi": structure.get("standard_inchi"),
                "canonical_smiles": structure.get("canonical_smiles"), "molecule_synonyms": row.get("molecule_synonyms"),
                "pubchem_source_request": other.get("source_request"), "pubchem_raw_path": other.get("raw_path")}, ref)
        return parent_map

    def mechanisms(self, parent_map):
        data, ref = self.chembl("mechanism", "mechanisms", {"molecule_chembl_id__in": SOURCE_FORMS, "limit": 100})
        counts = dict.fromkeys(MAIN, 0)
        for row in data["mechanisms"]:
            source = row["molecule_chembl_id"]
            counts[source] += 1
            self.add("mechanisms", {**table_fields("mechanisms", row), "parent_chembl_id": parent_map.get(source)}, ref)
        expected = data["page_meta"]["total_count"]
        self.summary["chembl_mechanisms"] = linked({"expected_total": expected, "retrieved": sum(counts.values()),
            "counts_by_source_form": counts, "complete": expected == sum(counts.values()) and not data["page_meta"].get("next")}, ref)
        if not self.summary["chembl_mechanisms"]["complete"]:
            self.gaps.append({"stage": "chembl_mechanisms", "detail": "Mechanism count or pagination did not reconcile"})

    def activities(self, parent_map):
        filters = {"molecule_chembl_id__in": SOURCE_FORMS, "target_organism": "Homo sapiens", "assay_type__in": "B,F",
                   "order_by": "activity_id"}
        count, ref = self.chembl("activity", "activity-count", {**filters, "limit": 1, "only": "activity_id"})
        expected = count["page_meta"]["total_count"]
        bounded = min(expected, MAX_ACTIVITY_ROWS)
        counts = dict.fromkeys(MAIN, 0)
        seen = set()
        stats = linked({"expected_total": expected, "pages": [], "counts_by_source_form": counts,
                        "filter_violations": 0, "duplicate_activity_ids": 0, "retrieved": 0, "complete": False}, ref)
        self.summary["chembl_activities"] = stats
        for offset in range(0, bounded, 500):
            limit = min(bounded - offset, 500)
            data, page_ref = self.chembl("activity", f"activities-{offset}", {**filters, "limit": limit, "offset": offset})
            page_rows = data["activities"]
            metadata = data["page_meta"]
            expected_next = offset + limit < expected
            matches = (metadata["offset"] == offset and metadata["total_count"] == expected and len(page_rows) == limit
                       and bool(metadata.get("next")) == expected_next)
            stats["pages"].append(linked({"offset": offset, "request_limit": limit, "returned": len(page_rows),
                                          "advertised_total": metadata["total_count"], "reconciled": matches}, page_ref))
            for row in page_rows[:limit]:
                source = row["molecule_chembl_id"]
                if source not in MAIN or row["target_organism"] != "Homo sapiens" or row["assay_type"] not in {"B", "F"}:
                    stats["filter_violations"] += 1
                    continue
                activity = row["activity_id"]
                if activity in seen:
                    stats["duplicate_activity_ids"] += 1
                    continue
                seen.add(activity)
                counts[source] += 1
                self.add("activities", {**table_fields("activities", row), "parent_chembl_id": parent_map.get(source)}, page_ref)
            stats["retrieved"] = len(seen)
            if not matches:
                raise RetrievalError(f"Activity pagination mismatch at offset {offset}")
        stats["complete"] = expected == len(seen) and not stats["filter_violations"] and not stats["duplicate_activity_ids"]
        if not stats["complete"]:
            self.gaps.append({"stage": "chembl_activities", "detail": "Activity cap or count reconciliation prevented completeness"})

    def metadata(self, name, resource, key, ids):
        ids = sorted({value for value in ids if chembl_id(value)})
        seen = set()
        stats = {"requested": len(ids), "retrieved": 0, "pages": []}
        self.summary[f"chembl_{name}"] = stats
        for offset in range(0, len(ids), 80):
            batch = ids[offset:offset + 80]
            result = self.run_stage(name, self.chembl, resource, f"{name}-{offset}", {f"{key}__in": ",".join(batch), "limit": len(batch)})
            if result is None:
                continue
            data, ref = result
            source_table = "targets" if name == "target_components" else name
            members = data[source_table]
            stats["pages"].append(linked({"requested": len(batch), "returned": len(members),
                                           "advertised_total": data["page_meta"]["total_count"]}, ref))
            for member in members:
                source_id = member[key]
                if source_id not in batch or source_id in seen:
                    raise RetrievalError(f"Unexpected or duplicate {key} {source_id}")
                if name == "target_components":
                    components = member.get("target_components") or [{}]
                    for component in components:
                        row = table_fields(name, {**member, **component})
                        if component:
                            symbols = {item["component_synonym"] for item in component.get("target_component_synonyms", [])
                                       if item["syn_type"] == "GENE_SYMBOL"}
                            row["gene_symbol"] = next(iter(symbols)) if len(symbols) == 1 else None
                            row["target_component_xrefs"] = [item for item in component.get("target_component_xrefs", [])
                                                            if item["xref_src_db"] in {"UniProt", "HGNC"}]
                        self.add(name, row, ref)
                else:
                    self.add(name, table_fields(name, member), ref)
                seen.add(source_id)
                stats["retrieved"] = len(seen)
        stats["missing_ids"] = sorted(set(ids) - seen)
        stats["complete"] = not stats["missing_ids"] and all(p["advertised_total"] == p["returned"] for p in stats["pages"])
        if not stats["complete"]:
            self.gaps.append({"stage": name, "detail": "Referenced ChEMBL IDs or batch counts did not reconcile"})

    def uniprot(self):
        gene_filter = " OR ".join(f"gene_exact:{gene}" for gene in GENES)
        fields = "accession,id,reviewed,gene_primary,organism_id,protein_name,protein_existence,xref_geneid,xref_ensembl,cc_function"
        data, ref = self.read("uniprot", "reviewed-human-genes", UNIPROT, params={
            "query": f"({gene_filter}) AND organism_id:9606 AND reviewed:true", "format": "json", "fields": fields, "size": 50,
        })
        observed = Counter()
        for row in data["results"]:
            genes = [gene["geneName"]["value"] for gene in row["genes"] if "geneName" in gene]
            selected = sorted(set(genes).intersection(GENES))
            if len(selected) != 1 or row["organism"]["taxonId"] != 9606 or row["entryType"] != "UniProtKB reviewed (Swiss-Prot)":
                raise RetrievalError("UniProt result failed exact primary-gene, reviewed, or human check")
            gene = selected[0]
            observed[gene] += 1
            xrefs = row.get("uniProtKBCrossReferences", [])
            ensembl = [item for item in xrefs if item["database"] == "Ensembl"]
            functions = [text for item in row.get("comments", []) if item.get("commentType") == "FUNCTION"
                         for text in item.get("texts", [])]
            self.add("uniprot", {"gene_symbol": gene, "accession": row["primaryAccession"],
                "uniprot_entry_id": row["uniProtkbId"], "entry_type": row["entryType"], "taxon_id": row["organism"]["taxonId"],
                "protein_name": row["proteinDescription"].get("recommendedName", {}).get("fullName", {}).get("value"),
                "protein_existence": row["proteinExistence"], "gene_ids": sorted({item["id"] for item in xrefs if item["database"] == "GeneID"}),
                "ensembl_gene_ids": sorted({prop["value"] for item in ensembl for prop in item["properties"] if prop["key"] == "GeneId"}),
                "ensembl_xrefs": ensembl, "function_text": [item["value"] for item in functions],
                "function_evidence": [item.get("evidences", []) for item in functions]}, ref)
        headers = next(item["response_headers"] for item in self.cache.history if item.get("raw_path") == ref[1])
        expected = int(headers["x-total-results"]) if "x-total-results" in headers else None
        self.summary["uniprot_results"] = linked({"counts_by_gene": {gene: observed[gene] for gene in GENES},
            "expected_result_total": expected, "retrieved": len(data["results"]), "release": headers.get("x-uniprot-release"),
            "release_date": headers.get("x-uniprot-release-date")}, ref)
        if any(observed[gene] != 1 for gene in GENES) or expected != len(data["results"]):
            self.gaps.append({"stage": "uniprot", "detail": "Exact primary gene coverage or result count failed to reconcile"})

    def reactome(self):
        counts = {}
        self.summary["reactome_accession_mappings"] = counts
        for gene in REACTOME_GENES:
            accessions = {row["accession"] for row in self.rows["uniprot"] if row["gene_symbol"] == gene}
            if len(accessions) != 1:
                self.gaps.append({"stage": "reactome", "detail": f"{gene}: no unambiguous reviewed human accession"})
                continue
            accession, = accessions
            if not re.fullmatch(r"[A-Z0-9]{6,10}", accession):
                self.gaps.append({"stage": "reactome", "detail": f"{gene}: invalid reviewed accession format"})
                continue
            result = self.run_stage(f"reactome_{gene}", self.read, "reactome", f"{gene}-{accession}", f"{REACTOME}/{accession}/pathways")
            if result is None:
                continue
            pathways, ref = result
            seen = set()
            for row in pathways:
                pathway = row["stId"]
                if not re.fullmatch(r"R-HSA-\d+", pathway) or pathway in seen:
                    continue
                seen.add(pathway)
                species = row.get("speciesName")
                self.add("reactome", {"gene_symbol": gene, "accession": accession, "pathway_id": pathway,
                    "pathway_version": row.get("stIdVersion"), "pathway_name": row.get("displayName", row.get("name")),
                    "species": species or "Homo sapiens", "is_inferred": row.get("isInferred"), "is_in_disease": row.get("isInDisease"),
                    "pathway_release_date": row.get("releaseDate"),
                    "reference_resource": "UniProt", "record_type": "curated_accession_pathway_mapping"}, ref)
            counts[gene] = linked({"accession": accession, "returned": len(pathways), "unique_human": len(seen),
                                   "independent_count_available": False}, ref)

    def graphql(self, label, query, variables=None):
        body = {"query": query}
        if variables is not None:
            body["variables"] = variables
        raw, ref = self.read("opentargets", label, OT, body=body)
        if raw.get("errors"):
            errors = "; ".join(str(item["message"]) for item in raw["errors"])
            raise RetrievalError(f"GraphQL {label} ({ref[0]}): {errors}")
        if not isinstance(raw.get("data"), dict):
            raise RetrievalError(f"GraphQL {label} ({ref[0]}) has no data object")
        return raw["data"], ref

    def open_targets(self):
        q = "query PublicDisease($id:String!) { disease(efoId:$id) { id name description } }"
        result = self.run_stage("ot_disease", self.graphql, "disease", q, {"id": DISEASE})
        if result is not None:
            data, ref = result
            disease = data.get("disease")
            if not disease or disease["id"] != DISEASE:
                self.gaps.append({"stage": "ot_disease", "detail": "Disease identifier failed to resolve exactly"})
                return
            self.add("ot_disease", {"disease_id": disease["id"], "disease_name": disease["name"],
                                    "description": disease["description"]}, ref)

        schema, schema_ref = self.graphql("schema", OT_SCHEMA)
        arguments = {field["name"]: {arg["name"] for arg in field["args"]} for field in schema["diseaseType"]["fields"]}
        evidence_fields = {field["name"] for field in schema["evidenceType"]["fields"]}
        self.summary["open_targets_schema"] = linked({"supported_association_arguments": sorted(arguments.get("associatedTargets", set())),
            "supported_evidence_arguments": sorted(arguments.get("evidences", set()))}, schema_ref)

        mapping = {}
        for row in self.rows["uniprot"]:
            for versioned in row["ensembl_gene_ids"]:
                if re.fullmatch(r"ENSG\d{11}(?:\.\d+)?", versioned):
                    mapping.setdefault(versioned.split(".", 1)[0], set()).add(row["gene_symbol"])
        mapping = {ensembl: next(iter(symbols)) for ensembl, symbols in mapping.items() if len(symbols) == 1}
        if not mapping:
            raise RetrievalError("No reviewed, human UniProt to Ensembl links available")
        self.summary["open_targets_candidate_gene_links"] = mapping
        if {"Bs", "enableIndirect", "page"}.issubset(arguments.get("associatedTargets", set())):
            self.run_stage("ot_associations", self.open_targets_associations, mapping)
        else:
            self.gaps.append({"stage": "ot_associations", "detail": "Schema does not expose target-selective direct association arguments"})
        if {"ensemblIds", "enableIndirect", "size", "cursor"}.issubset(arguments.get("evidences", set())) and {"target", "disease"}.issubset(evidence_fields):
            self.run_stage("ot_evidence", self.open_targets_evidence, mapping)
        else:
            self.gaps.append({"stage": "ot_evidence", "detail": "Schema does not expose required exact disease/target evidence fields and direct semantics"})

    def open_targets_associations(self, mapping):
        q = '''query PublicAssociations($id:String!, $genes:[String!], $size:Int!) {
          disease(efoId:$id) { id associatedTargets(Bs:$genes, enableIndirect:false, page:{index:0,size:$size}) {
            count rows { target { id approvedSymbol } score datasourceScores { id score } } } }
        }'''
        data, ref = self.graphql("direct-associations", q, {"id": DISEASE, "genes": sorted(mapping), "size": ASSOCIATION_PAGE_SIZE})
        disease = data.get("disease") or {}
        if disease.get("id") != DISEASE:
            raise RetrievalError("Direct associations did not return the requested disease")
        result = disease["associatedTargets"]
        observed = set()
        for row in result["rows"]:
            target = row["target"]
            ensembl = target["id"]
            if mapping.get(ensembl) != target["approvedSymbol"] or ensembl in observed:
                raise RetrievalError(f"Direct association target scope mismatch for {ensembl}")
            observed.add(ensembl)
            self.add("ot_associations", {"disease_id": disease["id"], "gene_symbol": target["approvedSymbol"],
                "ensembl_gene_id": ensembl, "association_scope": "direct_only", "association_score": row["score"],
                "datasource_scores": row["datasourceScores"]}, ref)
        self.summary["open_targets_associations"] = linked({"advertised_total": result["count"], "retrieved": len(observed),
            "complete": result["count"] == len(observed), "candidate_ids_without_returned_association": sorted(set(mapping) - observed)}, ref)
        if not self.summary["open_targets_associations"]["complete"]:
            self.gaps.append({"stage": "ot_associations", "detail": "Advertised direct association count differed from returned selected target rows"})

    def open_targets_evidence(self, mapping):
        q = '''query PublicEvidence($id:String!, $genes:[String!]!, $size:Int!) {
          disease(efoId:$id) { id evidences(ensemblIds:$genes, enableIndirect:false, size:$size) {
            count cursor rows { id score datasourceId datatypeId literature diseaseFromSource targetFromSourceId
              resourceScore urls { niceName url } target { id approvedSymbol } disease { id } } } }
        }'''
        variables = {"id": DISEASE, "genes": sorted(mapping), "size": EVIDENCE_PAGE_SIZE}
        data, ref = self.graphql("direct-evidence", q, variables)
        expected = self.evidence_result(data)["count"]
        stats = linked({"advertised_total": expected, "retrieved": 0, "complete": False, "pages": []}, ref)
        self.summary["open_targets_evidence"] = stats
        seen_ids, seen_cursors = set(), set()
        cursor = None
        for page in range(MAX_EVIDENCE_ROWS // EVIDENCE_PAGE_SIZE):
            result = self.evidence_result(data)
            rows = result["rows"]
            next_cursor = result.get("cursor")
            stats["pages"].append(linked({"page_index": page, "input_cursor": cursor, "returned_cursor": next_cursor,
                                          "advertised_total": result["count"], "returned": len(rows)}, ref))
            expected_rows = min(EVIDENCE_PAGE_SIZE, expected - len(seen_ids))
            if result["count"] != expected or len(rows) != expected_rows:
                raise RetrievalError(f"Evidence page {page} count did not reconcile")
            for row in rows:
                evidence_id = row["id"]
                if evidence_id in seen_ids:
                    raise RetrievalError(f"Evidence page {page} duplicated a returned evidence ID")
                self.add_evidence(row, mapping, ref)
                seen_ids.add(evidence_id)
                stats["retrieved"] = len(seen_ids)
            if len(seen_ids) == expected:
                stats["complete"] = True
                return
            if len(seen_ids) >= MAX_EVIDENCE_ROWS:
                break
            if not next_cursor or next_cursor in seen_cursors:
                raise RetrievalError(f"Evidence page {page} missing a fresh pagination cursor")
            cursor = next_cursor
            seen_cursors.add(cursor)
            next_query = q.replace("$size:Int!)", "$size:Int!, $cursor:String)").replace("size:$size)", "size:$size, cursor:$cursor)")
            data, ref = self.graphql(f"direct-evidence-{page + 1}", next_query, {**variables, "cursor": cursor})
        self.gaps.append({"stage": "ot_evidence", "detail": f"Direct disease evidence exceeded the {MAX_EVIDENCE_ROWS}-row cap"})

    @staticmethod
    def evidence_result(data):
        disease = data.get("disease") or {}
        if disease.get("id") != DISEASE:
            raise RetrievalError("Direct evidence did not return the requested disease")
        return disease["evidences"]

    def add_evidence(self, row, mapping, ref):
        target = row["target"]
        record_disease = row["disease"]["id"]
        ensembl = target["id"]
        if mapping.get(ensembl) != target["approvedSymbol"] or record_disease != DISEASE:
            raise RetrievalError(f"Direct evidence scope or identity mismatch for {ensembl}/{record_disease}")
        self.add("ot_evidence", {"evidence_id": row["id"], "requested_disease_id": DISEASE,
            "source_disease_id": record_disease, "disease_from_source": row["diseaseFromSource"],
            "gene_symbol": target["approvedSymbol"], "ensembl_gene_id": ensembl, "evidence_scope": "direct_only",
            "datasource_id": row["datasourceId"], "datatype_id": row["datatypeId"], "score": row["score"],
            "resource_score": row["resourceScore"], "target_from_source_id": row["targetFromSourceId"],
            "literature": row["literature"], "urls": row["urls"]}, ref)

    def run(self):
        self.run_stage("chembl_status", self.status)
        molecules = self.run_stage("chembl_molecules", self.chembl_molecules)
        observed, ref = molecules or ({}, (None, None))
        verified_salt = (observed.get(MALEATE_ID, {}).get("molecule_structures") or {}).get("standard_inchi_key")
        if verified_salt != VERIFIED_MALEATE_KEY:
            self.gaps.append({"stage": "chembl_maleate", "detail": "Live ChEMBL maleate structure key differs or is unavailable"})
        self.run_stage("pubchem", self.pubchem, VERIFIED_MALEATE_KEY)
        parents = self.run_stage("chembl_identity", self.normalize_molecules, observed, ref) or {}
        self.run_stage("chembl_mechanisms", self.mechanisms, parents)
        self.run_stage("chembl_activities", self.activities, parents)
        referenced = self.rows["activities"] + self.rows["mechanisms"]
        for table, resource in (("target_components", "target"), ("assays", "assay"), ("documents", "document")):
            key = f"{resource}_chembl_id"
            self.run_stage(table, self.metadata, table, resource, key, [row.get(key) for row in referenced])
        self.run_stage("uniprot", self.uniprot)
        self.run_stage("reactome", self.reactome)
        self.run_stage("opentargets", self.open_targets)
        self.write_outputs()

    def write_outputs(self):
        root = self.cache.root
        tables = {}
        for name, schema in SCHEMAS.items():
            fields = schema.split() + ["source_request", "raw_path"]
            path = f"data/processed/public_{name}.csv"
            output = io.StringIO(newline="")
            writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            for row in self.rows[name]:
                writer.writerow({key: compact(value) if isinstance(value, (dict, list)) else value for key, value in row.items()})
            write_text(root / path, output.getvalue())
            tables[path] = {"rows": len(self.rows[name]), "columns": fields}
        history = self.cache.history
        self.summary.update({"tables": tables, "normalized_total": sum(t["rows"] for t in tables.values()),
            "network_attempts": len(history), "attempts_by_source": dict(Counter(item["source"] for item in history)),
            "request_outcomes": dict(Counter(item["outcome"] for item in history)),
            "retrieved_from_utc": min((item["started_at_utc"] for item in history), default=None),
            "retrieved_to_utc": max((item["started_at_utc"] for item in history), default=None),
            "request_ledger": "data/provenance/public_requests.jsonl", "gaps": self.gaps})
        write_text(root / "data/provenance/public_retrieval_summary.json", json.dumps(self.summary, ensure_ascii=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Regenerate tables from hash-verified cache only (default)")
    mode.add_argument("--fetch", action="store_true", help="Fetch missing public responses within the recorded request budget")
    args = parser.parse_args()
    acquisition = Acquisition(JsonCache(ROOT, offline=not args.fetch))
    acquisition.run()
    cache = acquisition.cache
    print(f"{acquisition.summary['normalized_total']} normalized rows; {cache.network_calls} network attempts this run; "
          f"{len(cache.history)} total attempts; {cache.cache_hits} cache hits; {len(acquisition.gaps)} recorded gaps")
    for gap in acquisition.gaps:
        print(f"{gap['stage']}: {gap['detail']}")
    if not acquisition.summary.get("chembl_activities", {}).get("complete"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
