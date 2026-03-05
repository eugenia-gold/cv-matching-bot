# bot/cv_utils.py
import io
import fitz  # PyMuPDF — import name is 'fitz' even in pymupdf >= 1.24.x


def render_resume(data: dict) -> str:
    """
    Render a structured resume dict to plain text.

    Expected keys:
      candidate: {name, title, email, phone, location, linkedin}
      summary: str
      skills_categories: [{category, items: [str]}]
      languages: [{language, level}]
      roles: [{title, company, date_start, date_end, bullets_adapted or bullets}]
      education: [{degree, institution, years, faculty}]
      certifications: [{name, issuer, year}]
    """
    lines = []

    # HEADER
    candidate = data.get("candidate", {})
    lines.append(candidate.get("name", ""))
    lines.append(candidate.get("title", ""))
    contact_parts = [
        candidate.get("email"),
        candidate.get("phone"),
        candidate.get("location"),
        candidate.get("linkedin"),
    ]
    lines.append(" | ".join(p for p in contact_parts if p))
    lines.append("")

    # SUMMARY
    lines.append("SUMMARY")
    lines.append(data.get("summary", ""))
    lines.append("")

    # SKILLS
    lines.append("SKILLS")
    for cat in data.get("skills_categories", []):
        lines.append(f"{cat['category']}: {', '.join(cat['items'])}")
    lines.append("")

    # LANGUAGES
    lines.append("LANGUAGES")
    lines.append(", ".join(
        f"{l['language']} ({l['level']})" for l in data.get("languages", [])
    ))
    lines.append("")

    # WORK EXPERIENCE
    lines.append("WORK EXPERIENCE")
    for role in data.get("roles", []):
        lines.append(role["title"])
        lines.append(f"{role['company']}, {role['date_start']} - {role['date_end']}")
        for bullet in (role.get("bullets_adapted") or role.get("bullets", [])):
            lines.append(f"- {bullet}")
        lines.append("")

    # EDUCATION — most recent first (reversed from stored order)
    lines.append("EDUCATION")
    for ed in reversed(data.get("education", [])):
        lines.append(ed["degree"])
        lines.append(f"{ed['institution']}, {ed['years']}")
        if ed.get("faculty"):
            lines.append(ed["faculty"])
        lines.append("")

    # CERTIFICATIONS
    lines.append("CERTIFICATIONS")
    for cert in data.get("certifications", []):
        parts = [cert.get("name"), cert.get("issuer"), cert.get("year")]
        lines.append(", ".join(p for p in parts if p))

    return "\n".join(lines)

MIN_CHARS_PER_PAGE = 100   # below this: warn (low text / possible image page)
IMAGE_COVERAGE_THRESHOLD = 0.90  # >= 90% page area covered by image = likely scanned


def extract_cv_text(pdf_bytes: io.BytesIO) -> tuple[str, list[str]]:
    """
    Extract text from PDF bytes. Returns (full_text, warnings).
    warnings is a list of human-readable strings (empty = no issues detected).
    Caller is responsible for pdf_bytes.seek(0) before passing.
    """
    doc = fitz.open(stream=pdf_bytes.read(), filetype="pdf")
    warnings: list[str] = []
    full_text_parts: list[str] = []

    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text")
        full_text_parts.append(text)

        # Heuristic 1: image coverage (scanned PDF detection)
        images = page.get_images(full=True)
        for img in images:
            xref = img[0]
            try:
                image_rect = page.get_image_bbox(xref)
                page_area = abs(page.rect)
                if page_area > 0:
                    coverage = abs(image_rect & page.rect) / page_area
                    if coverage >= IMAGE_COVERAGE_THRESHOLD:
                        warnings.append(
                            f"Page {page_num} appears to be a scanned image. "
                            "Text extraction may be incomplete."
                        )
                        break
            except Exception:
                pass

        # Heuristic 2: low character count
        if len(text.strip()) < MIN_CHARS_PER_PAGE:
            warnings.append(
                f"Page {page_num} has very little extractable text. "
                "If your CV uses tables or is image-based, quality may be reduced."
            )

    doc.close()
    full_text = "\n".join(full_text_parts).strip()

    # Deduplicate while preserving order
    seen: set[str] = set()
    deduped: list[str] = []
    for w in warnings:
        if w not in seen:
            seen.add(w)
            deduped.append(w)

    return full_text, deduped
