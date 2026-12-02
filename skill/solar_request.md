# Solar Pro4 report generation request

Generate the actual English final-exam report now, not an outline, plan, explanation of your process, or code. You are its sole narrative author. The attached evidence digest contains the governing `skill/SKILL.md`, `skill/report_brief.md` and `skill/visualization_revision_brief.md` instructions and selected unchanged verified rows from `data/` and `experiment/`. Read their full contents. Use no external facts, references or memory-based claims. Do not use subagents, network tools, shell, or write tools. Return the report as a single valid JSON object, with no Markdown fence or commentary. Strict JSON has no trailing commas.

The report will be mechanically rendered without another author rewriting its prose. Keep the entire report concise: target 1,800–2,600 words including tables, captions and references; 8–12 A4 pages is the layout goal and 20 pages is the absolute maximum. Use a short, informative title and no decorative cover page. Do not include a date or author name unless supplied. Use natural, connected academic English, qualified exactly to the strength of evidence; avoid repetitive warnings or checklist prose. All table content, headings, figure captions, and reference descriptions must be written by you.

## Required scientific content

- State the adverse-interaction-prevention question and a concrete follow-up hypothesis that could be falsified. Distinguish an observed PK interaction from an untested combined-toxicity or genotype-dependent clinical-outcome hypothesis. Do not claim novelty of already known drug interactions.
- Explain candidate inclusion and comparison, source identity checks, and the main metabolic contrast. Anchor IDs, schedule and original PDF page must be recoverable from a compact identity table. Do not conflate all psychiatric drugs with INCB-controlled psychotropics.
- Describe what was actually extracted from each of the nine online sources, plus the classroom INCB source, and how stable IDs/typed relations connect them. Give one concrete traceable chain using input IDs, not merely a list of database names. State retrieval scope, date from the identity audit, and frozen-data reproducibility.
- Separate human-target ChEMBL records from human-participant studies. Describe all-screen coverage versus quantitative filters. Report strict 50/0 and AC50 sensitivity 64/1 with their units (records/matched contexts). A shared individually tested assay is not a combination experiment; 820 records are not 820 active results or clinical trials.
- Present direct human observations by study, population and endpoint. Use E01 for the diazepam PK estimate; E02 retells E01. E03's PK statement is nonsignificant, whereas its cognition statement is descriptive. The diazepam and lorazepam studies are not head-to-head and a nonsignificant result is not equivalence or safety.
- Psychiatric context: distinguish the OCD indication/target association from direct psychiatric-patient observation. Open Targets scores are source-specific associations, not causal probabilities or adverse-event risks. Never equate evidence record counts with independent studies.
- Individual differences: separate drug-specific PGx from exact-pair data. E16 is the 23-person psychiatric-outpatient alprazolam–fluvoxamine PK/genotype study; its variability finding is not a genotype-by-treatment mean coefficient. E17 is a different healthy-volunteer PK/psychomotor study. Neither establishes genotype-stratified clinical harm. Preserve single-drug PGx evidence levels where relevant.
- Show counterevidence, alternative candidate reasons, clinical source-removal sensitivity, assay-filter sensitivity, sparse and missing data. The principal diazepam estimate loses support when its source study plus label retelling are excluded. The lorazepam description depends on the included label. Avoid claiming robust effect estimates from these sensitivity checks.
- End with the specific additional measurements/design needed to test the bounded hypothesis, without dosing, medication substitution advice, or toxicity-enhancement instructions.
- Explain that Solar Pro4 wrote the narrative from supplied instructions and frozen analytical results; analysis/validation code and evidence curation were prepared separately. Describe `python experiment/run.py` as offline analytical reproduction, not as an API call or proof of biological truth.

## Tables and figures

Use exactly 3 compact tables, no more than 6 columns each. Table 1 should cover the three selected INCB benzodiazepines with substance, IDS, schedule, source PDF page and CID (five columns); identify the external fluvoxamine partner and retrieval date in the note. Explain other candidates briefly in text. Prioritize source linkage and human-study scope for the remaining tables. Do not print long InChIKeys in a narrow table; describe full-key identity checks instead. Avoid repeating a figure in a table.

Include exactly these five figures, at suitable positions within sections. Write a numbered caption for each in report order (Figure 1–5), even though the source filenames have different numbers. Captions must define sources, scope and the key limitation. Do not describe visual features that cannot be inferred from the supplied manifest/source tables. This revision replaces the old metabolic diagram with the evidence-lineage figure and adds analytical sensitivity; it must replace lengthy prose rather than duplicate it.

1. `experiment/visualization_v2/output/08_evidence_lineage.png` — Section 2, identity links, typed mechanisms and study provenance.
2. `experiment/visualization_v2/output/07_data_selection_sensitivity.png` — Section 3, alternative filter profiles and all source-group exclusions.
3. `experiment/figures/02_clinical_context.png` — Section 4, observed human PK.
4. `experiment/figures/04_psychiatric_evidence.png` — Section 5, psychiatric association evidence.
5. `experiment/figures/06_pgx_gap.png` — Section 5, PGx evidence coverage.

Keep Section 3 narrative around 100–150 words, with a 60–100 word caption. Define binding/functional (B/F) records, the strict measurement/quality rules and alternative filters concisely; use Figure 2 for exact counts rather than repeating every bar. Explain the notable dependence on PMID 37468498: it supplies both the only AC50 matched individual-drug context and the largest drop in shared screening coverage for the two fluvoxamine pairs. Do not infer independent confirmations from these two views of the same source. Define source-group removal and distinguish its range from uncertainty intervals. The diazepam/lorazepam pair in that panel is only a coverage reference.

Figure 1 should replace the long ID chain in Section 2. Its caption must distinguish the classroom INCB–PubChem crosswalk's structure keys from the official INCB PDF, pathway membership from activity, different-partner mechanistic studies from exact-pair observations, and the label retelling from an independent study. Explain these relationships naturally and concisely, using the supplied manifest. Aim for at most 100 words per figure caption. Minimize overlap between the PGx matrix and the human-study table: the latter gives study design, sample and endpoints; the figure shows the evidence gaps. State the proposed follow-up design once, in Section 6; introduce only its short research question in Section 1. Keep boilerplate limitations out of the title and avoid repeating safety or uncertainty caveats in every paragraph.

Source-table evidence and figure manifest are available in the digest; the images will be inserted during rendering. Do not request image vision or invent additional figures. Put a figure block after the paragraph that introduces it. Use only numeric inline citations, exactly matching IDs in `citation_registry`. Never use undefined [A1], [A2] or other surrogate citations. Copy each cited registry entry's id, text and url exactly into the references array; include only cited entries, and do not create any new reference. Do not duplicate the URL inside reference text. For clinical claims use the `citation_id` of the exact evidence row; a lorazepam label claim must cite the fluvoxamine label, never the alprazolam study. Analytical result statements may identify their source CSV without inventing a bibliography entry.

## Corrections established by independent source review

- Spell fluvoxamine consistently. Avoid a vague title about a “prevention framing”; describe the actual contrast and evidence integration.
- Six selected INCB anchors plus one external partner are not seven INCB-listed substances. PubChem's eighth record is the maleate form. ChEMBL free form 93 records and maleate 54 records aggregate to fluvoxamine 147; preserve the form distinction and parent ID.
- The DailyMed source is one fluvoxamine product label. Removing it removes support for BOTH PK and cognition of the lorazepam comparator in the included sources. The core pairs are diazepam–fluvoxamine and lorazepam–fluvoxamine, not a diazepam–lorazepam treatment pair.
- Reactome counts describe protein–pathway membership rows, not necessarily distinct pathways. Use a concrete source chain from `concrete_path_examples`, including R-HSA-211981. That chain is based on E05, a different-partner diltiazem study; the exact-pair PK branch is E01. Never turn membership into pathway activation.
- Some GABA receptor genes lack a Europe PMC score. Do not assign all evidence types to all genes. Clinical-precedence evidence can reuse drug/target/indication information and is not independent biological confirmation of OCD causation.
- Include one actual source-exclusion result from `source_exclusion_examples` and explain that shared screened target counts include negative records.
- Define an UNTESTED follow-up hypothesis about a prespecified CNS outcome under clinically observed coexposure, with baseline adjustment, comparator, relevant genotype/PK measurements and an outcome that would falsify it. Describe an observational design using existing clinical data; do not propose administering exposures or adjusting doses. Clearly distinguish this from the already observed diazepam PK result. No patient dataset for that follow-up has been collected here.
- Make that hypothesis specific and internally consistent: greater deterioration in standardized psychomotor performance during the first 14 days after a clinically observed new fluvoxamine prescription in existing diazepam users versus existing lorazepam users. Adjust for baseline performance, age, indication, other sedatives and exposure duration; PK/genotype can be explanatory variables if available. A sufficiently precise near-null or opposite-direction estimate would weaken this prediction; wide confidence intervals are inconclusive. These are proposed design details, not observed data. Do not predict no excess impairment and then claim no difference would contradict that prediction.
- Zero matched contexts means no qualifying comparable individually tested assay context under the stated filter. It is not a search or negative finding for combination experiments. A shared individually tested assay is not a combination experiment.
- The two core treatment pairs are diazepam–fluvoxamine and lorazepam–fluvoxamine. The regulatory source is the fluvoxamine product label's lorazepam subsection, not a lorazepam label. INCB–PubChem checks include alprazolam; PubChem–ChEMBL assay-form checks cover diazepam, lorazepam and fluvoxamine forms, without alprazolam assays. Fluvoxamine is an external partner.
- Attach citations at the paragraph level, including the candidate-selection paragraph (registry 3 for the confounded methadone case, 14 for the class-level CYP2D6/opioid study, 13 for the methylphenidate–SSRI cohort). Cite 15 for the OCD indication and 20 for Open Targets associations; ClinPGx 21 is not the indication source. Cite 1 and 4 for the distinct original studies in the diazepam/CYP2C19/pathway linkage example.

## Final source-review clarifications for future regeneration

- The two core pairs form a mechanism-led contrast across separate studies, not a direct head-to-head pharmacokinetic comparison. This repository contains published aggregate observations, not individual participant records. The alprazolam extension combines distinct studies [2,5], not their patients.
- State the strict ChEMBL inclusion rule explicitly: human-target binding/functional records with Ki/Kd/IC50/EC50, relation exactly '=', positive nM values, quality flags and potential duplicates excluded. Explain that the AC50 matched context uses PMID 37468498 while the flagged diagnostic's context uses different PMID 8978853. Both conditions having one context does not mean that it is the same context.
- The two core pairs lack included exact-pair genotype-stratified clinical-outcome evidence, and their drug-specific PGx studies use other partners or guideline synthesis [4,6,10]. The alprazolam extension does contain exact-pair genotype/PK observations [5], but no genotype-stratified clinical harm. Never describe all available PGx as different-partner evidence.
- Keep the selected codeine/CYP2D6-inhibitor-antidepressant-class candidate distinct from its broader supporting cohort [14], which includes four opioids, CYP2D6-inhibiting medications and pain-related emergency visits. Do not invent 'codeine-class' or 'methylphenidate-class' labels. Human observations include actual psychomotor outcomes [2], not only PK and label summaries.
- Figure 1's probe-inhibition and lorazepam-genotype edges require citations [11,6]. Figure 5's fluvoxamine CPIC synthesis uses [10], not methylphenidate study [7]. Use [21] if discussing the ClinPGx annotation level.

## Output contract

All content fields are plain text, not Markdown. No bold markers, LaTeX, HTML, code fences or embedded newlines in paragraphs. Do not place tables into paragraph strings. Use this shape (schema placeholders describe fields, they are not report text):

    {
      "title": "English title",
      "subtitle": "Optional concise subtitle",
      "abstract_heading": "Abstract",
      "abstract": "One compact paragraph, approximately 120–160 words",
      "sections": [
        {
          "heading": "Numbered English section heading",
          "blocks": [
            {"type": "paragraph", "text": "English paragraph"},
            {"type": "table", "caption": "Table 1. English caption", "columns": ["Column", "Column"], "rows": [["Cell", "Cell"]], "note": "Optional English note"},
            {"type": "figure", "path": "experiment/visualization_v2/output/08_evidence_lineage.png", "caption": "Figure 1. English caption"}
          ]
        }
      ],
      "references_heading": "References",
      "references": [{"id": "1", "text": "Supplied reference title and publication/record details", "url": "https://source.example/supplied-record"}]
    }

Use exactly 6 substantive sections, merging related topics: scope/identity, data linkage, assay mining, human observations, psychiatric/PGx context, and interpretation/limitations/reproducibility. The six headings themselves should be your own concise academic headings. Keep all five figures in the specified order across those sections. Every table row must have exactly as many string cells as the column list. Every number and empirical claim must be traceable to the supplied evidence, figure source table, or manifest. The final object must parse as JSON. Before returning, check citations against the fixed registry, count sections and table columns, and check that all five figure paths occur in the required order. Do not add any text outside the JSON object.
