"""Lay out the Solar report JSON in Word and verify its text round trip."""

import argparse
from base64 import b64encode
import hashlib
from html import escape
import io
import json
import os
from pathlib import Path
import re
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph


ROOT = Path(__file__).resolve().parents[1]
INK = RGBColor.from_string("243643")
ACCENT = RGBColor.from_string("24465B")
MUTED = RGBColor.from_string("455965")
FULL_WIDTH_FIGURES = {
    "experiment/visualization_v2/output/08_evidence_lineage.png",
    "experiment/visualization_v2/output/07_data_selection_sensitivity.png",
    "experiment/figures/04_psychiatric_evidence.png",
}
PRINT_CSS = """
@page { size: A4; margin: 1.7cm; @bottom-right { content: counter(page); font-size: 9pt; } }
body { color: #243643; font: 10.5pt/1.38 Calibri, "Segoe UI", sans-serif; }
h1, h2 { color: #24465b; line-height: 1.15; break-after: avoid; }
h1 { font-size: 28pt; margin: 0 0 6pt; }
h2 { font-size: 15pt; margin: 13pt 0 5pt; }
p { margin: 0 0 6pt; orphans: 2; widows: 2; }
article { white-space: pre-wrap; }
.subtitle { font-size: 13pt; color: #455965; margin-bottom: 10pt; }
.caption, figcaption, .note, .reference { font-size: 9.5pt; color: #455965; }
.caption { break-after: avoid; margin-top: 6pt; }
table { border-collapse: collapse; width: 100%; table-layout: fixed; font-size: 9pt; margin-bottom: 6pt; }
thead { display: table-header-group; }
tr, figure, .reference { break-inside: avoid; }
th, td { padding: 3pt 5pt; border: 1px solid white; overflow-wrap: anywhere; vertical-align: top; }
th { background: #24465b; color: white; text-align: left; }
td { background: #f9fbfc; }
tr:nth-child(odd) td { background: #edf3f6; }
th, td { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
figure { margin: 4pt 0 8pt; }
img { display: block; max-width: 100%; max-height: 3.5in; margin: 3pt auto; }
.reference { overflow-wrap: anywhere; }
"""
FULL_WIDTH_PRINT_CSS = """
@page { margin-left: 16mm; margin-right: 16mm; }
body { margin-left: 0; margin-right: 0; }
.full-width-figure img { width: 100%; height: auto; max-height: none; }
table:has(+ .note) { break-after: avoid-page; margin-bottom: 4pt; }
table + .note { break-before: avoid-page; break-inside: avoid; line-height: 1.25; }
.reference { line-height: 1.20; margin-bottom: 4pt; }
"""


def string(value, field, *, allow_empty=False):
    if not isinstance(value, str) or (not value.strip() and not allow_empty):
        raise ValueError(f"{field} must be a {'string' if allow_empty else 'nonempty string'}.")
    return value


def items(value, field, *, allow_empty=False):
    if not isinstance(value, list) or (not value and not allow_empty):
        raise ValueError(f"{field} must be a {'list' if allow_empty else 'nonempty list'}.")
    return value


def configure(document, full_width):
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(1.7)
    # A4 with 16 mm margins leaves the 178 mm these figures were designed for.
    section.left_margin = section.right_margin = Cm(1.6 if full_width else 1.7)
    section.footer_distance = Cm(0.8)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    normal.paragraph_format.line_spacing = 1.12
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.widow_control = True

    for name, size, color, bold in [
        ("Title", 28, ACCENT, True),
        ("Subtitle", 13, MUTED, False),
        ("Heading 1", 15, ACCENT, True),
    ]:
        style = document.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = color
        style.font.bold = bold
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.keep_together = True
        style.paragraph_format.space_after = Pt(5)

    for name, size in [("Report Caption", 9.5), ("Report Note", 9), ("Report Reference", 9.5)]:
        style = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = normal
        style.font.size = Pt(size)
        style.font.color.rgb = MUTED
        style.paragraph_format.keep_together = True
        style.paragraph_format.space_after = Pt(6)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = footer.add_run()
    run.font.name = "Calibri"
    run.font.size = Pt(9)
    run.font.color.rgb = MUTED
    page = OxmlElement("w:fldSimple")
    page.set(qn("w:instr"), "PAGE")
    footer._p.append(page)
    return section.page_width - section.left_margin - section.right_margin


def style_cell(cell, value, *, header, stripe):
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.line_spacing = 1.04
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = header
    run = paragraph.add_run(value)
    run.font.size = Pt(9)
    run.bold = header
    if header:
        run.font.color.rgb = RGBColor.from_string("FFFFFF")
    shade = OxmlElement("w:shd")
    shade.set(qn("w:val"), "clear")
    shade.set(qn("w:fill"), "24465B" if header else ("EDF3F6" if stripe else "F9FBFC"))
    cell._tc.get_or_add_tcPr().append(shade)


def deterministic_zip(document):
    buffer = io.BytesIO()
    document.save(buffer)
    result = io.BytesIO()
    with ZipFile(buffer) as package, ZipFile(result, "w", ZIP_DEFLATED) as fixed:
        for name in sorted(package.namelist()):
            entry = ZipInfo(name)
            fixed.writestr(entry, package.read(name), compress_type=ZIP_DEFLATED)
    return result.getvalue()


def write_atomically(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp_path = Path(temp.name)
            temp.write(data)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def render(source, include_html=False):
    report = json.loads(source)
    full_width = any(
        block.get("type") == "figure" and block.get("path") in FULL_WIDTH_FIGURES
        for section in report["sections"] for block in section["blocks"]
    )
    document = Document()
    width = configure(document, full_width)
    inventory = []
    expected_paragraphs = []
    figure_assets = []
    table_count = 0
    print_css = PRINT_CSS + (FULL_WIDTH_PRINT_CSS if full_width else "")
    html = ['<!doctype html><html lang="en"><meta charset="utf-8">',
            f"<title>{escape(report['title'])}</title><style>{print_css}</style><article>"]

    def record(value, field, *, allow_empty=False):
        value = string(value, field, allow_empty=allow_empty)
        inventory.append({"field": field, "text": value})
        return value

    def add(value, field, style=None):
        value = record(value, field)
        expected_paragraphs.append(value)
        if include_html:
            tag, css_class = {
                "Title": ("h1", ""),
                "Heading 1": ("h2", ""),
                "Subtitle": ("p", ' class="subtitle"'),
                "Report Caption": ("p", ' class="caption"'),
                "Report Note": ("p", ' class="note"'),
            }.get(style, ("p", ""))
            html.append(f"<{tag}{css_class}>{escape(value)}</{tag}>")
        return document.add_paragraph(value, style)

    add(report["title"], "title", "Title")
    document.core_properties.title = report["title"]
    document.core_properties.author = ""
    document.core_properties.last_modified_by = ""
    if "subtitle" in report:
        add(report["subtitle"], "subtitle", "Subtitle")
    if "abstract_heading" in report:
        add(report["abstract_heading"], "abstract_heading", "Heading 1")
    add(report["abstract"], "abstract")
    for section_index, section in enumerate(items(report["sections"], "sections")):
        section_key = f"sections[{section_index}]"
        add(section["heading"], f"{section_key}.heading", "Heading 1")
        for block_index, block in enumerate(items(section["blocks"], f"{section_key}.blocks")):
            key = f"{section_key}.blocks[{block_index}]"
            if block["type"] == "paragraph":
                add(block["text"], f"{key}.text")
            elif block["type"] == "table":
                add(block["caption"], f"{key}.caption", "Report Caption").paragraph_format.keep_with_next = True
                columns = items(block["columns"], f"{key}.columns")
                rows = items(block["rows"], f"{key}.rows")
                if include_html:
                    html.append("<table><thead>")
                table = document.add_table(rows=0, cols=len(columns))
                table.autofit = False
                column_width = int(width / len(columns))
                for column in table.columns:
                    column.width = column_width
                for row_index, values in enumerate([columns, *rows]):
                    header = row_index == 0
                    row_key = f"{key}.columns" if header else f"{key}.rows[{row_index - 1}]"
                    if len(items(values, row_key)) != len(columns):
                        raise ValueError(f"{row_key} width differs from the header.")
                    row = table.add_row()
                    row_props = row._tr.get_or_add_trPr()
                    row_props.append(OxmlElement("w:cantSplit"))
                    if header:
                        row_props.append(OxmlElement("w:tblHeader"))
                    if include_html:
                        html.append("<tr>")
                    cell_tag = "th" if header else "td"
                    for col_index, (cell, value) in enumerate(zip(row.cells, values)):
                        value = record(value, f"{row_key}[{col_index}]", allow_empty=not header)
                        expected_paragraphs.append(value)
                        cell.width = column_width
                        style_cell(cell, value, header=header, stripe=row_index % 2 == 1)
                        if include_html:
                            html.append(f"<{cell_tag}>{escape(value)}</{cell_tag}>")
                    if include_html:
                        html.append("</tr></thead><tbody>" if header else "</tr>")
                if include_html:
                    html.append("</tbody></table>")
                if "note" in block:
                    add(block["note"], f"{key}.note", "Report Note")
                table_count += 1
            elif block["type"] == "figure":
                path = string(block["path"], f"{key}.path")
                use_full_width = path in FULL_WIDTH_FIGURES
                if not use_full_width and not re.fullmatch(r"experiment/figures/[a-zA-Z0-9_-]+\.png", path):
                    raise ValueError(f"{key}.path must identify a repository figure PNG.")
                figure = ROOT / path
                if figure.resolve() != figure:
                    raise ValueError(f"{key}.path must identify an unredirected file.")
                figure_bytes = figure.read_bytes()
                if not figure_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError(f"Invalid PNG at {path}.")
                paragraph = document.add_paragraph()
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph.paragraph_format.keep_with_next = True
                paragraph.paragraph_format.space_before = Pt(3)
                paragraph.paragraph_format.space_after = Pt(3)
                picture = paragraph.add_run().add_picture(io.BytesIO(figure_bytes), width=width)
                if not use_full_width and picture.height > Inches(3.5):
                    picture.width = round(picture.width * Inches(3.5) / picture.height)
                    picture.height = Inches(3.5)
                add(block["caption"], f"{key}.caption", "Report Caption")
                if include_html:
                    html.pop()
                    encoded = b64encode(figure_bytes).decode("ascii")
                    caption = escape(block["caption"])
                    css_class = ' class="full-width-figure"' if use_full_width else ""
                    html.append(f'<figure{css_class}><img src="data:image/png;base64,{encoded}" alt=""><figcaption>{caption}</figcaption></figure>')
                figure_assets.append({"path": path, "sha256": hashlib.sha256(figure_bytes).hexdigest()})
            else:
                raise ValueError(f"{key} has an unsupported block type.")

    if "references_heading" in report:
        add(report["references_heading"], "references_heading", "Heading 1")
    for index, reference in enumerate(items(report["references"], "references", allow_empty=True)):
        key = f"references[{index}]"
        ref_id = record(reference["id"], f"{key}.id")
        ref_text = record(reference["text"], f"{key}.text")
        entry = f"[{ref_id}] {ref_text}"
        if "url" in reference:
            url = record(reference["url"], f"{key}.url")
            entry += f"\n{url}"
        expected_paragraphs.append(entry)
        document.add_paragraph(entry, "Report Reference")
        if include_html:
            html.append(f'<p class="reference">{escape(entry)}</p>')

    result = deterministic_zip(document)
    reopened = Document(io.BytesIO(result))
    visible_text = [Paragraph(element, reopened._body).text for element in reopened._body._element.xpath(".//w:p")]
    if [value for value in visible_text if value] != [value for value in expected_paragraphs if value]:
        raise ValueError("Rendered DOCX paragraph and table text differs from the source.")
    manifest = {
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "docx_sha256": hashlib.sha256(result).hexdigest(),
        "text_round_trip_pass": True,
        "table_count": table_count,
        "figure_assets": figure_assets,
        "text_fields": inventory,
    }
    print_html = ("".join(html) + "</article></html>") if include_html else None
    return result, manifest, print_html


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "report/solar_report.json")
    parser.add_argument("--output", type=Path, default=ROOT / "report/final_report.docx")
    parser.add_argument("--html-output", type=Path, help="Also write a local print layout for Chromium.")
    args = parser.parse_args()
    source = args.input.resolve()
    output = args.output.resolve()
    manifest_path = output.with_name("render_manifest.json")
    separate_paths = {source, output, manifest_path}
    html_file = args.html_output.resolve() if args.html_output else None
    if len(separate_paths) != 3 or output.suffix.lower() != ".docx" or html_file in separate_paths:
        parser.error("Input, DOCX output, and render manifest must have distinct paths.")
    try:
        result, manifest, print_html = render(source.read_bytes(), include_html=html_file is not None)
        manifest["source_file"] = source.name
        manifest["docx_file"] = output.name
        write_atomically(output, result)
        write_atomically(manifest_path, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        if html_file is not None:
            write_atomically(html_file, print_html.encode("utf-8"))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.exit(1, f"Report rendering failed: {exc}\n")
    print(f"DOCX written to {output} ({manifest['docx_sha256']})")


if __name__ == "__main__":
    main()
