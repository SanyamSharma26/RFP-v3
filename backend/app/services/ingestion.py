"""RFP text extraction.

pdfplumber is used for PDFs (over pypdf) specifically because RFPs contain
tables that flat-text extraction loses. Tables are rendered as pipe-separated
rows so their content survives into the vector index.

Tracked-changes (redline) handling: many RFPs are Word "track changes" exports.
When flattened to text, DELETED (struck-through) words and their INSERTED
replacements collide into garbage like "5:006:00 a.m. - 12:00 a.m.10:00 p.m.".
We detect strikethrough glyphs (a thin horizontal stroke crossing the vertical
middle of a character) and drop them, so only the CURRENT/authoritative text
survives. Underlines (which sit near the baseline, and mark insertions) are
left untouched.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pdfplumber
from docx import Document

logger = logging.getLogger(__name__)


def _table_to_text(table: list[list]) -> str:
    lines = []
    for row in table:
        cells = ["" if c is None else str(c).replace("\n", " ").strip() for c in row]
        lines.append(" | ".join(cells))
    return "\n".join(lines)


def _horizontal_strokes(page) -> list[tuple[float, float, float]]:
    """Return (x0, x1, y_mid) for thin horizontal graphics on the page.

    These are candidate strikethrough/underline strokes. Lines are horizontal
    when top ~= bottom; rects count when they are only a couple of points tall.
    """
    strokes: list[tuple[float, float, float]] = []
    for l in page.lines:
        if abs(l["top"] - l["bottom"]) <= 1.5 and (l["x1"] - l["x0"]) > 1:
            strokes.append((min(l["x0"], l["x1"]), max(l["x0"], l["x1"]),
                            (l["top"] + l["bottom"]) / 2))
    for r in page.rects:
        if (r["bottom"] - r["top"]) <= 2.0 and (r["x1"] - r["x0"]) > 1:
            strokes.append((r["x0"], r["x1"], (r["top"] + r["bottom"]) / 2))
    return strokes


def _struck_char_keys(page) -> set[tuple[float, float, str]]:
    """Keys of characters that have a stroke through their vertical MIDDLE.

    A strikethrough crosses ~30-70% down the glyph box; an underline sits lower
    (near the baseline), so restricting to the mid-band avoids removing legit
    underlined (inserted) text.
    """
    strokes = _horizontal_strokes(page)
    if not strokes:
        return set()
    keys: set[tuple[float, float, str]] = set()
    for c in page.chars:
        h = c["bottom"] - c["top"]
        if h <= 0:
            continue
        mid_lo, mid_hi = c["top"] + 0.30 * h, c["top"] + 0.70 * h
        for sx0, sx1, sy in strokes:
            if sx1 >= c["x0"] and sx0 <= c["x1"] and mid_lo <= sy <= mid_hi:
                keys.add((round(c["x0"], 1), round(c["top"], 1), c["text"]))
                break
    return keys


def _extract_pdf(path: Path, step_cb=None) -> str:
    parts: list[str] = []
    total_struck = 0
    with pdfplumber.open(str(path)) as pdf:
        total_pages = len(pdf.pages)
        for page_num, page in enumerate(pdf.pages, start=1):
            struck = _struck_char_keys(page)
            total_struck += len(struck)
            if struck:
                def _keep(obj, _struck=struck):
                    if obj.get("object_type") == "char":
                        return (round(obj["x0"], 1), round(obj["top"], 1),
                                obj["text"]) not in _struck
                    return True
                page = page.filter(_keep)

            text = page.extract_text() or ""
            if text.strip():
                parts.append(text)
            for table in page.extract_tables() or []:
                rendered = _table_to_text(table)
                if rendered.strip():
                    parts.append(f"[Table on page {page_num}]\n{rendered}")

    if total_struck:
        logger.info(
            "Removed %d struck-through (tracked-changes deletion) characters "
            "from %s; only current text was kept.", total_struck, path.name)

    full_text = "\n\n".join(parts)
    if step_cb is not None:
        try:
            note = f" ({total_struck:,} struck-through chars removed)" if total_struck else ""
            step_cb("parse_done",
                    f"Extracted {len(full_text):,} characters from {total_pages} page(s){note}")
        except Exception:  # noqa: BLE001
            pass
    return full_text


def _extract_docx(path: Path) -> str:
    doc = Document(str(path))
    parts: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text)
    for table in doc.tables:
        rows = [[cell.text for cell in row.cells] for row in table.rows]
        rendered = _table_to_text(rows)
        if rendered.strip():
            parts.append(f"[Table]\n{rendered}")
    return "\n\n".join(parts)


def extract_text(path: str, step_cb=None) -> str:
    """Extract text (including tables) from a .pdf or .docx file.

    Raises ValueError for unsupported extensions or empty/unreadable files.
    step_cb, if provided, is called as step_cb(action: str, result: str) for
    each meaningful progress milestone so the pipeline can record live steps.
    """
    def _cb(action: str, result: str) -> None:
        if step_cb is not None:
            try:
                step_cb(action, result)
            except Exception:  # noqa: BLE001
                pass

    p = Path(path)
    ext = p.suffix.lower()
    _cb("parse_start", f"Parsing {ext.upper().lstrip('.')} document: {p.name} …")

    if ext == ".pdf":
        text = _extract_pdf(p, _cb)
    elif ext == ".docx":
        text = _extract_docx(p)
        _cb("parse_done", f"Extracted {len(text):,} characters from DOCX document")
    else:
        raise ValueError(f"Unsupported file type '{ext}'. Only .pdf and .docx are supported.")

    if not text or not text.strip():
        raise ValueError("No extractable text found in the document (it may be empty or scanned).")

    logger.info("Extracted %d characters from %s", len(text), p.name)
    return text