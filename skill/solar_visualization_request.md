# Solar Pro4: concise five-figure revision

Write ONLY the JSON replacement object below. Read the embedded project skill and frozen evidence. This is a short insert into a reviewed report, not a standalone report. Existing tables and human/PGx paragraphs remain; do not repeat them. Use no tools or outside facts. English prose must be your actual Solar output.

편집 원칙: 새로 짧게 작성한다. 표·그림에 이미 적힌 숫자, ID, 유전자 목록을 문장으로 반복하지 않는다. 캡션은 각각 세 문장 이하, 45–70단어다. 이전의 긴 설명을 다시 쓰거나 한계를 여러 번 덧붙이지 않는다. 단어 제한을 넘으면 자동 반려한다.

Return this shape, without Markdown. Citation IDs are separate numeric strings from citation_registry; no inline brackets or parenthetical source numbers. Copy paths literally.

{
  "title": "English title, at most 18 words",
  "abstract": "100–120 words",
  "section_paragraphs": [
    {"section": 0, "paragraphs": [{"text": "120–160 words", "citation_ids": []}]},
    {"section": 1, "paragraphs": [{"text": "80–110 words", "citation_ids": []}]},
    {"section": 2, "paragraphs": [{"text": "100–140 words", "citation_ids": []}]},
    {"section": 5, "paragraphs": [{"text": "100–130 words", "citation_ids": []}, {"text": "100–130 words", "citation_ids": []}]}
  ],
  "figures": [
    {"path": "experiment/visualization_v2/output/08_evidence_lineage.png", "caption": "Figure 1. Your short caption.", "citation_ids": []},
    {"path": "experiment/visualization_v2/output/07_data_selection_sensitivity.png", "caption": "Figure 2. Your short caption.", "citation_ids": []},
    {"path": "experiment/figures/02_clinical_context.png", "caption": "Figure 3. Your short caption.", "citation_ids": []},
    {"path": "experiment/figures/04_psychiatric_evidence.png", "caption": "Figure 4. Your short caption.", "citation_ids": []},
    {"path": "experiment/figures/06_pgx_gap.png", "caption": "Figure 5. Your short caption.", "citation_ids": []}
  ]
}

## Paragraph roles

Abstract: question, metabolic contrast, observed diazepam PK direction, evidence limits, untested CNS hypothesis. Human evidence is NOT limited to PK/labels: E17 reports psychomotor results in 60 healthy volunteers; E03 describes cognition. Distinguish unmeasured genotype-specific clinical harm from measured unstratified psychomotor effects. Omit alternative candidates from the abstract.

Section 0: why diazepam/fluvoxamine, lorazepam/fluvoxamine and bounded alprazolam/fluvoxamine extension were selected; six INCB anchors plus external fluvoxamine. One concise sentence on alternatives: methadone case confounded; codeine candidate rests on multi-opioid/CYP2D6-inhibitor-antidepressant class data; methylphenidate/SSRI-class cohort and separate genetic study are disjoint. Do NOT invent 'codeine-class' or 'methylphenidate-class'. Citations 1,3,5,7,13,14,15,23,24 as relevant. Detailed follow-up design only in Section 5.

Section 1: explain Figure 1 joins and relation types; the table already lists databases/counts. Full-key matching establishes record correspondence. Structure keys belong to the classroom crosswalk, not official INCB PDFs. Diltiazem mechanism study differs from exact fluvoxamine evidence; membership differs from activation; E01/E02 are one study and E03 is separate. Do not enumerate keys or edges. Citations 1,4,6,11,15,16,17,18,19,23 as relevant. ID6 is lorazepam genotype; ID11 is probe inhibition.

Section 2: explain Figure 2 selection/source dependence. Strict eligibility: human-target binding/functional records, exact positive nM Ki/Kd/IC50/EC50; quality flags/potential duplicates excluded. Filters are alternatives, not stages. The AC50 context CHEMBL5291853 is PMID37468498; flagged context CHEMBL650074 is DIFFERENT PMID8978853. Only the AC50 source also drives the largest shared-coverage decrease for both fluvoxamine pairs: dependent views, not independent confirmation. The singular diazepam/lorazepam pair is only a panel B coverage reference. Shared targets include inactive records and are not toxicity scores; individual-drug tests are not mixtures. Leave counts/IDs in the figure unless essential to interpretation. Cite17. At most140 words; above180 rejected.

Section 5, first paragraph: interpret PK versus clinical outcomes, exact-pair genotype-harm gaps, source support. Exclude E01+E02 together and principal diazepam estimate loses included support; remove fluvoxamine label and BOTH lorazepam descriptions lose support. Non-systematic search, partial abstract/label dependence, separate populations limit conclusions. Do not repeat PK numbers.

Section 5, second paragraph: proposed observational hypothesis in PSYCHIATRIC OUTPATIENTS using existing clinical records. Greater first-14-day deterioration in standardized psychomotor performance after clinically observed new fluvoxamine prescription in existing diazepam versus lorazepam users. Adjust baseline performance, age, indication, other sedatives, exposure duration; PK/genotype explanatory if available. Precise near-null/opposite-direction estimate weakens prediction; imprecision inconclusive. No such patient data collected here. Briefly mention Solar authorship and offline commands python experiment/run.py and python experiment/visualization_v2/run.py. Relevant citations1,2,5,15. No administering/changing doses.

## Captions: maximum THREE sentences each, 45–70 words

Figure 1: THREE panels: A classroom/PubChem/ChEMBL identity, B typed mechanisms/UniProt/pathway membership, C two human studies with same-study label retelling. No guideline synthesis in B. Summarize relation distinctions and crosswalk provenance; do not transcribe each edge. Citations1,4,6,11,15,16,17,18,19,23.

Figure 2: TWO panels: A record counts AND matched individual-drug contexts under alternative filters; B all127 source-group exclusions, selected minima, shared screened targets including inactive. Ranges are not confidence intervals; individual-drug data are not combination tests. Leave source IDs/bar counts in figure. Cite17.

Figure 3: left plots RATIOS OF REPORTED MEANS (0.35 clearance,2.31 half-life), not original means/scales. Right describes a SEPARATE lorazepam study qualitatively. No fabricated dispersion; not head-to-head/equivalence. Cite1,15.

Figure 4: OCD MONDO_0008114 source-specific scores; gray means no returned score, not zero. Channels are not commensurate effects/risks; clinical precedent may reuse indication links. Cite20. Do not list genes.

Figure 5: coverage, not risk. Drug-specific/other-partner PGx does not fill exact-pair genotype-outcome gaps. Alprazolam23 psychiatric-patient genotype/PK and60 healthy-person psychomotor studies are separate. Cite1,2,4,5,6,10,15. ID7 is methylphenidate CES1 and does not belong here. ID10 is fluvoxamine CPIC. Omit ClinPGx1A detail to stay brief.

FINAL CHECK: one paragraph each for sections0,1,2; two short paragraphs for section5; five captions maximum3 sentences each. A caption above100 words will be rejected. Total replacement text around1,000words. Do not copy instruction prose verbatim. All citations in citation_ids only. JSON only.
