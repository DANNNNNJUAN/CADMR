"""Render the approved Section 03 and Appendices B/E as an internal PDF preview."""

from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
from pathlib import Path

import pdfplumber
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import (
    Frame,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
SECTION03 = ROOT / "writing/sections/03_cadmr_bench/final.md"
APPENDIX = ROOT / "writing/sections/10_appendix/final.md"
OUTPUT_PDF = ROOT / "output/pdf/cadmr_section03_appendices_be_internal_preview.pdf"
OUTPUT_TEX = ROOT / "overleaf_preview/sections/03_appendix_be_internal.tex"
QA_ROOT = ROOT / "writing/previews/section03_appendix_be_internal"
QA_REPORT = QA_ROOT / "qa_report.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def register_fonts() -> None:
    paths = {
        "PreviewSerif": "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
        "PreviewSerif-Bold": "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
        "PreviewSerif-Italic": "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf",
        "PreviewSans": "/System/Library/Fonts/Supplemental/Arial.ttf",
        "PreviewSans-Bold": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "PreviewMono": "/System/Library/Fonts/Supplemental/Andale Mono.ttf",
    }
    for name, path in paths.items():
        pdfmetrics.registerFont(TTFont(name, path))
    pdfmetrics.registerFontFamily(
        "PreviewSerif",
        normal="PreviewSerif",
        bold="PreviewSerif-Bold",
        italic="PreviewSerif-Italic",
    )
    pdfmetrics.registerFontFamily(
        "PreviewSans", normal="PreviewSans", bold="PreviewSans-Bold"
    )


def plain_math(text: str) -> str:
    replacements = {
        r"\rightarrow": " -> ",
        r"\qquad": "    ",
        r"\ldots": "...",
        r"\Pi": "Pi",
        r"\pi": "pi",
        r"\Gamma": "Gamma",
        r"\theta": "theta",
        r"\forall": "for all ",
        r"\in": " in ",
        r"\neg": "not ",
        r"\wedge": " AND ",
        r"\times": " x ",
        r"\left": "",
        r"\right": "",
        r"\mathcal{A}": "A",
        r"\{": "{",
        r"\}": "}",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    text = re.sub(
        r"\\(?:operatorname|mathrm|text|mathcal|mathbb)\{([^{}]+)\}",
        r"\1",
        text,
    )
    text = re.sub(r"\\hat\s*([A-Za-z])", r"\1_hat", text)
    text = text.replace("$", "").replace("\\", "")
    text = re.sub(r"\]\s+1\[", "] x 1[", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def inline_markup(text: str) -> str:
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u2192", "->")
    text = re.sub(
        r"\[@([^\]]+)\]",
        lambda match: "[" + match.group(1).replace("; @", "; ") + "]",
        text,
    )
    text = plain_math(text)
    tokens: dict[str, str] = {}

    def stash(value: str) -> str:
        key = f"@@TOKEN{len(tokens)}@@"
        tokens[key] = value
        return key

    text = re.sub(
        r"`([^`]+)`",
        lambda match: stash(
            f'<font name="PreviewMono" size="8.4">{html.escape(match.group(1))}</font>'
        ),
        text,
    )
    text = re.sub(
        r"\*\*([^*]+)\*\*",
        lambda match: stash(f"<b>{html.escape(match.group(1))}</b>"),
        text,
    )
    text = html.escape(text)
    for key, value in tokens.items():
        text = text.replace(html.escape(key), value)
    return text


def styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "PreviewTitle",
            parent=base["Title"],
            fontName="PreviewSans-Bold",
            fontSize=22,
            leading=27,
            textColor=colors.HexColor("#17324D"),
            alignment=TA_LEFT,
            spaceAfter=16,
        ),
        "subtitle": ParagraphStyle(
            "PreviewSubtitle",
            parent=base["Normal"],
            fontName="PreviewSans",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#3E566E"),
            spaceAfter=10,
        ),
        "banner": ParagraphStyle(
            "PreviewBanner",
            parent=base["Normal"],
            fontName="PreviewSans-Bold",
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#7A3218"),
            backColor=colors.HexColor("#FFF1E8"),
            borderColor=colors.HexColor("#E3A178"),
            borderWidth=0.7,
            borderPadding=8,
            spaceBefore=8,
            spaceAfter=18,
        ),
        "h1": ParagraphStyle(
            "PreviewH1",
            parent=base["Heading1"],
            fontName="PreviewSans-Bold",
            fontSize=17,
            leading=21,
            textColor=colors.HexColor("#17324D"),
            spaceAfter=12,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "PreviewH2",
            parent=base["Heading2"],
            fontName="PreviewSans-Bold",
            fontSize=12.5,
            leading=16,
            textColor=colors.HexColor("#24567A"),
            spaceBefore=10,
            spaceAfter=7,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "PreviewBody",
            parent=base["BodyText"],
            fontName="PreviewSerif",
            fontSize=9.4,
            leading=13.4,
            textColor=colors.HexColor("#202A33"),
            alignment=TA_LEFT,
            spaceAfter=7,
        ),
        "bullet": ParagraphStyle(
            "PreviewBullet",
            parent=base["BodyText"],
            fontName="PreviewSerif",
            fontSize=9.2,
            leading=13,
            leftIndent=14,
            firstLineIndent=-7,
            bulletIndent=4,
            spaceAfter=4,
        ),
        "status": ParagraphStyle(
            "PreviewStatus",
            parent=base["Normal"],
            fontName="PreviewSans-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#365A43"),
            backColor=colors.HexColor("#EBF5EE"),
            borderPadding=6,
            spaceAfter=10,
        ),
        "math": ParagraphStyle(
            "PreviewMath",
            parent=base["BodyText"],
            fontName="PreviewMono",
            fontSize=8.5,
            leading=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#263746"),
            backColor=colors.HexColor("#F3F6F8"),
            borderPadding=6,
            spaceBefore=4,
            spaceAfter=8,
        ),
        "small": ParagraphStyle(
            "PreviewSmall",
            parent=base["BodyText"],
            fontName="PreviewSans",
            fontSize=8.2,
            leading=11.5,
            textColor=colors.HexColor("#4E6171"),
            spaceAfter=5,
        ),
        "table_header": ParagraphStyle(
            "PreviewTableHeader",
            parent=base["BodyText"],
            fontName="PreviewSans-Bold",
            fontSize=7.8,
            leading=10,
            textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "PreviewTableCell",
            parent=base["BodyText"],
            fontName="PreviewSerif",
            fontSize=7.6,
            leading=10,
            textColor=colors.HexColor("#202A33"),
        ),
    }


def parse_table(lines: list[str], start: int, style_map: dict[str, ParagraphStyle]):
    rows: list[list[str]] = []
    index = start
    while index < len(lines) and lines[index].strip().startswith("|"):
        cells = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
        rows.append(cells)
        index += 1
    if len(rows) < 2:
        return None, start
    rows.pop(1)
    width = 7.0 * inch
    columns = max(len(row) for row in rows)
    if columns == 2:
        col_widths = [0.38 * width, 0.62 * width]
    elif columns == 4:
        col_widths = [0.16 * width, 0.16 * width, 0.42 * width, 0.26 * width]
    else:
        col_widths = [width / columns] * columns
    data = []
    for row_index, row in enumerate(rows):
        normalized = row + [""] * (columns - len(row))
        style = style_map["table_header"] if row_index == 0 else style_map["table_cell"]
        data.append([Paragraph(inline_markup(cell), style) for cell in normalized])
    table = Table(data, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E5D78")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#AAB8C2")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7F8")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table, index


def markdown_story(text: str, style_map: dict[str, ParagraphStyle]):
    story = []
    lines = text.splitlines()
    index = 0
    first_h1 = True
    paragraph: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph:
            return
        joined = " ".join(item.strip() for item in paragraph).strip()
        if joined:
            story.append(Paragraph(inline_markup(joined), style_map["body"]))
        paragraph.clear()

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            index += 1
            continue
        if stripped == "$$":
            flush_paragraph()
            formula = []
            index += 1
            while index < len(lines) and lines[index].strip() != "$$":
                formula.append(lines[index].strip())
                index += 1
            story.append(
                Paragraph(html.escape(plain_math(" ".join(formula))), style_map["math"])
            )
            index += 1
            continue
        if stripped.startswith("# "):
            flush_paragraph()
            if not first_h1:
                story.append(PageBreak())
            first_h1 = False
            story.append(Paragraph(inline_markup(stripped[2:]), style_map["h1"]))
            index += 1
            continue
        if stripped.startswith("## "):
            flush_paragraph()
            story.append(Paragraph(inline_markup(stripped[3:]), style_map["h2"]))
            index += 1
            continue
        if stripped.startswith("Status:"):
            flush_paragraph()
            story.append(Paragraph(inline_markup(stripped), style_map["status"]))
            index += 1
            continue
        if stripped.startswith("|") and index + 1 < len(lines) and re.match(
            r"^\s*\|?\s*:?-+", lines[index + 1]
        ):
            flush_paragraph()
            table, index = parse_table(lines, index, style_map)
            if table is not None:
                story.extend([table, Spacer(1, 8)])
            continue
        if re.match(r"^[-*]\s+", stripped):
            flush_paragraph()
            story.append(
                Paragraph(inline_markup(re.sub(r"^[-*]\s+", "", stripped)), style_map["bullet"], bulletText="-")
            )
            index += 1
            continue
        paragraph.append(stripped)
        index += 1
    flush_paragraph()
    return story


def draw_page_boundary(canvas, page_number: int) -> None:
    canvas.saveState()
    width, height = letter
    canvas.setStrokeColor(colors.HexColor("#C7D1D8"))
    canvas.setLineWidth(0.45)
    canvas.line(0.70 * inch, height - 0.25 * inch, width - 0.70 * inch, height - 0.25 * inch)
    canvas.setFont("PreviewSans", 7.6)
    canvas.setFillColor(colors.HexColor("#607482"))
    canvas.drawString(0.70 * inch, height - 0.14 * inch, "CADMR internal working-draft preview")
    canvas.drawRightString(width - 0.70 * inch, 0.40 * inch, f"Page {page_number}")
    canvas.setFont("PreviewSans-Bold", 6.8)
    canvas.setFillColor(colors.HexColor("#A24C2A"))
    canvas.drawString(0.70 * inch, 0.40 * inch, "NOT FINAL APPROVED - NOT OVERLEAF-READY")
    canvas.restoreState()


def build_paginated_pdf(story: list[object]) -> None:
    """Lay out every page in a fresh frame, then draw the boundary on top."""

    output = pdf_canvas.Canvas(str(OUTPUT_PDF), pagesize=letter)
    output.setTitle("CADMR Section 3 and Appendices B/E Internal Preview")
    output.setAuthor("CADMR repository workflow")
    output.setSubject("Working-draft layout preview; not final approved")
    chunks: list[list[object]] = [[]]
    for flowable in story:
        if isinstance(flowable, PageBreak):
            if chunks[-1]:
                chunks.append([])
            continue
        chunks[-1].append(flowable)
    if chunks and not chunks[-1]:
        chunks.pop()

    page_number = 1
    for chunk in chunks:
        pending = list(chunk)
        while pending:
            before = len(pending)
            frame = Frame(
                0.70 * inch,
                0.55 * inch,
                7.10 * inch,
                9.95 * inch,
                id=f"internal-preview-page-{page_number}",
                showBoundary=0,
            )
            frame.addFromList(pending, output)
            if len(pending) == before:
                raise RuntimeError(f"Unable to place a preview flowable on page {page_number}")
            draw_page_boundary(output, page_number)
            output.showPage()
            page_number += 1
    output.save()


def write_tex(combined_markdown: Path) -> None:
    OUTPUT_TEX.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "pandoc",
            str(combined_markdown),
            "--from",
            "markdown+citations+pipe_tables+tex_math_dollars",
            "--to",
            "latex",
            "--output",
            str(OUTPUT_TEX),
        ],
        check=True,
    )
    text = OUTPUT_TEX.read_text(encoding="utf-8")
    text = text.replace("\\autocite{", "\\cite{").replace("\\textcite{", "\\cite{")
    OUTPUT_TEX.write_text(
        "% INTERNAL PREVIEW - NOT FOR SUBMISSION.\n"
        "% NOT FINAL APPROVED - NOT OVERLEAF-READY.\n" + text,
        encoding="utf-8",
    )


def main() -> None:
    register_fonts()
    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    QA_ROOT.mkdir(parents=True, exist_ok=True)
    combined_markdown = QA_ROOT / "section03_appendix_be_source.md"
    combined_markdown.write_bytes(
        SECTION03.read_bytes().rstrip(b"\n") + b"\n\n" + APPENDIX.read_bytes()
    )
    write_tex(combined_markdown)

    style_map = styles()
    story = [
        Spacer(1, 0.35 * inch),
        Paragraph("CADMR Section 3 and Appendices B/E", style_map["title"]),
        Paragraph("Internal working-draft preview", style_map["subtitle"]),
        Paragraph(
            "INTERNAL PREVIEW - NOT FINAL APPROVED - NOT OVERLEAF-READY. "
            "This artifact is for layout and content-flow inspection only.",
            style_map["banner"],
        ),
        Paragraph("Included material", style_map["h2"]),
        Paragraph("Section 3: CADMR-Bench", style_map["body"]),
        Paragraph(
            "Appendix B: Benchmark Instantiation and Long-History Construction",
            style_map["body"],
        ),
        Paragraph(
            "Appendix E: Evaluation Protocol, Diagnostics, and Long-30 Validation",
            style_map["body"],
        ),
        Spacer(1, 8),
        Paragraph("Checksum-bound sources", style_map["h2"]),
        Paragraph(f"Section 3 SHA-256: {sha256(SECTION03)}", style_map["small"]),
        Paragraph(f"Appendix SHA-256: {sha256(APPENDIX)}", style_map["small"]),
        Paragraph(
            "Approval boundary: working-draft wording only. Final approval, experiments, "
            "Long-480 generation, and external Overleaf synchronization remain outside scope.",
            style_map["small"],
        ),
        PageBreak(),
    ]
    story.extend(markdown_story(combined_markdown.read_text(encoding="utf-8"), style_map))
    build_paginated_pdf(story)

    with pdfplumber.open(OUTPUT_PDF) as pdf:
        page_text = [(page.extract_text() or "") for page in pdf.pages]
        full_text = "\n".join(page_text)
        checks = {
            "page_count_at_least_6": len(pdf.pages) >= 6,
            "section03_heading_present": "CADMR-Bench" in full_text,
            "appendix_b_heading_present": "Appendix B" in full_text,
            "appendix_e_heading_present": "Appendix E" in full_text,
            "internal_preview_boundary_present": "NOT FINAL APPROVED" in full_text,
            "no_not_ready_placeholder": "NOT_READY" not in full_text,
        }
        report = {
            "schema_version": "1.0.0",
            "task_id": "PAPER-SECTION03-APPENDIX-BE-INTERNAL-PREVIEW",
            "pdf_path": str(OUTPUT_PDF.relative_to(ROOT)),
            "pdf_sha256": sha256(OUTPUT_PDF),
            "tex_path": str(OUTPUT_TEX.relative_to(ROOT)),
            "tex_sha256": sha256(OUTPUT_TEX),
            "source_section03_sha256": sha256(SECTION03),
            "source_appendix_sha256": sha256(APPENDIX),
            "page_count": len(pdf.pages),
            "checks": checks,
            "text_qa_status": "PASS" if all(checks.values()) else "FAIL",
            "visual_qa_status": "PENDING_RENDER_REVIEW",
            "final_approval": False,
            "overleaf_ready": False,
        }
    QA_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if report["text_qa_status"] != "PASS":
        raise SystemExit("Internal preview text QA failed")


if __name__ == "__main__":
    main()
