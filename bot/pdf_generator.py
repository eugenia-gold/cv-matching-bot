"""
PDF generation utilities for ATS-optimised CV delivery.

Public API:
    render_cv_to_pdf(cv_text: str) -> bytes
    extract_job_title(job_text: str) -> str
    normalize_filename(title: str) -> str

render_cv_to_pdf is synchronous and is intended to be called via
asyncio.to_thread() from async code to avoid blocking the event loop.
"""

import html
import logging
import re

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CSS for the generated PDF — module-level constant so it is defined once.
# ---------------------------------------------------------------------------
_CV_CSS = """
@page { size: A4; margin: 2cm; }
body { font-family: Helvetica, Arial, sans-serif; font-size: 11pt; line-height: 1.4; color: #000; }
h1 { font-size: 16pt; margin-bottom: 4pt; }
h2 { font-size: 12pt; border-bottom: 1px solid #000; margin-top: 12pt; margin-bottom: 4pt; }
p, ul { margin: 0 0 6pt 0; }
ul { padding-left: 18pt; }
"""


# ---------------------------------------------------------------------------
# Private HTML builder
# ---------------------------------------------------------------------------

def _is_section_header(line: str) -> bool:
    """Return True if line looks like a CV section header."""
    stripped = line.strip()
    if not stripped or len(stripped) >= 60:
        return False
    return stripped.isupper() or stripped.istitle()


def _build_cv_html(cv_text: str) -> str:
    """Convert plain-text CV to ATS-safe HTML string."""
    lines = cv_text.splitlines()
    parts: list[str] = ["<!DOCTYPE html><html><body>"]

    in_ul = False

    for raw_line in lines:
        line = raw_line.rstrip()

        # Empty line
        if not line.strip():
            if in_ul:
                parts.append("</ul>")
                in_ul = False
            parts.append("<br>")
            continue

        # Bullet point
        if line.lstrip().startswith(("•", "-", "*")):
            content = re.sub(r"^[\s•\-*]+", "", line)
            escaped = html.escape(content)
            if not in_ul:
                parts.append("<ul>")
                in_ul = True
            parts.append(f"<li>{escaped}</li>")
            continue

        # Close any open list before other elements
        if in_ul:
            parts.append("</ul>")
            in_ul = False

        escaped = html.escape(line)

        if _is_section_header(line):
            parts.append(f"<h2>{escaped}</h2>")
        else:
            parts.append(f"<p>{escaped}</p>")

    if in_ul:
        parts.append("</ul>")

    parts.append("</body></html>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def render_cv_to_pdf(cv_text: str) -> bytes:
    """Render plain-text CV to PDF bytes using WeasyPrint.

    This function is synchronous.  Call it via ``asyncio.to_thread`` from
    async handlers to avoid blocking the event loop.

    Raises ImportError (or weasyprint's own exceptions) if WeasyPrint or its
    system dependencies (Pango/Cairo) are not installed.
    """
    # Import inside function body to get a clear ImportError when system
    # dependencies are absent, rather than a cryptic module-level failure.
    from weasyprint import CSS, HTML  # noqa: PLC0415

    html_content = _build_cv_html(cv_text)
    logger.debug("Rendering CV to PDF (%d chars of HTML)", len(html_content))
    pdf_bytes: bytes = HTML(string=html_content).write_pdf(
        stylesheets=[CSS(string=_CV_CSS)]
    )
    logger.debug("PDF rendered: %d bytes", len(pdf_bytes))
    return pdf_bytes


def extract_job_title(job_text: str) -> str:
    """Extract a human-readable job title from raw job description text.

    Strategy:
    1. Look for an explicit "Job Title: ..." or "Title: ..." label.
    2. Fall back to the first non-empty line shorter than 80 characters.
    3. Return "Position" if nothing suitable is found.
    """
    if not job_text:
        return "Position"

    # Strategy 1: explicit label
    match = re.search(r"(?:job\s+)?title\s*[:–\-]\s*(.+)", job_text, re.IGNORECASE)
    if match:
        return match.group(1).strip()

    # Strategy 2: first short non-empty line
    for line in job_text.splitlines():
        stripped = line.strip()
        if stripped and len(stripped) < 80:
            return stripped

    return "Position"


def normalize_filename(title: str) -> str:
    """Convert a job title string to a safe PDF filename.

    Example: "Senior Software Engineer" -> "CV_SeniorSoftwareEngineer.pdf"
    """
    words = re.findall(r"[A-Za-z0-9]+", title)
    title_part = "".join(w.capitalize() for w in words) if words else "Position"
    return f"CV_{title_part}.pdf"
