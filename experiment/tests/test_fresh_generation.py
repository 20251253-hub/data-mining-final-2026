"""Offline regression tests for the fresh report input and output contracts."""

import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from experiment import regenerate_report
from skill import compose_report, run_solar_report


ROOT = Path(__file__).resolve().parents[2]


class ReportStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "report/solar_report.json").open(encoding="utf-8") as source:
            cls.reviewed = json.load(source)

    def setUp(self):
        self.doc = copy.deepcopy(self.reviewed)

    def validate(self):
        run_solar_report.validate_document(self.doc, expected_figures=run_solar_report.REPORT_FIGURES)

    def blocks(self, kind):
        return [block for section in self.doc["sections"] for block in section["blocks"] if block["type"] == kind]

    def test_reviewed_five_figure_report_satisfies_fresh_structure(self):
        self.validate()

    def test_wrong_figure_order_is_rejected(self):
        first, second, *_ = self.blocks("figure")
        first["path"], second["path"] = second["path"], first["path"]
        with self.assertRaisesRegex(ValueError, "Figure paths or order"):
            self.validate()

    def test_correct_figure_order_in_wrong_section_is_rejected(self):
        first = self.blocks("figure")[0]
        sections = self.doc["sections"]
        sections[1]["blocks"].remove(first)
        sections[0]["blocks"].append(first)
        with self.assertRaisesRegex(ValueError, "Figures must occur in sections"):
            self.validate()

    def test_new_generation_requires_exactly_six_sections(self):
        self.doc["sections"].append(copy.deepcopy(self.doc["sections"][-1]))
        with self.assertRaisesRegex(ValueError, "six substantive sections"):
            self.validate()

    def test_caption_identifies_the_correct_display_item(self):
        for kind in ("figure", "table"):
            with self.subTest(kind=kind):
                self.doc = copy.deepcopy(self.reviewed)
                block = self.blocks(kind)[0]
                self.validate()
                original = block['caption']
                block['caption'] = re.sub(rf'^({kind}\s+)1(?=[\s.:])',
                                          lambda match: match[1] + '2', original,
                                          count=1, flags=re.IGNORECASE)
                self.assertNotEqual(original, block['caption'], 'The deliberate number mutation must occur.')
                with self.assertRaises(ValueError):
                    self.validate()

    def test_table_cell_count_must_match_column_count(self):
        self.blocks("table")[0]["rows"][0].pop()
        with self.assertRaisesRegex(ValueError, "Invalid table row"):
            self.validate()

    def test_citations_have_corresponding_reference_ids(self):
        first = self.blocks("paragraph")[0]
        first["text"] += " [99999]"
        with self.assertRaisesRegex(ValueError, "reference IDs"):
            self.validate()

    def test_reference_ids_are_unique(self):
        self.doc["references"].append(copy.deepcopy(self.doc["references"][0]))
        with self.assertRaisesRegex(ValueError, "IDs duplicated"):
            self.validate()

    def test_editorial_instruction_cannot_be_report_prose(self):
        cases = (
            'Findings belong in another section and require their own citation if restated.',
            'The two results are described in separate clauses.',
            'The source limitation can be stated once.',
            'No additional columns are appended when describing the association scores.',
            'The scores are not repeated in the accompanying paragraph.',
        )
        for phrase in cases:
            with self.subTest(phrase=phrase), self.assertRaisesRegex(ValueError, 'Writing instructions leaked'):
                self.doc = copy.deepcopy(self.reviewed)
                self.blocks('paragraph')[0]['text'] += ' ' + phrase
                self.validate()

    def test_detects_combination_search_claim_in_caption(self):
        self.blocks('figure')[1]['caption'] += ' Zero comparable contexts is a search result for combination trials.'
        with self.assertRaisesRegex(ValueError, 'not a combination-trial search result'):
            self.validate()

    def test_detects_conflation_of_association_scores_and_evidence_rows_in_table(self):
        self.blocks('table')[1]['rows'][0][0] = 'The association scores were derived from the 302 evidence records.'
        with self.assertRaisesRegex(ValueError, 'returned separately from the 302 evidence records'):
            self.validate()

    def test_accepts_precisely_limited_method_statements(self):
        self.blocks('figure')[1]['caption'] += (
            ' Zero comparable contexts is not a search result for combination trials.'
            ' The strict profile found no comparable individually tested assay contexts in this dataset.'
        )
        self.blocks('paragraph')[0]['text'] += (
            ' Open Targets returned association scores separately from the 302 evidence records.'
            ' The scores were not derived from the 302 evidence records.'
        )
        self.validate()

    def test_scores_guard_uses_local_negation_instead_of_ignoring_every_negative_sentence(self):
        cases = (
            'Scores were calculated from 302 evidence rows.',
            'Scores are not clinical probabilities and were computed from 302 evidence records.',
            'Per-source scores were derived from the 302 Open Targets evidence records.',
        )
        for phrase in cases:
            with self.subTest(phrase=phrase), self.assertRaisesRegex(ValueError, 'returned separately'):
                run_solar_report.validate_claim_boundaries(phrase)
        run_solar_report.validate_claim_boundaries('The scores cannot be computed from the 302 evidence rows.')

    def test_legacy_prose_gate_rejects_comparison_without_prediction_direction(self):
        hypothesis = (
            'We would compare deterioration in standardized psychomotor performance over 14 days '
            'in psychiatric outpatients using diazepam versus lorazepam.'
        )
        with self.assertRaisesRegex(ValueError, 'Section 6 must predict greater deterioration'):
            run_solar_report.validate_directional_hypothesis(
                {'blocks': [{'type': 'paragraph', 'text': hypothesis}]})

    def test_prespecified_hypothesis_requires_the_correct_comparison_direction(self):
        for bridge in ('vs.', 'versus', 'than', 'compared to', 'compared with'):
            with self.subTest(bridge=bridge):
                paragraph = ('The hypothesis predicts greater deterioration in standardized psychomotor '
                             f'performance over the first 14 days in psychiatric outpatients using diazepam {bridge} lorazepam.')
                run_solar_report.validate_directional_hypothesis({'blocks': [{'type': 'paragraph', 'text': paragraph}]})
        reversed_comparison = (
            'The hypothesis predicts greater deterioration in 14-day psychomotor performance '
            'in psychiatric outpatients using lorazepam compared with diazepam.'
        )
        with self.assertRaisesRegex(ValueError, 'Section 6 must predict greater deterioration'):
            run_solar_report.validate_directional_hypothesis(
                {'blocks': [{'type': 'paragraph', 'text': reversed_comparison}]})

    def test_does_not_accept_a_negated_hypothesis_as_a_directional_prediction(self):
        for prediction in ('predicts no', 'predicts not', 'does not predict'):
            with self.subTest(prediction=prediction), self.assertRaisesRegex(ValueError, 'Section 6 must predict'):
                sentence = (f'The hypothesis {prediction} greater deterioration in 14-day psychomotor '
                            'performance among psychiatric outpatients using diazepam versus lorazepam.')
                run_solar_report.validate_directional_hypothesis({'blocks': [{'type': 'paragraph', 'text': sentence}]})

    def test_correct_prediction_can_state_what_would_refute_it(self):
        sentence = ('The hypothesis predicts greater deterioration in 14-day psychomotor performance '
                    'among psychiatric outpatients using diazepam versus lorazepam. A precise estimate of no greater '
                    'deterioration would weaken this prediction.')
        run_solar_report.validate_directional_hypothesis({'blocks': [{'type': 'paragraph', 'text': sentence}]})


class FreshCompositionTests(unittest.TestCase):
    def setUp(self):
        self.source_ids = ["1", "2", "3", "4", "5", "6", "7", "10", "12", "13", "14"]
        self.registry = {
            source_id: {"id": source_id, "text": f"Fixture reference {source_id}",
                        "url": f"https://example.org/fixture/{source_id}"}
            for source_id in [*self.source_ids, "20"]
        }
        self.content = {
            "title": "Fixture title",
            "abstract_heading": "Fixture abstract heading",
            "abstract": "Fixture abstract text.",
            "references_heading": "Fixture references heading",
            "sections": [],
        }
        figure_counts = [0, 1, 1, 1, 2, 0]
        figure_index = 0
        for i, figure_count in enumerate(figure_counts, 1):
            figures = []
            for _ in range(figure_count):
                figure_index += 1
                figures.append({"caption": f"Fixture figure caption {figure_index}.",
                                "citation_ids": ["10"]})
            section = {
                "heading": f"Fixture heading {i}",
                "paragraphs": [{"text": f"Fixture paragraph {i} — café.", "citation_ids": [str(i)]}],
                "figures": figures,
            }
            if i in (1, 2, 4):
                section["table"] = {"caption": f"Fixture table at section {i}.", "citation_ids": ["7"],
                                    "columns": ["Label", "Value"], "rows": [[f"Fixture row {i}", "0.40"]],
                                    "note": "Fixture table note."}
            self.content["sections"].append(section)
        self.content["sections"][0]["paragraphs"][0]["citation_ids"].extend(["3", "7", "12", "13", "14"])
        self.content["sections"][3]["table"]["rows"][0][1] = (
            "Mean clearance 0.40 to 0.14 mL/min/kg; half-life 51 to 118 hours; both p<0.01.")
        self.content["sections"][5]["paragraphs"].append({
            "text": ("Fixture prediction of greater deterioration in 14-day psychomotor performance "
                     "among psychiatric outpatients using diazepam versus lorazepam."),
            "citation_ids": ["6"],
        })

    def compose(self):
        return compose_report.compose(self.content, self.registry)

    def test_fresh_source_composes_with_unchanged_narrative_and_registry_citations(self):
        snapshot = copy.deepcopy(self.content)
        doc = self.compose()
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        self.assertEqual(self.content, snapshot)
        for field in ("title", "abstract_heading", "abstract", "references_heading"):
            with self.subTest(field=field):
                self.assertEqual(doc[field], self.content[field])
        self.assertEqual(doc["references"], [self.registry[source_id] for source_id in self.source_ids])
        figure_number = table_number = 0
        for i, (source, composed) in enumerate(zip(self.content["sections"], doc["sections"]), 1):
            with self.subTest(section=i):
                self.assertEqual(composed["heading"], f'{i}. {source["heading"]}')
                paragraphs = [b for b in composed["blocks"] if b["type"] == "paragraph"]
                self.assertEqual([b["text"] for b in paragraphs],
                                 [f'{p["text"]} [{", ".join(p["citation_ids"])}]' for p in source["paragraphs"]])
                figures = [b for b in composed["blocks"] if b["type"] == "figure"]
                self.assertEqual(len(figures), len(source["figures"]))
                for written, placed in zip(source["figures"], figures):
                    figure_number += 1
                    self.assertEqual(placed["caption"], f'Figure {figure_number}. {written["caption"]} [10]')
                    self.assertEqual(placed["path"], run_solar_report.REPORT_FIGURES[figure_number - 1])
                if "table" in source:
                    table_number += 1
                    table = next(b for b in composed["blocks"] if b["type"] == "table")
                    self.assertEqual(table["caption"], f'Table {table_number}. {source["table"]["caption"]} [7]')
                    for field in ("columns", "rows", "note"):
                        self.assertEqual(table[field], source["table"][field])

    def test_existing_correct_numbers_are_not_repeated(self):
        section = self.content["sections"][1]
        section["heading"] = "2. Existing heading"
        section["figures"][0]["caption"] = "Figure 1. Existing caption."
        section["table"]["caption"] = "Table 2. Existing table caption."
        composed = self.compose()["sections"][1]
        self.assertEqual(composed["heading"], "2. Existing heading")
        self.assertIn("Figure 1. Existing caption. [10]", [b.get("caption") for b in composed["blocks"]])
        self.assertIn("Table 2. Existing table caption. [7]", [b.get("caption") for b in composed["blocks"]])

    def test_rejects_unknown_and_duplicate_citation_ids(self):
        paragraph = self.content["sections"][0]["paragraphs"][0]
        for ids, error in [(["99"], "supplied registry"), (["1", "1"], "Duplicate citation IDs")]:
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, error):
                paragraph["citation_ids"] = ids
                self.compose()

    def test_rejects_missing_figure_caption(self):
        del self.content["sections"][1]["figures"][0]["caption"]
        with self.assertRaisesRegex(ValueError, "nonempty narrative string"):
            self.compose()

    def test_rejects_missing_required_table(self):
        del self.content["sections"][3]["table"]
        with self.assertRaisesRegex(ValueError, "Section 4 requires its new Solar-authored table"):
            self.compose()

    def test_rejects_wrong_section_number(self):
        self.content["sections"][1]["heading"] = "5. Incorrect label"
        with self.assertRaisesRegex(ValueError, "Incorrect Solar section number"):
            self.compose()

    def test_preserves_inline_citations_and_only_appends_new_metadata_ids(self):
        section = self.content["sections"][0]
        paragraph = section["paragraphs"][0]
        paragraph.update(text="Fixture statement [1, 2, 3] with the citation in place.",
                         citation_ids=["1", "3", "7", "12", "13", "14"])
        table = section["table"]
        table["rows"][0][0] = "Fixture cell cited here [20]"
        table["citation_ids"] = ["7", "20"]
        doc = self.compose()
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        composed_paragraph, composed_table = doc["sections"][0]["blocks"]
        self.assertEqual(composed_paragraph["text"], f'{paragraph["text"]} [7, 12, 13, 14]')
        self.assertEqual(composed_table["rows"], table["rows"])
        self.assertEqual(composed_table["caption"], f'Table 1. {table["caption"]} [7]')
        self.assertEqual(doc["references"][-1], self.registry["20"])

    def test_rejects_invalid_inline_citation_labels(self):
        paragraph = self.content["sections"][0]["paragraphs"][0]
        cases = [
            ("[999]", "absent from the registry"),
            ("[A1]", "malformed inline citation label"),
            ("[1,]", "malformed inline citation label"),
            ("[1", "Unbalanced inline citation brackets"),
            ("1]", "Unbalanced inline citation brackets"),
        ]
        for label, error in cases:
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, error):
                paragraph["text"] = f"Fixture claim {label}"
                self.compose()

    def test_rejects_heading_or_caption_with_only_its_number(self):
        section = self.content["sections"][1]
        cases = [(section, "heading", "2."), (section["figures"][0], "caption", "Figure 1."),
                 (section["table"], "caption", "Table 2.")]
        for item, field, numbered in cases:
            original = item[field]
            with self.subTest(numbered=numbered), self.assertRaisesRegex(ValueError, "nonempty narrative string"):
                item[field] = numbered
                self.compose()
            item[field] = original

    def test_optional_table_note_can_be_omitted(self):
        del self.content["sections"][0]["table"]["note"]
        doc = self.compose()
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        table = next(b for b in doc["sections"][0]["blocks"] if b["type"] == "table")
        self.assertNotIn("note", table)

    def test_caption_length_goal_does_not_discard_valid_model_text(self):
        caption = " ".join(["Fixture"] * 115) + "."
        self.content["sections"][1]["figures"][0]["caption"] = caption
        doc = self.compose()
        run_solar_report.validate_document(doc, expected_figures=run_solar_report.REPORT_FIGURES)
        figure = next(b for b in doc["sections"][1]["blocks"] if b["type"] == "figure")
        self.assertEqual(figure["caption"], f"Figure 1. {caption} [10]")


class FreshDigestTests(unittest.TestCase):
    def test_profile_context_counts_and_members_are_reported_at_their_own_units(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for directory in ("skill", "experiment/results", "experiment/visualization_v2",
                              "data/curated", "data/processed", "data/provenance", "data/raw/public"):
                shutil.copytree(ROOT / directory, root / directory, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copyfile(ROOT / "experiment/analyze.py", root / "experiment/analyze.py")
            (root / "report").mkdir()
            run = subprocess.run([sys.executable, "-X", "utf8", "skill/build_report_digest.py"],
                                 cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr)
            with (root / "report/solar_evidence_digest.json").open(encoding="utf-8") as result:
                tables = json.load(result)["tables"]

        self.assertEqual(tables["profile_context_counts"], [
            {"profile": "strict_primary", "matched_contexts": "0"},
            {"profile": "include_AC50_sensitivity", "matched_contexts": "1"},
            {"profile": "allow_flagged_ranges_diagnostic", "matched_contexts": "1"},
        ])
        memberships = {row["assay_chembl_id"]: row["member_drugs"] for row in tables["shared_context_members"]}
        self.assertEqual(memberships, {"CHEMBL5291853": ["diazepam", "fluvoxamine"],
                                       "CHEMBL650074": ["diazepam", "lorazepam"]})
        per_drug = tables["quantitative_filter_sensitivity"]
        self.assertEqual(len(per_drug), 9)
        for row in per_drug:
            self.assertFalse(any("context" in key for key in row))


class FreshInputTests(unittest.TestCase):
    data_inputs = {
        "data/curated/clinical_evidence.csv": "evidence_id\nE01\n",
        "data/processed/public_molecules.csv": "molecule_chembl_id\nCHEMBL12\n",
        "data/provenance/public_retrieval_summary.json": "{}\n",
        "data/raw/public/chembl/record.json": "{}\n",
    }
    stale_files = (
        ".git/config",
        ".omx/history/previous_session.json",
        "history/old_report.json",
        "output/final_report.docx",
        "report/solar_report.json",
        "report/visualization_base.json",
        "report/generation_manifest.json",
        "report/private/previous_run/response.json",
        "report/final_report.pdf",
        "experiment/results/verification.json",
        "experiment/figures/02_clinical_context.png",
        "experiment/visualization_v2/output/07_data_selection_sensitivity.png",
        "skill/solved_report_example.md",
        "data/source/classroom_original.xlsx",
        "data/raw/support/archived_label.xml",
        ".env",
    )

    @staticmethod
    def write(source, relative, text):
        path = source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def make_source(self, root, *, omit=()):
        source = root / "public_source"
        for relative in regenerate_report.PUBLIC_CODE:
            self.write(source, relative, f"fake script for fixture: {relative}\n")
        for relative, text in self.data_inputs.items():
            if relative not in omit:
                self.write(source, relative, text)
        return source.resolve()

    def test_copies_a_public_source_tree_with_no_git_checkout(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = self.make_source(root)
            project = root / "clean_project"
            self.assertFalse((source / ".git").exists())
            hashes = regenerate_report.copy_inputs(source, project)
            self.assertEqual(set(hashes), set(regenerate_report.PUBLIC_CODE) | set(self.data_inputs))
            self.assertEqual(list((project / "report").iterdir()), [])
            for relative in self.data_inputs:
                self.assertEqual((project / relative).read_bytes(), (source / relative).read_bytes())

    def test_existing_reports_and_private_files_are_excluded(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = self.make_source(root)
            project = root / "clean_project"
            for relative in self.stale_files:
                self.write(source, relative, "PLANTED_HISTORICAL_REPORT_SENTINEL\n")
            hashes = regenerate_report.copy_inputs(source, project)
            for relative in self.stale_files:
                with self.subTest(relative=relative):
                    self.assertNotIn(relative, hashes)
                    self.assertFalse((project / relative).exists())
            self.assertEqual(list((project / "report").iterdir()), [])

    def test_public_input_directory_redirected_outside_source_is_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = self.make_source(root, omit=("data/curated/clinical_evidence.csv",))
            external = self.write(root, "external/prior_report.csv", "PLANTED_PRIVATE_DATA\n")
            link = source / "data/curated"
            try:
                link.symlink_to(external.parent, target_is_directory=True)
            except (NotImplementedError, OSError) as exc:
                if os.name != "nt" or getattr(exc, "winerror", None) != 1314:
                    self.skipTest(f"Symlink creation unavailable in this test environment: {exc}")
                # Windows may reserve symlink creation for administrators. A
                # junction exercises the real redirected-parent path without elevation.
                subprocess.run(
                    ["powershell.exe", "-NoProfile", "-Command",
                     "$null = New-Item -ItemType Junction -Path $env:INCB_TEST_LINK "
                     "-Target $env:INCB_TEST_TARGET -ErrorAction Stop"],
                    env={**os.environ, "INCB_TEST_LINK": str(link), "INCB_TEST_TARGET": str(external.parent)},
                    capture_output=True,
                    check=True,
                    timeout=15,
                )
            self.assertEqual(link.resolve(), external.parent)
            project = root / "clean_project"
            with self.assertRaisesRegex(ValueError, "redirected public input"):
                regenerate_report.copy_inputs(source, project)
            self.assertFalse((project / "data/curated/prior_report.csv").exists())


if __name__ == "__main__":
    unittest.main()
