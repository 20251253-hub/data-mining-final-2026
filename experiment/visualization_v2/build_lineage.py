"""Render a source-traceable evidence figure from the frozen project tables."""

import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "output"
TABLES = "experiment/results/tables/"
IDENTITY = TABLES + "identity_audit.csv"
MOLECULES = "data/processed/public_molecules.csv"
EDGES = TABLES + "metabolic_gene_edges.csv"
PROTEINS = "data/processed/public_uniprot.csv"
PATHWAYS = "data/processed/public_reactome.csv"
JOIN = TABLES + "chemical_gene_pathway_links.csv"
HUMAN = "data/curated/clinical_evidence.csv"

INK = "#172d3b"
MUTED = "#3f5361"
NAVY = "#23495f"
LINE = "#ccdae2"
SOFT = "#eff4f7"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_table(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def one(rows, **key):
    matches = [row for row in rows if all(row[k] == v for k, v in key.items())]
    if len(matches) != 1:
        raise ValueError(f"Expected one source row for {key}, found {len(matches)}")
    return matches[0]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def collect():
    table_paths = [IDENTITY, MOLECULES, EDGES, PROTEINS, PATHWAYS, JOIN, HUMAN]
    tables = {path: read_table(path) for path in table_paths}
    provenance = []

    def record(element, relation, source, **key):
        row = one(tables[source], **key)
        provenance.append({"element": element, "relation": relation, "source_csv": source,
                           "row_key": json.dumps(key, sort_keys=True)})
        return row

    identities = []
    for drug in ("diazepam", "lorazepam"):
        identity = record(f"A/{drug}", "INCB to PubChem identity", IDENTITY, entity_key=drug)
        molecule = record(f"A/{drug}", "PubChem to ChEMBL identity", MOLECULES,
                          pubchem_cid=identity["cid"])
        require(identity["source_key_matches_live"] == "yes" and identity["incb_ids_code"],
                f"Unverified INCB identity for {drug}")
        require(identity["source_inchikey"] == identity["inchikey"] == molecule["pubchem_inchikey"]
                == molecule["chembl_inchikey"] and molecule["identity_status"] == "exact_full_inchikey_match",
                f"Full InChIKey mismatch for {drug}")
        identities.append((drug.capitalize(), identity["incb_ids_code"],
                           f'CID {identity["cid"]}', molecule["molecule_chembl_id"]))

    mapped = {}
    for edge_id, relation in {
        "C01": "metabolized_by", "C02": "metabolized_by", "C03": "inhibits_probe_metabolism",
        "C04": "inhibition_annotation", "C05": "genotype_metabolism_association",
    }.items():
        edge = record(f"B/{edge_id}", relation, EDGES, edge_id=edge_id)
        require(edge["relation"] == relation, f"Unexpected typed relation in {edge_id}")
        protein = record(f"B/{edge_id}", "reviewed protein ID", PROTEINS, accession=edge["accession"])
        require(protein["gene_symbol"] == edge["gene"] and protein["taxon_id"] == "9606"
                and protein["entry_type"].startswith("UniProtKB reviewed"),
                f"Human protein identity mismatch in {edge_id}")
        study = record(f"B/{edge_id}", "supporting source", HUMAN, evidence_id=edge["source_evidence_id"])
        require(study["drug_a"] == edge["chemical"] and study["independence_group"] == edge["study_id"],
                f"Study does not match the chemical edge in {edge_id}")
        mapped[edge_id] = edge, study

    def protein_label(edge_id):
        edge = mapped[edge_id][0]
        return f'{edge["gene"]} / {edge["accession"]}'

    def pmid(edge_id):
        return f'PMID {mapped[edge_id][1]["pmid"]}'

    require(mapped["C01"][1] == mapped["C02"][1], "Expected one study for the combined diazepam row")
    path_id = "R-HSA-211981"
    accession = mapped["C01"][0]["accession"]
    pathway = record("B/pathway", "curated protein membership", PATHWAYS, accession=accession, pathway_id=path_id)
    joined = record("B/pathway", "checked accession/pathway join", JOIN, edge_id="C01", pathway_id=path_id)
    require(pathway["species"] == "Homo sapiens" and pathway["record_type"] == "curated_accession_pathway_mapping"
            and joined["accession"] == accession and joined["pathway_name"] == pathway["pathway_name"],
            "Pathway does not match the selected reviewed protein")

    require(mapped["C05"][1]["drug_b"] == "valproate or rifampin", "Unexpected partners in the lorazepam PGx study")
    mechanism = {
        "diazepam": (mapped["C01"][0]["chemical"].capitalize(),
                     f'Metabolism\n{pmid("C01")}\n{mapped["C01"][1]["drug_b"].capitalize()} study'),
        "fluvoxamine": (mapped["C03"][0]["chemical"].capitalize(),
                        f'Inhibits probe metabolism\n{pmid("C03")} / ex vivo',
                        "Inhibition annotation\nDailyMed / limited in vitro data"),
        "lorazepam": (mapped["C05"][0]["chemical"].capitalize(),
                      f'Genotype–clearance link\n{pmid("C05")}', mapped["C05"][1]["drug_b"]),
        "proteins": [protein_label(edge_id) for edge_id in ("C01", "C02", "C05")],
    }
    membership = f'{pathway["pathway_name"]}\nReactome {path_id}'

    primary = record("C/diazepam", "direct human observation", HUMAN, evidence_id="E01")
    retelling = record("C/diazepam", "same-study label retelling", HUMAN, evidence_id="E02")
    comparator = record("C/lorazepam", "separate human study described in label", HUMAN, evidence_id="E03")
    require(primary["independence_group"] == retelling["independence_group"]
            and primary["pmid"] == retelling["pmid"] and primary["n"] == retelling["n"],
            "Primary observation and retelling have different study metadata")
    require(retelling["source_url"] == comparator["source_url"] and
            comparator["independence_group"] != primary["independence_group"] and
            all(row["drug_b"] == "fluvoxamine" for row in (primary, retelling, comparator)),
            "Human comparison or product-label identity mismatch")

    return (identities, mechanism, membership, primary, retelling, comparator,
            provenance, {path: digest(ROOT / path) for path in table_paths})


def render(identities, mechanism, membership, primary, retelling, comparator):
    width_mm, height_mm = 178, 142
    fig = plt.figure(figsize=(width_mm / 25.4, height_mm / 25.4), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")

    def label(x, y, value, size, color=INK, weight="normal", align="left", **kwargs):
        return ax.text(x, y, value, color=color, fontsize=size, weight=weight, ha=align,
                       va="center", linespacing=1.2, **kwargs)

    def heading(y, letter, title):
        ax.add_patch(Rectangle((.023, y - .017), .037, .034, color=NAVY))
        label(.033, y, letter, 9.3, "white", "bold")
        label(.073, y, title, 10.8, INK, "bold")

    def card(x, y, width, height, value, size=8.8, color=SOFT, weight="normal"):
        ax.add_patch(FancyBboxPatch((x - width / 2, y - height / 2), width, height,
                                    boxstyle="round,pad=0.006,rounding_size=0.009",
                                    facecolor=color, edgecolor=LINE, linewidth=.75, zorder=2))
        label(x, y, value, size, NAVY, weight, "center", zorder=3)

    def link(start, end, style="-", color="#526d7b"):
        ax.plot([start[0], end[0]], [start[1], end[1]], linestyle=style, color=color,
                linewidth=1.25, zorder=1)

    def edge_label(x, y, value):
        label(x, y, value, 8.1, MUTED, align="center", zorder=3,
              bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})

    label(.023, .966, "Tracing chemical identity and interaction evidence", 14.2, NAVY, "bold")

    heading(.886, "A", "Verified identity links")
    label(.470, .886, "Full InChIKey matched at each step", 8.7, MUTED)
    columns = [.348, .590, .832]
    for x, title in zip(columns, ("INCB crosswalk", "PubChem", "ChEMBL")):
        label(x, .834, title, 8.5, MUTED, "bold", "center")
    for y, (drug, *values) in zip((.795, .746), identities):
        label(.026, y, drug, 9.2, weight="bold")
        link((columns[0], y), (columns[-1], y))
        for x, value in zip(columns, values):
            card(x, y, .158, .033, value)

    heading(.683, "B", "Metabolic relationships across sources")
    label(.750, .683, "Protein IDs from UniProt", 8.3, MUTED)
    cyp2c19, cyp3a4, ugt2b15 = mechanism["proteins"]
    diaz_name, diaz_edge = mechanism["diazepam"]
    fvx_name, probe_edge, label_edge = mechanism["fluvoxamine"]
    lora_name, lora_edge, lora_partners = mechanism["lorazepam"]
    diaz = (.116, .486)
    fvx = (.884, .486)
    lora = (.116, .333)
    c19, c34, ugt = (.500, .548), (.500, .425), (.500, .333)
    pathway = (.500, .626)
    for target in (c19, c34):
        link(diaz, target)
    link(fvx, c19)
    link(fvx, c34, "--")
    link(lora, ugt)
    link(c19, pathway, ":")
    card(*diaz, .158, .040, diaz_name, weight="bold")
    card(*fvx, .158, .040, fvx_name, weight="bold")
    card(*lora, .158, .040, lora_name, weight="bold")
    for point, name in ((c19, cyp2c19), (c34, cyp3a4), (ugt, ugt2b15)):
        card(*point, .188, .039, name)
    card(*pathway, .286, .051, membership, size=8.4)
    edge_label(.298, .492, diaz_edge)
    edge_label(.708, .557, probe_edge)
    edge_label(.732, .410, label_edge)
    edge_label(.300, .377, lora_edge)
    label(.623, .333, f"Lorazepam study partners:\n{lora_partners}", 8.1, MUTED)
    label(.480, .587, "Pathway membership", 8.3, MUTED, align="right")

    heading(.259, "C", "Provenance of the two human studies")
    section_diaz = retelling["source_locator"].split(" / ", 1)[0].replace("SPL", "DailyMed")
    section_lora = comparator["source_locator"].split(" / ", 1)[0].replace("SPL", "DailyMed")
    label(.026, .209, f'{primary["drug_a"].capitalize()} + {primary["drug_b"]}', 9.25, NAVY, "bold")
    label(.609, .209, f'{comparator["drug_a"].capitalize()} + {comparator["drug_b"]}', 9.25, NAVY, "bold")
    link((.155, .131), (.443, .131), "--")
    card(.155, .131, .246, .081,
         f'PMID {primary["pmid"]}\nn = {primary["n"]} {primary["population"]}', 8.7)
    card(.443, .131, .221, .081, f"{section_diaz}\nSame-study retelling", 8.7)
    card(.790, .131, .350, .093,
         f'{section_lora}\nn = {comparator["n"]} {comparator["population"]}\nOriginal publication unidentified', 8.6)
    label(.026, .042, "The pairs were studied separately. Panel C's dashed link joins records of one study.", 8.3, MUTED)
    label(.026, .020, "DailyMed sections refer to the fluvoxamine label.", 8.3, MUTED)
    return fig, width_mm, height_mm


def main():
    identities, mechanism, membership, primary, retelling, comparator, sources, input_hashes = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    source_path = OUT / "lineage_sources.csv"
    with source_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["element", "relation", "source_csv", "row_key"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(sources)

    with matplotlib.rc_context({"font.family": "DejaVu Sans", "pdf.fonttype": 42}):
        fig, width_mm, height_mm = render(identities, mechanism, membership, primary, retelling, comparator)
        png = OUT / "08_evidence_lineage.png"
        pdf = OUT / "08_evidence_lineage.pdf"
        fig.savefig(png, dpi=220, facecolor="white")
        fig.savefig(pdf, facecolor="white", metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)

    manifest = {
        "title": "Tracing chemical identity and interaction evidence",
        "print_size_mm": {"width": width_mm, "height": height_mm},
        "png_dpi": 220,
        "minimum_font_pt_at_print_size": 8.1,
        "matplotlib_version": matplotlib.__version__,
        "build_script": {Path(__file__).resolve().relative_to(ROOT).as_posix(): digest(Path(__file__))},
        "input_sha256": input_hashes,
        "output_sha256": {path.relative_to(ROOT).as_posix(): digest(path) for path in (png, pdf, source_path)},
        "source_map_rows": len(sources),
        "method": [
            "A: match the classroom crosswalk to PubChem, then join to ChEMBL on CID and the verified full InChIKey.",
            "B: select five typed chemical–gene relations (C01–C05). Verify gene and reviewed human UniProt accession. "
            "Use one accession-to-Reactome membership as an example.",
            "C: display two separate human studies. E01 and its product-label retelling E02 share a study group. "
            "E03 comes from a different observation in the same label.",
        ],
        "limits": [
            "Identifier agreement verifies correspondence between records within this selection.",
            "Mechanism records have different contexts, including different partners, ex vivo probes and label summaries.",
            "The Reactome link establishes pathway membership. Pathway activity was unmeasured here.",
            "The human studies have different participants and protocols. No direct comparison of their effect sizes was made.",
            "The figure selects traceable records for the two core pairs. Full evidence and omitted PGx links are available in the source tables.",
        ],
    }
    (OUT / "lineage_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Rendered {png.name} and {pdf.name} with {len(sources)} verified source references.")


if __name__ == "__main__":
    main()
