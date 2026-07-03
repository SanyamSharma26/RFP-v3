"""Generate delivery-package PDFs (reportlab).

Four outputs per job:
  1. Combined delivery package  — all three agent reports
  2. Business Analyst Report    — BA only
  3. Solution Architect Report  — Architect only
  4. Project Manager Report     — PM only
"""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

NAVY = colors.HexColor("#0F2942")
BLUE = colors.HexColor("#1D4ED8")


def _styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle("CoverTitle", parent=s["Title"], fontSize=26, textColor=NAVY,
                         alignment=TA_CENTER, spaceAfter=18))
    s.add(ParagraphStyle("CoverSub", parent=s["Normal"], fontSize=13, textColor=colors.HexColor("#5B6B7C"),
                         alignment=TA_CENTER, spaceAfter=6))
    s.add(ParagraphStyle("H1", parent=s["Heading1"], textColor=NAVY, fontSize=18, spaceBefore=6, spaceAfter=12))
    s.add(ParagraphStyle("H2", parent=s["Heading2"], textColor=BLUE, fontSize=13, spaceBefore=10, spaceAfter=6))
    s.add(ParagraphStyle("Body", parent=s["Normal"], fontSize=10, leading=14, spaceAfter=4))
    return s


def _bullets(items: list[str], style) -> ListFlowable:
    return ListFlowable(
        [ListItem(Paragraph(_esc(i), style), leftIndent=10) for i in items],
        bulletType="bullet", start="•",
    )


def _esc(text: Any) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _ba_section(story, ba: dict, st):
    story.append(Paragraph("Business Analyst Report", st["H1"]))
    if ba.get("functional_requirements"):
        story.append(Paragraph("Functional Requirements", st["H2"]))
        story.append(_bullets(ba["functional_requirements"], st["Body"]))
    if ba.get("non_functional_requirements"):
        story.append(Paragraph("Non-Functional Requirements", st["H2"]))
        story.append(_bullets(ba["non_functional_requirements"], st["Body"]))
    if ba.get("user_stories"):
        story.append(Paragraph("User Stories", st["H2"]))
        story.append(_bullets(ba["user_stories"], st["Body"]))
    if ba.get("assumptions"):
        story.append(Paragraph("Assumptions", st["H2"]))
        story.append(_bullets(ba["assumptions"], st["Body"]))
    if ba.get("risks"):
        story.append(Paragraph("Risks", st["H2"]))
        for r in ba["risks"]:
            story.append(Paragraph(
                f"<b>[{_esc(r.get('id'))}] {_esc(r.get('description'))}</b> "
                f"(severity: {_esc(r.get('severity'))})", st["Body"]))
            story.append(Paragraph(f"Mitigation: {_esc(r.get('mitigation'))}", st["Body"]))



def _architect_section(story, ar: dict, st):
    story.append(Paragraph("Solution Architect Report", st["H1"]))
    if ar.get("architecture_overview"):
        story.append(Paragraph("Architecture Overview", st["H2"]))
        story.append(Paragraph(_esc(ar["architecture_overview"]), st["Body"]))
    if ar.get("tech_stack"):
        story.append(Paragraph("Technology Stack", st["H2"]))
        story.append(_bullets([f"<b>{_esc(k)}:</b> {_esc(v)}" for k, v in ar["tech_stack"].items()], st["Body"]))
    if ar.get("modules"):
        story.append(Paragraph("Modules", st["H2"]))
        for m in ar["modules"]:
            story.append(Paragraph(
                f"<b>{_esc(m.get('name'))}</b> (complexity: {_esc(m.get('complexity'))})", st["Body"]))
            story.append(Paragraph(_esc(m.get("description")), st["Body"]))
            if m.get("complexity_rationale"):
                story.append(Paragraph(f"<i>Rationale:</i> {_esc(m.get('complexity_rationale'))}", st["Body"]))
    if ar.get("integration_notes"):
        story.append(Paragraph("Integration Notes", st["H2"]))
        story.append(_bullets(ar["integration_notes"], st["Body"]))


def _pm_section(story, pm: dict, st):
    story.append(Paragraph("Project Manager Report", st["H1"]))
    if pm.get("scope_summary"):
        story.append(Paragraph("Scope Summary", st["H2"]))
        story.append(Paragraph(_esc(pm["scope_summary"]), st["Body"]))
    if pm.get("epics"):
        story.append(Paragraph("Epics", st["H2"]))
        for e in pm["epics"]:
            story.append(Paragraph(f"<b>[{_esc(e.get('id'))}] {_esc(e.get('title'))}</b>", st["Body"]))
            story.append(Paragraph(_esc(e.get("description")), st["Body"]))
    if pm.get("tasks"):
        story.append(Paragraph("Tasks", st["H2"]))
        story.append(_bullets(
            [f"[{_esc(t.get('id'))}] {_esc(t.get('title'))} — epic {_esc(t.get('epic_id'))}, "
             f"{_esc(t.get('estimated_days'))} day(s)" for t in pm["tasks"]], st["Body"]))
    if pm.get("milestones"):
        story.append(Paragraph("Milestones", st["H2"]))
        story.append(_bullets(
            [f"[{_esc(m.get('id'))}] {_esc(m.get('title'))} — {_esc(m.get('target_date'))}"
             for m in pm["milestones"]], st["Body"]))
    story.append(Paragraph("Timeline", st["H2"]))
    story.append(Paragraph(f"Estimated timeline: <b>{_esc(pm.get('timeline_weeks', 0))} weeks</b>", st["Body"]))


def _cover(story, title: str, subtitle: str, st):
    """Shared cover-page builder for all PDF variants."""
    story.append(Spacer(1, 2.2 * inch))
    story.append(Paragraph("RFP Delivery Package", st["CoverTitle"]))
    story.append(Paragraph(subtitle, st["CoverSub"]))
    story.append(Paragraph(title, st["CoverSub"]))
    story.append(Paragraph(f"Generated {datetime.now().strftime('%B %d, %Y')}", st["CoverSub"]))
    story.append(PageBreak())


def generate_delivery_pdf(job: dict) -> bytes:
    """Render the combined 3-agent delivery package to PDF bytes."""
    st = _styles()
    buf = io.BytesIO()
    stem = Path(job.get("original_filename", "delivery")).stem
    doc = SimpleDocTemplate(buf, pagesize=LETTER, title="RFP Delivery Package",
                            leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                            topMargin=0.9 * inch, bottomMargin=0.9 * inch)
    story: list = []
    _cover(story, stem, "Combined Delivery Package", st)
    _ba_section(story, job.get("ba_output") or {}, st)
    story.append(PageBreak())
    _architect_section(story, job.get("architect_output") or {}, st)
    story.append(PageBreak())
    _pm_section(story, job.get("pm_output") or {}, st)
    doc.build(story)
    return buf.getvalue()


def generate_ba_pdf(job: dict) -> bytes:
    """Render the Business Analyst report only."""
    st = _styles()
    buf = io.BytesIO()
    stem = Path(job.get("original_filename", "delivery")).stem
    doc = SimpleDocTemplate(buf, pagesize=LETTER, title="BA Report",
                            leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                            topMargin=0.9 * inch, bottomMargin=0.9 * inch)
    story: list = []
    _cover(story, stem, "Business Analyst Report", st)
    _ba_section(story, job.get("ba_output") or {}, st)
    doc.build(story)
    return buf.getvalue()


def generate_architect_pdf(job: dict) -> bytes:
    """Render the Solution Architect report only."""
    st = _styles()
    buf = io.BytesIO()
    stem = Path(job.get("original_filename", "delivery")).stem
    doc = SimpleDocTemplate(buf, pagesize=LETTER, title="Architect Report",
                            leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                            topMargin=0.9 * inch, bottomMargin=0.9 * inch)
    story: list = []
    _cover(story, stem, "Solution Architect Report", st)
    _architect_section(story, job.get("architect_output") or {}, st)
    doc.build(story)
    return buf.getvalue()


def generate_pm_pdf(job: dict) -> bytes:
    """Render the Project Manager report only."""
    st = _styles()
    buf = io.BytesIO()
    stem = Path(job.get("original_filename", "delivery")).stem
    doc = SimpleDocTemplate(buf, pagesize=LETTER, title="PM Report",
                            leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                            topMargin=0.9 * inch, bottomMargin=0.9 * inch)
    story: list = []
    _cover(story, stem, "Project Manager Report", st)
    _pm_section(story, job.get("pm_output") or {}, st)
    doc.build(story)
    return buf.getvalue()

