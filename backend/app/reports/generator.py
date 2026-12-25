"""Renders a report as Markdown, PDF, CSV or JSON."""

from __future__ import annotations

import csv
import io
import json
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from matplotlib import get_data_path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..storage import to_jsonable
from .content import SECTIONS, Section

FORMATS = {"md": "text/markdown", "pdf": "application/pdf", "csv": "text/csv", "json": "application/json"}
KINDS = tuple(SECTIONS)
TITLES = {
    "run": "Discovery run",
    "experiment": "Discovery experiment",
    "trial": "Multiverse trial",
    "universe": "Universe observation",
}


def title_of(kind: str, record: dict[str, Any]) -> str:
    name = record["universe"]["name"] if kind == "universe" else record["title"]
    return f"{TITLES[kind]}: {name}"


# ------------------------------------------------------------------------ Markdown


def markdown(title: str, sections: list[Section]) -> str:
    lines = [f"# {title}", "", "_Reality Engine research report. Figures are included in the PDF version._", ""]
    for section in sections:
        lines += [f"## {section.title}", ""]
        for block in section.blocks:
            kind = block[0]
            if kind == "text":
                lines += [block[1], ""]
            elif kind == "bullets":
                lines += [f"- {item}" for item in block[1]] + [""]
            elif kind == "table":
                headers, rows = block[1], block[2]
                cell = lambda value: str(value).replace("|", "\\|")  # noqa: E731
                lines.append("| " + " | ".join(map(cell, headers)) + " |")
                lines.append("|" + "---|" * len(headers))
                lines += ["| " + " | ".join(map(cell, row)) + " |" for row in rows] + [""]
            elif kind == "code":
                lines += ["```json", block[1], "```", ""]
            elif kind == "figure":
                lines += [f"*Figure: {block[2]}*", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------------ PDF


@lru_cache(maxsize=1)
def _fonts() -> None:
    folder = Path(get_data_path()) / "fonts" / "ttf"  # DejaVu ships with matplotlib and covers Greek
    for name, file in (
        ("Sans", "DejaVuSans.ttf"),
        ("Sans-Bold", "DejaVuSans-Bold.ttf"),
        ("Mono", "DejaVuSansMono.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(name, str(folder / file)))
    pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")


def _column_widths(headers: list[str], rows: list[list[str]], width: float) -> list[float]:
    """Every column fits its longest word; columns with long text share the remaining room."""
    minimum = []
    for i, header in enumerate(headers):
        words = [(word, "Sans-Bold") for word in header.split()]
        words += [(word, "Sans") for row in rows for word in row[i].split()]
        longest = max((pdfmetrics.stringWidth(word, font, 7) for word, font in words), default=0.0)
        minimum.append(min(longest, 0.4 * width) + 8)  # 8 pt of cell padding
    spare = width - sum(minimum)
    if spare <= 0:
        return [width * m / sum(minimum) for m in minimum]
    weights = [max(6, min(48, max(len(row[i]) for row in [headers, *rows]))) for i in range(len(headers))]
    return [m + spare * w / sum(weights) for m, w in zip(minimum, weights, strict=True)]


def pdf(title: str, sections: list[Section]) -> bytes:
    _fonts()
    base = getSampleStyleSheet()["BodyText"]
    body = ParagraphStyle("body", parent=base, fontName="Sans", fontSize=8.6, leading=12, spaceAfter=5)
    heading = ParagraphStyle(
        "heading", parent=body, fontName="Sans-Bold", fontSize=11.5, leading=15, spaceBefore=10, spaceAfter=5
    )
    title_style = ParagraphStyle("title", parent=heading, fontSize=17, leading=22, spaceBefore=0)
    cell = ParagraphStyle("cell", parent=body, fontSize=7, leading=9, spaceAfter=0)
    head = ParagraphStyle("head", parent=cell, fontName="Sans-Bold")
    mono = ParagraphStyle("mono", parent=body, fontName="Mono", fontSize=6.6, leading=8.4)
    caption = ParagraphStyle("caption", parent=body, fontSize=7.2, textColor=colors.HexColor("#666666"))

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=title,
        author="Reality Engine",
    )
    width = document.width
    story: list[Any] = [Paragraph(escape(title), title_style)]
    for section in sections:
        story.append(Paragraph(escape(section.title), heading))
        for block in section.blocks:
            kind = block[0]
            if kind == "text":
                story.append(Paragraph(escape(block[1]), body))
            elif kind == "bullets":
                story += [Paragraph(escape(item), body, bulletText="•") for item in block[1]]
            elif kind == "code":
                story += [Paragraph(escape(line).replace(" ", "&nbsp;"), mono) for line in block[1].splitlines()]
            elif kind == "table":
                headers, rows = block[1], block[2]
                if not rows:
                    continue
                data = [[Paragraph(escape(h), head) for h in headers]]
                data += [[Paragraph(escape(c), cell) for c in row] for row in rows]
                table = Table(data, colWidths=_column_widths(headers, rows, width), repeatRows=1)
                table.setStyle(
                    TableStyle(
                        [
                            ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor("#c2c2c2")),
                            ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#e7e7e7")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 3),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                        ]
                    )
                )
                story += [table, Spacer(1, 7)]
            elif kind == "figure":
                image = Image(io.BytesIO(block[1]))
                scale = min(1.0, width / (image.imageWidth * 72 / 200))  # figures are rendered at 200 dpi
                image.drawWidth = image.imageWidth * 72 / 200 * scale
                image.drawHeight = image.imageHeight * 72 / 200 * scale
                story += [image, Paragraph(escape(block[2]), caption)]
    document.build(story)
    return buffer.getvalue()


# ------------------------------------------------------------------------ CSV


def _csv(rows: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    columns = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(buffer, columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def csv_table(kind: str, record: dict[str, Any]) -> str:
    """The dataset behind the report, one row per observation unit."""
    if kind == "universe":
        history = record["history"]
        return _csv([dict(zip(history, values, strict=True)) for values in zip(*history.values(), strict=True)])
    result = record.get("result") or {}
    if kind == "run":
        return _csv(
            [
                {
                    "round": r["round"],
                    "observations": r["n_data"],
                    "source": r["experiment"]["kind"],
                    "information_gain": r["experiment"]["gain"],
                    **{f"condition_{k}": v for k, v in r["experiment"]["condition"].items()},
                    "expression": r["leader"]["expression"],
                    **{k: v for k, v in r["evaluation"].items() if not isinstance(v, dict)},
                }
                for r in result.get("rounds", [])
            ]
        )
    if kind == "experiment":
        return _csv(
            [
                {
                    **{
                        k: r[k]
                        for k in ("problem", "method", "strategy", "seed", "rounds", "samples", "noise", "ablation")
                    },
                    **r["final"],
                    "expression": r["expression"],
                }
                for r in result.get("runs", [])
            ]
        )
    return _csv(
        [
            {"variant": v["label"], "seed": u["seed"], **u["metrics"]}
            for v in result.get("variants", [])
            for u in v["universes"]
        ]
    )


# ------------------------------------------------------------------------ entry point


def render_report(kind: str, record: dict[str, Any], fmt: str) -> bytes:
    if kind not in SECTIONS:
        raise ValueError(f"unknown report kind '{kind}'")
    if fmt not in FORMATS:
        raise ValueError(f"unknown report format '{fmt}'")
    record = to_jsonable(record)
    if fmt == "json":
        return json.dumps(record, indent=1).encode("utf-8")
    if kind != "universe" and not record.get("result"):
        raise ValueError("this job has no results yet")
    if fmt == "csv":
        return csv_table(kind, record).encode("utf-8")
    title = title_of(kind, record)
    sections = SECTIONS[kind](record)
    return markdown(title, sections).encode("utf-8") if fmt == "md" else pdf(title, sections)
