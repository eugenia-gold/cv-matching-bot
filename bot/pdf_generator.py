"""
PDF generation utilities for ATS-optimised CV delivery.

Public API:
    render_cv_to_pdf(data: dict) -> bytes
    extract_job_title(job_text: str) -> str
    normalize_filename(title: str) -> str

render_cv_to_pdf takes the structured dict returned by rewrite_cv() and
renders it with a hardcoded ReportLab template. No text parsing — all
formatting decisions are made in code.
"""

import logging
import re
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hardcoded styles — formatting lives here, not in prompts
# ---------------------------------------------------------------------------

_NAME     = ParagraphStyle("Name",     fontName="Helvetica-Bold",    fontSize=14, leading=18, spaceAfter=2)
_TITLE    = ParagraphStyle("Title",    fontName="Helvetica",          fontSize=11, leading=14, spaceAfter=2)
_CONTACT  = ParagraphStyle("Contact",  fontName="Helvetica",          fontSize=10, leading=13, spaceAfter=10)
_SECTION  = ParagraphStyle("Section",  fontName="Helvetica-Bold",    fontSize=11, leading=14, spaceBefore=10, spaceAfter=4)
_ROLE_T   = ParagraphStyle("RoleT",    fontName="Helvetica-Bold",    fontSize=10, leading=13, spaceAfter=1)
_ROLE_M   = ParagraphStyle("RoleM",    fontName="Helvetica-Oblique", fontSize=10, leading=13, spaceAfter=3)
_BODY     = ParagraphStyle("Body",     fontName="Helvetica",          fontSize=10, leading=14, spaceAfter=2)
_BULLET   = ParagraphStyle("Bullet",   fontName="Helvetica",          fontSize=10, leading=14, leftIndent=12, spaceAfter=2)


def _x(text: str) -> str:
    """Escape XML special characters for ReportLab Paragraph content."""
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def render_cv_to_pdf(data: dict) -> bytes:
    """Render a structured resume dict to PDF bytes.

    Takes the dict returned by rewrite_cv() — no text parsing.
    All layout and typography decisions are hardcoded here.

    Synchronous — call via asyncio.to_thread from async handlers.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )
    story = []

    # --- HEADER ---
    c = data.get("candidate", {})
    story.append(Paragraph(_x(c.get("name", "")), _NAME))
    if c.get("title"):
        story.append(Paragraph(_x(c["title"]), _TITLE))
    contact_parts = [_x(c.get("email", "") or ""), _x(c.get("phone", "") or ""), _x(c.get("location", "") or "")]
    contact_parts = [p for p in contact_parts if p]
    linkedin = (c.get("linkedin") or "").strip()
    if linkedin:
        url = linkedin if linkedin.startswith("http") else f"https://{linkedin}"
        contact_parts.append(f'<link href="{url}">LinkedIn</link>')
    story.append(Paragraph(" | ".join(contact_parts), _CONTACT))

    # --- SUMMARY ---
    story.append(Paragraph("SUMMARY", _SECTION))
    story.append(Paragraph(_x(data.get("summary", "")), _BODY))
    story.append(Spacer(1, 4))

    # --- SKILLS ---
    story.append(Paragraph("SKILLS", _SECTION))
    for cat in data.get("skills_categories", []):
        line = f"{cat['category']}: {', '.join(cat.get('items', []))}"
        story.append(Paragraph(_x(line), _BODY))
    story.append(Spacer(1, 4))

    # --- LANGUAGES ---
    story.append(Paragraph("LANGUAGES", _SECTION))
    langs = ", ".join(
        f"{l['language']} ({l['level']})" for l in data.get("languages", [])
    )
    story.append(Paragraph(_x(langs), _BODY))
    story.append(Spacer(1, 4))

    # --- WORK EXPERIENCE ---
    story.append(Paragraph("WORK EXPERIENCE", _SECTION))
    for role in data.get("roles", []):
        story.append(Paragraph(_x(role.get("title", "")), _ROLE_T))
        meta = (
            f"{role.get('company', '')}, "
            f"{role.get('date_start', '')} - {role.get('date_end', '')}"
        )
        story.append(Paragraph(_x(meta), _ROLE_M))
        for bullet in (role.get("bullets_adapted") or role.get("bullets", [])):
            story.append(Paragraph(_x(f"- {bullet}"), _BULLET))
        story.append(Spacer(1, 4))

    # --- EDUCATION (most recent first) ---
    story.append(Paragraph("EDUCATION", _SECTION))
    for ed in reversed(data.get("education", [])):
        story.append(Paragraph(_x(ed.get("degree", "")), _ROLE_T))
        story.append(Paragraph(
            _x(f"{ed.get('institution', '')}, {ed.get('years', '')}"), _ROLE_M
        ))
        if ed.get("faculty"):
            story.append(Paragraph(_x(ed["faculty"]), _BODY))
        story.append(Spacer(1, 4))

    # --- CERTIFICATIONS ---
    story.append(Paragraph("CERTIFICATIONS", _SECTION))
    for cert in data.get("certifications", []):
        parts = [cert.get("name"), cert.get("issuer"), cert.get("year")]
        story.append(Paragraph(_x(", ".join(p for p in parts if p)), _BODY))

    doc.build(story)
    logger.debug("PDF rendered: %d bytes", buf.tell())
    return buf.getvalue()


def extract_job_title(job_text: str) -> str:
    """Extract a human-readable job title from raw job description text."""
    if not job_text:
        return "Position"
    match = re.search(r"(?:job\s+)?title\s*[:–\-]\s*(.+)", job_text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    for line in job_text.splitlines():
        stripped = line.strip()
        if stripped and len(stripped) < 80:
            return stripped
    return "Position"


def normalize_filename(title: str) -> str:
    """Convert a job title to a safe CV_*.pdf filename."""
    words = re.findall(r"[A-Za-z0-9]+", title)
    title_part = "".join(w.capitalize() for w in words) if words else "Position"
    return f"CV_{title_part}.pdf"
