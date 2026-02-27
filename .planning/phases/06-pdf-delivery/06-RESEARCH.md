# Phase 6: PDF Delivery - Research

**Researched:** 2026-02-27
**Domain:** PDF generation from plain text + Telegram file delivery
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| PDF-01 | Bot generates ATS-clean PDF (single-column, selectable text, standard template) | WeasyPrint HTML-to-PDF approach produces selectable text natively; CSS controls single-column layout |
| PDF-02 | Bot sends the final PDF as a file attachment in Telegram | aiogram 3 `BufferedInputFile` + `answer_document` — already used for .txt in Phase 4; identical pattern |
| PDF-03 | PDF filename includes job title (e.g. `CV_SeniorEngineer_Google.pdf`) | Job title extracted from FSM state data (`job_text`) via regex/LLM; normalized with re.sub for safe filenames |
</phase_requirements>

---

## Summary

Phase 6 is the terminal step of the pipeline: after all sections are approved in Phase 5, the `_finish_review` function (currently a TODO stub in `bot/handlers/review.py`) must trigger PDF generation and Telegram file delivery. The CV text is already assembled in FSM state (`rewritten_cv` key and `sections` dict); no new data collection is needed.

The project's previously decided stack (`WeasyPrint`) is confirmed as fit for purpose: it converts HTML+CSS strings to PDF files with selectable text (not image-based), supports single-column layouts via CSS, and requires no external service calls. The system dependency requirement (Pango >= 1.44, Cairo, GDK-PixBuf) is the main deployment risk and must be verified on the VPS before implementation — this was already flagged in STATE.md as a blocker to confirm.

For Telegram delivery, the pattern is already established in the codebase: `BufferedInputFile(bytes, filename=...)` + `message.answer_document(...)`, used in Phase 4 for `.txt` delivery. PDF delivery is identical — just different bytes and filename. The job title for PDF-03 can be extracted via a lightweight regex from `job_text` stored in the DB, with a sanitization step to produce valid filenames.

**Primary recommendation:** Use WeasyPrint with an inline HTML/CSS template to render the approved CV text to PDF bytes in memory, then deliver with `answer_document`. Extract job title from job_text via regex first line / "title:" pattern; normalize to `CamelCase` words joined by underscore for the filename.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| weasyprint | 68.1 (latest) | HTML+CSS to PDF in memory | Already in stack decision; produces selectable text; single-column via CSS; Python API returns bytes |
| aiogram | 3.25.0 (pinned) | Telegram file delivery | Already in project; `BufferedInputFile` + `answer_document` is the established pattern |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| re (stdlib) | stdlib | Job title extraction + filename sanitization | Extract first "title" line from job_text; strip non-alphanumeric chars |
| io.BytesIO (stdlib) | stdlib | In-memory PDF buffer | Avoids disk writes — matches existing project pattern (CV bytes in Phase 2) |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| WeasyPrint | reportlab | reportlab has no system deps (pure Python), finer control, but requires programmatic layout code (more complex for a text CV); WeasyPrint is already decided |
| WeasyPrint | fpdf2 | fpdf2 is lighter, pure Python, but HTML rendering is limited; WeasyPrint already in stack |
| WeasyPrint | pdfkit (wkhtmltopdf) | pdfkit also needs system binary (wkhtmltopdf), heavier dep than WeasyPrint; WeasyPrint already decided |

**Decision is locked:** WeasyPrint was chosen in the original stack decision (STATE.md). Do not re-evaluate.

**Installation:**
```bash
# Python package
pip install weasyprint>=60.0

# Ubuntu/Debian system dependencies (VPS)
apt-get install -y libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf2.0-0 libcairo2 libffi-dev shared-mime-info

# macOS (dev)
brew install weasyprint
```

---

## Architecture Patterns

### Recommended Project Structure

The phase adds one new module and extends one existing handler:

```
bot/
├── pdf_generator.py        # New: HTML template + WeasyPrint render function
└── handlers/
    └── review.py           # Existing: _finish_review() stub → triggers PDF generation + delivery
```

No new routes, routers, or FSM states needed. Phase 6 is a terminal action triggered from within the existing ReviewFlow.

### Pattern 1: In-Memory PDF Generation

**What:** Render CV text to PDF bytes in memory using WeasyPrint, without writing to disk.
**When to use:** Always — matches the project's established pattern (no disk writes for user content).
**Example:**
```python
# Source: WeasyPrint official docs (doc.courtbouillon.org/weasyprint/stable/first_steps.html)
from weasyprint import HTML, CSS

def render_cv_to_pdf(cv_text: str) -> bytes:
    """Render plain-text CV as ATS-clean single-column PDF. Returns raw bytes."""
    html_content = _build_cv_html(cv_text)
    css = CSS(string=_CV_CSS)
    return HTML(string=html_content).write_pdf(stylesheets=[css])
```

### Pattern 2: Job Title Extraction + Filename Normalization

**What:** Extract job title from raw job_text (first non-empty line or "Job Title:" field), normalize to a safe filename.
**When to use:** PDF-03 — always before sending the PDF.
**Example:**
```python
import re

def extract_job_title(job_text: str) -> str:
    """
    Extract job title from job description text.
    Tries "Job Title: X" pattern first, falls back to first non-empty line.
    Returns "Position" if no title found.
    """
    # Pattern 1: explicit "Job Title: X" or "Title: X" label
    match = re.search(r"(?:job\s+)?title\s*[:–-]\s*(.+)", job_text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    # Pattern 2: first non-empty line (common job posting format)
    for line in job_text.splitlines():
        line = line.strip()
        if line and len(line) < 80:   # titles are short
            return line
    return "Position"

def normalize_filename(title: str, company: str | None = None) -> str:
    """
    Produce a safe PDF filename from job title.
    e.g. "Senior Software Engineer" -> "CV_SeniorSoftwareEngineer.pdf"
    e.g. "Senior Software Engineer @ Google" -> "CV_SeniorSoftwareEngineer_Google.pdf"
    """
    # Title words: capitalize each word, strip non-alphanumeric
    words = re.findall(r"[A-Za-z0-9]+", title)
    title_part = "".join(w.capitalize() for w in words) if words else "Position"
    if company:
        company_part = "".join(re.findall(r"[A-Za-z0-9]+", company))
        return f"CV_{title_part}_{company_part}.pdf"
    return f"CV_{title_part}.pdf"
```

### Pattern 3: Telegram PDF Delivery

**What:** Send PDF bytes as a file attachment using the already-established `BufferedInputFile` + `answer_document` pattern.
**When to use:** After PDF bytes are generated.
**Example:**
```python
# Source: aiogram 3.25.0 docs (docs.aiogram.dev/en/latest/api/upload_file.html)
# Pattern already used in review.py for .txt delivery (Phase 4)
from aiogram.types import BufferedInputFile

async def deliver_pdf(message: Message, pdf_bytes: bytes, filename: str) -> None:
    doc = BufferedInputFile(file=pdf_bytes, filename=filename)
    await message.answer_document(
        doc,
        caption="Here is your ATS-optimized CV!",
    )
```

### Pattern 4: ATS-Clean HTML/CSS Template

**What:** Minimal HTML+CSS that produces selectable text, single-column layout, no images, no tables for content.
**When to use:** Inside `_build_cv_html()` in `pdf_generator.py`.
**Key ATS requirements:**
- No `<img>` tags in content areas
- No `<table>` for layout or content (use `<div>` / `<p>`)
- Selectable text = real text nodes (WeasyPrint guarantees this, not image-based)
- Single-column = no CSS `columns`, no float-based multi-column
- Standard fonts: serif (Times New Roman / Georgia) or sans-serif (Helvetica / Arial)
- Font size 10–12pt for body, 14–16pt for name/headings

```python
_CV_CSS = """
    @page { size: A4; margin: 2cm; }
    body { font-family: 'Helvetica', Arial, sans-serif; font-size: 11pt; line-height: 1.4; color: #000; }
    h1 { font-size: 16pt; margin-bottom: 4pt; }
    h2 { font-size: 12pt; border-bottom: 1px solid #000; margin-top: 12pt; margin-bottom: 4pt; }
    p, ul { margin: 0 0 6pt 0; }
    ul { padding-left: 18pt; }
    /* No tables, no floats, no images — ATS clean */
"""
```

### Pattern 5: Handoff from _finish_review

**What:** Replace the `# TODO Phase 6: trigger PDF generation here` stub in `review.py` with the actual call.
**Key:** The approved CV text is available in FSM state (`rewritten_cv`). The job text is in DB (`db.get_job_text(user_id)`). Both are accessible inside `_finish_review`.

```python
async def _finish_review(message: Message, state: FSMContext, db) -> None:
    data = await state.get_data()
    rewritten_cv = data.get("rewritten_cv", "")
    await state.clear()
    await message.answer("All sections approved! Generating your PDF...")

    job_text = await db.get_job_text(message.from_user.id)
    title = extract_job_title(job_text or "")
    filename = normalize_filename(title)

    from bot.pdf_generator import render_cv_to_pdf
    pdf_bytes = render_cv_to_pdf(rewritten_cv)
    await deliver_pdf(message, pdf_bytes, filename)
```

Note: `_finish_review` currently has signature `(message, state)` — needs `db` added. The callers `_approve_current_section` will need to propagate `db`.

### Anti-Patterns to Avoid

- **Writing PDF to disk:** Do not write to a temp file and read back. Use `HTML(string=...).write_pdf()` which returns bytes directly. Consistent with the project pattern of in-memory processing.
- **Using `<table>` for CV layout:** ATS parsers may skip table content. Use `<div>` and `<p>` elements.
- **Embedding images:** No profile photos, no icon bullets. Purely text + headings + lists.
- **Multi-column layout:** Some ATS systems read left-to-right across columns producing garbled output. Single column only.
- **Missing system deps at runtime:** WeasyPrint will raise `OSError` or import errors if Pango/Cairo are absent. Must be installed before the bot starts, not lazily.
- **Reusing `InputFile` objects:** Telegram docs warn against reusing the same `BufferedInputFile` instance across multiple sends. Always construct a fresh one.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| PDF rendering | Custom text→PDF renderer | WeasyPrint | Fonts, line-wrapping, pagination, Unicode all handled; ATS compliance is about HTML structure not raw bytes |
| Filename safety | Manual char stripping | `re.findall(r"[A-Za-z0-9]+", ...)` + join | Edge cases: Unicode in titles, slashes, dots, colons — regex extraction is safe and simple |

**Key insight:** WeasyPrint's value is not just rendering — it handles font embedding, Unicode, page breaks, and character encoding correctly, all of which affect ATS text extraction.

---

## Common Pitfalls

### Pitfall 1: Missing System Dependencies on VPS

**What goes wrong:** `weasyprint` imports successfully but fails at render time with `OSError: cannot load library 'libpango...'` or similar. Bot crashes on first PDF generation attempt.
**Why it happens:** WeasyPrint requires native Pango/Cairo/GDK-PixBuf libraries that are NOT installed by pip. They must be installed at the OS level.
**How to avoid:** Add system dependency installation to the deployment script/Dockerfile before `pip install`. Test with `python -c "from weasyprint import HTML; HTML(string='<p>test</p>').write_pdf()"` on the VPS.
**Warning signs:** ImportError or OSError referencing `libpango`, `libcairo`, or `libgdk_pixbuf` at startup.

### Pitfall 2: `_finish_review` Missing `db` Parameter

**What goes wrong:** Phase 6 needs `db` to call `get_job_text()` inside `_finish_review`, but the current signature is `(message, state)`. Callers (`_approve_current_section`) do not pass `db`.
**Why it happens:** The TODO stub was written without anticipating the DB call.
**How to avoid:** Add `db` parameter to `_finish_review` and propagate it through `_approve_current_section`. The outer handler `handle_section_review` already has access to `db` via dependency injection if the router is wired correctly, but `handle_section_review` currently has signature `(message, state)` — check if `db` needs to be added there too.
**Warning signs:** `NameError: name 'db' is not defined` at PDF generation time.

### Pitfall 3: Job Title Not Present in job_text

**What goes wrong:** The regex fails to find a title, and the filename becomes `CV_Position.pdf` which is unhelpful but not incorrect.
**Why it happens:** Some job descriptions are scraped HTML fragments with no clear title line, or the user pasted a body-only description.
**How to avoid:** This is acceptable behavior per requirements — PDF-03 says filename "reflects the job title"; a fallback of `CV_Position.pdf` is better than failing. No special handling needed beyond the fallback.

### Pitfall 4: Very Long CV Produces Oversized PDF

**What goes wrong:** Telegram has a 50MB file size limit for bots. A text CV will never approach this, but WeasyPrint can produce large PDFs if CSS is misconfigured (e.g., font embedding with large font files).
**Why it happens:** System fonts with full Unicode coverage can be large when embedded.
**How to avoid:** Use standard PDF-safe fonts (Helvetica, Times, Courier are built-in PDF fonts and don't need embedding). Test PDF size on a realistic CV.

### Pitfall 5: WeasyPrint Render Blocking the Event Loop

**What goes wrong:** `HTML(...).write_pdf()` is a synchronous CPU-bound call. Calling it directly in an async handler will block the aiogram event loop.
**Why it happens:** WeasyPrint has no async API.
**How to avoid:** Run WeasyPrint in a thread pool executor:
```python
import asyncio
loop = asyncio.get_event_loop()
pdf_bytes = await loop.run_in_executor(None, lambda: HTML(string=html).write_pdf(stylesheets=[css]))
```
Or use `asyncio.to_thread(render_cv_to_pdf, cv_text)` (Python 3.9+). The project runs Python 3.12 — `asyncio.to_thread` is appropriate.

---

## Code Examples

Verified patterns from official sources:

### WeasyPrint: HTML string to bytes

```python
# Source: WeasyPrint docs (doc.courtbouillon.org/weasyprint/stable/first_steps.html)
from weasyprint import HTML, CSS

html_string = "<h1>John Doe</h1><h2>Experience</h2><p>Software Engineer at Acme</p>"
css_string = "@page { size: A4; margin: 2cm; } body { font-family: Helvetica; font-size: 11pt; }"

pdf_bytes: bytes = HTML(string=html_string).write_pdf(
    stylesheets=[CSS(string=css_string)]
)
```

### aiogram 3: Send file from bytes

```python
# Source: aiogram 3.25.0 docs (docs.aiogram.dev/en/latest/api/upload_file.html)
from aiogram.types import BufferedInputFile

pdf_file = BufferedInputFile(file=pdf_bytes, filename="CV_SeniorEngineer_Google.pdf")
await message.answer_document(pdf_file, caption="Your ATS-optimized CV is ready!")
```

### asyncio.to_thread for blocking call

```python
# Source: Python 3.12 stdlib docs
import asyncio

pdf_bytes = await asyncio.to_thread(render_cv_to_pdf, cv_text)
```

### Minimal ATS-clean CV HTML template

```python
def _build_cv_html(cv_text: str) -> str:
    """
    Convert plain-text CV to ATS-safe HTML.
    Lines starting with ALL CAPS or matching section headers become <h2>.
    Other lines become <p> or <li> if indented.
    """
    import html as html_lib
    lines = cv_text.splitlines()
    parts = ["<!DOCTYPE html><html><body>"]
    for line in lines:
        stripped = line.strip()
        if not stripped:
            parts.append("<br>")
            continue
        escaped = html_lib.escape(stripped)
        # Heuristic: section header if short + all-caps or title-case
        if len(stripped) < 60 and (stripped.isupper() or stripped.istitle()):
            parts.append(f"<h2>{escaped}</h2>")
        elif stripped.startswith(("•", "-", "*")):
            parts.append(f"<ul><li>{escaped.lstrip('•-* ')}</li></ul>")
        else:
            parts.append(f"<p>{escaped}</p>")
    parts.append("</body></html>")
    return "\n".join(parts)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| wkhtmltopdf (system binary) | WeasyPrint (Python library) | ~2018+ | WeasyPrint is pip-installable, no extra binary path config |
| ReportLab programmatic layout | HTML/CSS to PDF | N/A | HTML template is easier to maintain and style |
| Writing temp files | in-memory bytes | established pattern | No disk I/O, cleaner, matches project conventions |

**Deprecated/outdated:**
- `pisa`/`xhtml2pdf`: Older HTML-to-PDF library, less maintained, worse CSS support. WeasyPrint is the current standard.

---

## Open Questions

1. **Does the VPS have Pango/Cairo installed?**
   - What we know: STATE.md flagged this as "Gap to confirm: WeasyPrint requires Pango/Cairo system libraries — verify deployment VPS supports these before Phase 6"
   - What's unclear: Whether the deployment environment already has these or needs explicit installation steps
   - Recommendation: Add a smoke-test task in Wave 0 of the plan: `python -c "from weasyprint import HTML; HTML(string='<p>ok</p>').write_pdf()"` on the actual VPS. If it fails, add apt-get commands to deployment docs.

2. **Should `db` be injected into `_finish_review` or should job title come from FSM state?**
   - What we know: `job_text` is stored in DB (`user_jobs` table); it is also stored in FSM state data (`job_text` key, set in `generate.py` `_run_pipeline`). Both are accessible.
   - What's unclear: FSM state is more ephemeral; DB is the persistent source of truth.
   - Recommendation: Read from FSM state data first (`data.get("job_text")`). It is already stored there by `_run_pipeline`. This avoids needing to propagate `db` into `_finish_review` and its callers. Fall back to `db.get_job_text()` if not present.

3. **Should the CV text be re-assembled from approved `sections` dict or use the original `rewritten_cv` string?**
   - What we know: Both exist in FSM state. Users may have revised individual sections during review (sections dict gets updated). The `rewritten_cv` string is the original draft before section edits.
   - What's unclear: Whether section edits are reflected back to `rewritten_cv`.
   - Recommendation: Reconstruct the final CV from the `sections` dict (in `SECTION_ORDER`) to include all user-approved revisions. Do not use `rewritten_cv` for the final PDF.

---

## Sources

### Primary (HIGH confidence)
- WeasyPrint official docs (doc.courtbouillon.org/weasyprint/stable/first_steps.html) — Python API, system deps, CSS support
- aiogram 3.25.0 docs (docs.aiogram.dev/en/latest/api/upload_file.html) — BufferedInputFile, answer_document
- Project source: `bot/handlers/review.py` — _finish_review TODO stub, FSM state data structure
- Project source: `bot/handlers/generate.py` — FSM state keys (job_text, rewritten_cv, sections)
- Project source: `.planning/STATE.md` — locked stack decisions, flagged blocker (VPS Pango/Cairo)

### Secondary (MEDIUM confidence)
- PyPI weasyprint page — confirms 68.1 is current version (2025)
- WebSearch: "Best Python PDF Generator Libraries 2025" (analyticsinsight.net, nutrient.io) — confirms WeasyPrint for HTML-to-PDF, reportlab for programmatic; consistent with project stack choice

### Tertiary (LOW confidence)
- Job title extraction regex patterns — derived from general NLP community patterns; no single authoritative source; the simple regex approach is sufficient for this use case

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — WeasyPrint is the locked decision; aiogram delivery pattern is established in codebase
- Architecture: HIGH — handoff point is a clearly marked TODO stub; FSM state structure is readable from code
- Pitfalls: MEDIUM — system dep pitfall is flagged from project STATE.md; event loop blocking pitfall is standard Python async knowledge; HIGH for patterns already used in codebase
- Job title extraction: MEDIUM — regex approach is straightforward but actual job_text format varies by scraping/paste source

**Research date:** 2026-02-27
**Valid until:** 2026-03-27 (WeasyPrint is stable; aiogram 3.x API is stable)
