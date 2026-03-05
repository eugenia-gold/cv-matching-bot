"""
PDF generation utilities for ATS-optimised CV delivery.

Public API:
    render_cv_to_pdf(cv_text: str) -> bytes
    extract_job_title(job_text: str) -> str
    normalize_filename(title: str) -> str

render_cv_to_pdf is synchronous and is intended to be called via
asyncio.to_thread() from async code to avoid blocking the event loop.

Uses reportlab (pure Python, no system dependencies required).
"""

import logging
import re
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

_BASE_STYLES = getSampleStyleSheet()

_STYLE_BODY = ParagraphStyle(
    "CVBody",
    parent=_BASE_STYLES["Normal"],
    fontName="Helvetica",
    fontSize=11,
    leading=15,
    spaceAfter=4,
)

_STYLE_HEADER = ParagraphStyle(
    "CVHeader",
    parent=_BASE_STYLES["Normal"],
    fontName="Helvetica-Bold",
    fontSize=12,
    leading=16,
    spaceBefore=10,
    spaceAfter=3,
    borderPadding=(0, 0, 2, 0),
)

_STYLE_BULLET = ParagraphStyle(
    "CVBullet",
    parent=_BASE_STYLES["Normal"],
    fontName="Helvetica",
    fontSize=11,
    leading=15,
    leftIndent=18,
    spaceAfter=2,
    bulletIndent=6,
)


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _is_section_header(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) >= 60:
        return False
    return stripped.isupper() or stripped.istitle()


def _escape_xml(text: str) -> str:
    """Escape characters that would break ReportLab's XML parser."""
    return (
        text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
    )


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def render_cv_to_pdf(cv_text: str) -> bytes:
    """Render plain-text CV to PDF bytes using ReportLab.

    Synchronous — call via ``asyncio.to_thread`` from async handlers.
    ReportLab is pure Python; no system dependencies required.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    story = []
    in_bullet_block = False

    for raw_line in cv_text.splitlines():
        line = raw_line.rstrip()

        if not line.strip():
            if not in_bullet_block:
                story.append(Spacer(1, 6))
            in_bullet_block = False
            continue

        if line.lstrip().startswith(("•", "-", "*")):
            content = re.sub(r"^[\s•\-*]+", "", line)
            story.append(Paragraph(f"• {_escape_xml(content)}", _STYLE_BULLET))
            in_bullet_block = True
            continue

        in_bullet_block = False

        if _is_section_header(line):
            story.append(Paragraph(_escape_xml(line.strip()), _STYLE_HEADER))
        else:
            story.append(Paragraph(_escape_xml(line), _STYLE_BODY))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    logger.debug("PDF rendered: %d bytes", len(pdf_bytes))
    return pdf_bytes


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
    """Convert a job title string to a safe PDF filename."""
    words = re.findall(r"[A-Za-z0-9]+", title)
    title_part = "".join(w.capitalize() for w in words) if words else "Position"
    return f"CV_{title_part}.pdf"
