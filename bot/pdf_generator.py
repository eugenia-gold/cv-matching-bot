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
        contact_parts.append(f'<font color="#0563C1"><u><link href="{url}">LinkedIn</link></u></font>')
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


def normalize_filename(title: str, ext: str = "pdf") -> str:
    """Convert a job title to a safe CV_*.<ext> filename."""
    words = re.findall(r"[A-Za-z0-9]+", title)
    title_part = "".join(w.capitalize() for w in words) if words else "Position"
    return f"CV_{title_part}.{ext}"


def render_cv_to_docx(data: dict) -> bytes:
    """Render a structured resume dict to DOCX bytes using python-docx.

    Mirrors the structure of render_cv_to_pdf — same sections, same order.
    Synchronous — call via asyncio.to_thread from async handlers.
    """
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    doc = Document()

    # Narrow margins
    for section in doc.sections:
        section.top_margin = section.bottom_margin = Pt(56)
        section.left_margin = section.right_margin = Pt(56)

    def _heading(text: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(text.upper())
        run.bold = True
        run.font.size = Pt(11)

    def _body(text: str) -> None:
        p = doc.add_paragraph(text)
        p.paragraph_format.space_after = Pt(2)
        for run in p.runs:
            run.font.size = Pt(10)

    def _bullet(text: str) -> None:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(text)
        run.font.size = Pt(10)

    # --- HEADER ---
    c = data.get("candidate", {})
    name_p = doc.add_paragraph()
    name_run = name_p.add_run(c.get("name", ""))
    name_run.bold = True
    name_run.font.size = Pt(14)

    if c.get("title"):
        title_p = doc.add_paragraph(c["title"])
        title_p.runs[0].font.size = Pt(11)

    # Contact line — LinkedIn as hyperlink
    contact_p = doc.add_paragraph()
    contact_p.paragraph_format.space_after = Pt(8)
    plain_parts = [c.get("email"), c.get("phone"), c.get("location")]
    plain_parts = [p for p in plain_parts if p]
    contact_text = " | ".join(plain_parts)
    contact_p.add_run(contact_text).font.size = Pt(10)

    linkedin = (c.get("linkedin") or "").strip()
    if linkedin:
        url = linkedin if linkedin.startswith("http") else f"https://{linkedin}"
        if contact_text:
            contact_p.add_run(" | ").font.size = Pt(10)
        # Hyperlink via OOXML
        r_id = contact_p.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("r:id"), r_id)
        new_run = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "0563C1")
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "single")
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), "20")  # 10pt = 20 half-points
        rPr.append(color); rPr.append(u); rPr.append(sz)
        new_run.append(rPr)
        t = OxmlElement("w:t")
        t.text = "LinkedIn"
        new_run.append(t)
        hyperlink.append(new_run)
        contact_p._p.append(hyperlink)

    # --- SUMMARY ---
    _heading("Summary")
    _body(data.get("summary", ""))

    # --- SKILLS ---
    _heading("Skills")
    for cat in data.get("skills_categories", []):
        _body(f"{cat['category']}: {', '.join(cat.get('items', []))}")

    # --- LANGUAGES ---
    _heading("Languages")
    langs = ", ".join(f"{l['language']} ({l['level']})" for l in data.get("languages", []))
    _body(langs)

    # --- WORK EXPERIENCE ---
    _heading("Work Experience")
    for role in data.get("roles", []):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(1)
        r = p.add_run(role.get("title", ""))
        r.bold = True; r.font.size = Pt(10)
        meta = doc.add_paragraph(f"{role.get('company', '')}, {role.get('date_start', '')} - {role.get('date_end', '')}")
        meta.runs[0].italic = True
        meta.runs[0].font.size = Pt(10)
        meta.paragraph_format.space_after = Pt(2)
        for b in (role.get("bullets_adapted") or role.get("bullets", [])):
            _bullet(b)
        doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # --- EDUCATION (most recent first) ---
    _heading("Education")
    for ed in reversed(data.get("education", [])):
        p = doc.add_paragraph()
        r = p.add_run(ed.get("degree", ""))
        r.bold = True; r.font.size = Pt(10)
        _body(f"{ed.get('institution', '')}, {ed.get('years', '')}")
        if ed.get("faculty"):
            _body(ed["faculty"])

    # --- CERTIFICATIONS ---
    _heading("Certifications")
    for cert in data.get("certifications", []):
        parts = [cert.get("name"), cert.get("issuer"), cert.get("year")]
        _body(", ".join(p for p in parts if p))

    buf = BytesIO()
    doc.save(buf)
    logger.debug("DOCX rendered: %d bytes", buf.tell())
    return buf.getvalue()
