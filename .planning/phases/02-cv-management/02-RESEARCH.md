# Phase 2: CV Management - Research

**Researched:** 2026-02-26
**Domain:** Telegram document handling (aiogram 3), PDF text extraction (PyMuPDF), SQLite per-user storage (aiosqlite)
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| CVM-01 | User can upload a master CV as PDF; bot stores it per user | aiogram 3 document handler with `F.document.mime_type == "application/pdf"`, PyMuPDF text extraction, new `cv_text` column in users table or separate `cv_store` table in app.db |
| CVM-02 | User can replace their stored CV by uploading a new PDF | `INSERT OR REPLACE` / `UPDATE` on same user_id key; same handler path as CVM-01, detect existing record and confirm replacement |
</phase_requirements>

---

## Summary

Phase 2 adds CV upload to the existing aiogram 3 + aiosqlite + SQLite foundation from Phase 1. The flow is: user sends a PDF → bot downloads it to memory (BytesIO), not disk → PyMuPDF extracts text → text stored in SQLite per user_id → bot confirms. For replacement (CVM-02), the same handler path uses an UPSERT, no second command needed.

The success criteria require a "poor quality" warning. PyMuPDF provides reliable heuristics: image-coverage ratio (≥95% of page covered by an image = likely scanned) and total extracted character count (< threshold = suspect). Table-heavy PDFs are harder to detect automatically; a character-to-page ratio heuristic is the practical signal.

No new packages are required beyond PyMuPDF (already in the project stack). The pattern fits cleanly into the existing handler/database architecture from Phase 1.

**Primary recommendation:** Handle PDF upload with a single `F.document.mime_type == "application/pdf"` handler. Download to `io.BytesIO` via `bot.download(document)`. Extract text with PyMuPDF. Store extracted text (not raw PDF bytes) in a new `user_cvs` table. Warn if quality heuristics fail.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| aiogram | 3.25.0 (pinned in requirements.txt) | Handle incoming PDF Document messages, download file to BytesIO | Already used; F magic filter supports mime_type check natively |
| PyMuPDF | latest stable (not yet in requirements.txt) | Open PDF from BytesIO, extract text, run quality heuristics | Project stack decision (STATE.md); best-in-class Python PDF library |
| aiosqlite | ≥0.20.0 (pinned) | Persist extracted CV text per user_id | Already used for app.db |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| io.BytesIO | stdlib | In-memory file buffer for bot.download() | Always — avoids writing PDF to disk |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| PyMuPDF | pypdf / pdfplumber | PyMuPDF is faster, better image detection support, already in project stack decision |
| Store extracted text (TEXT) | Store raw PDF bytes (BLOB) | Text storage: simpler, smaller, directly usable by LLM. Raw PDF needed only if re-extraction is required later — not needed for v1 |
| UPSERT for CVM-02 | Separate `/upload_cv` and `/replace_cv` commands | Single handler with UPSERT is simpler UX; user just sends a PDF anytime |

**Installation:**
```bash
pip install pymupdf
```

---

## Architecture Patterns

### Recommended Project Structure

```
bot/
├── handlers/
│   ├── cv.py            # New: PDF upload handler (CVM-01, CVM-02)
│   ├── admin.py         # Existing
│   └── common.py        # Existing
├── database.py          # Add: save_cv_text(), get_cv_text() methods
├── cv_utils.py          # New: PyMuPDF extraction + quality check logic
├── middlewares/
│   └── auth.py          # Existing
├── config.py            # Existing
└── main.py              # Add: dp.include_router(cv_router)
```

### Pattern 1: Document Handler with MIME Filter

**What:** Use aiogram 3 magic filter to handle only PDF documents.
**When to use:** Any time a document-type message needs MIME-type routing.

```python
# bot/handlers/cv.py
# Source: https://docs.aiogram.dev/en/latest/dispatcher/filters/magic_filters.html

from aiogram import Router, F, Bot
from aiogram.types import Message
import io

router = Router()

@router.message(F.document.mime_type == "application/pdf")
async def handle_cv_upload(message: Message, bot: Bot, db: "Database") -> None:
    await message.answer("Processing your CV...")
    pdf_bytes = io.BytesIO()
    await bot.download(message.document, destination=pdf_bytes)
    pdf_bytes.seek(0)
    # pass to extraction + storage
```

### Pattern 2: PyMuPDF In-Memory Extraction with Quality Check

**What:** Open PDF from BytesIO, extract text, run quality heuristics before storing.
**When to use:** Every CV upload — quality check gates the warning.

```python
# bot/cv_utils.py
# Source: https://pymupdf.readthedocs.io/en/latest/tutorial.html
#         https://github.com/pymupdf/PyMuPDF/discussions/1653

import fitz  # PyMuPDF
import io

MIN_CHARS_PER_PAGE = 100  # below this: warn about quality

def extract_cv_text(pdf_bytes: io.BytesIO) -> tuple[str, list[str]]:
    """
    Returns (extracted_text, warnings).
    warnings is a list of human-readable warning strings (empty = OK).
    """
    doc = fitz.open(stream=pdf_bytes.read(), filetype="pdf")
    warnings = []
    full_text_parts = []

    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text")
        full_text_parts.append(text)

        # Heuristic 1: image coverage (scanned PDF detection)
        images = page.get_images(full=True)
        for img in images:
            xref = img[0]
            try:
                image_rect = page.get_image_bbox(xref)
                coverage = abs(image_rect & page.rect) / abs(page.rect)
                if coverage >= 0.90:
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

    # Deduplicate warnings
    warnings = list(dict.fromkeys(warnings))
    return full_text, warnings
```

### Pattern 3: Database UPSERT for CVM-01 / CVM-02

**What:** Single SQL operation handles both first upload and replacement.
**When to use:** Storing or updating CV text per user.

```python
# bot/database.py — add to Database class

async def save_cv_text(self, user_id: int, cv_text: str) -> None:
    """Insert or replace CV text for user. Handles both CVM-01 and CVM-02."""
    await self._db.execute(
        """
        INSERT INTO user_cvs (user_id, cv_text, uploaded_at)
        VALUES (?, ?, datetime('now'))
        ON CONFLICT(user_id) DO UPDATE SET
            cv_text = excluded.cv_text,
            uploaded_at = excluded.uploaded_at
        """,
        (user_id, cv_text),
    )
    await self._db.commit()

async def get_cv_text(self, user_id: int) -> str | None:
    """Retrieve stored CV text for user, or None if not uploaded."""
    async with self._db.execute(
        "SELECT cv_text FROM user_cvs WHERE user_id = ?", (user_id,)
    ) as cursor:
        row = await cursor.fetchone()
    return row[0] if row else None

async def has_cv(self, user_id: int) -> bool:
    async with self._db.execute(
        "SELECT 1 FROM user_cvs WHERE user_id = ?", (user_id,)
    ) as cursor:
        return await cursor.fetchone() is not None
```

**Schema addition** (add to `init_db()` in database.py):

```python
await db.execute("""
    CREATE TABLE IF NOT EXISTS user_cvs (
        user_id     INTEGER PRIMARY KEY REFERENCES users(user_id),
        cv_text     TEXT    NOT NULL,
        uploaded_at TEXT    DEFAULT (datetime('now'))
    )
""")
```

### Pattern 4: Replacement Confirmation Flow

**What:** When user already has a CV, confirm replacement before overwriting.
**When to use:** Implement per success criteria #2 — replacement is silent (no extra confirm step needed per UX simplicity) OR show "CV replaced" in the confirmation message. Success criteria says "uploading a second PDF has their stored CV replaced" — no confirmation gate required.

**Recommended:** Single upload handler, no confirmation prompt. Just report "CV stored" vs "CV updated" in the response message based on `has_cv()` check before save.

### Anti-Patterns to Avoid

- **Storing raw PDF bytes in SQLite:** Increases DB size, adds no value — only the extracted text is used downstream.
- **Writing PDF to disk:** Temporary files are a leak risk; use `io.BytesIO` throughout.
- **Filtering by file extension (`.pdf`):** Telegram `document.file_name` is user-controlled. Always check `document.mime_type == "application/pdf"` instead.
- **Running quality check after storing:** Check quality first, warn user, then store. If extraction yields empty string, reject the upload with a clear message.
- **Adding cv_router after common_router:** Use `dp.include_router(cv_router)` before `common_router` in main.py, or ensure common handler doesn't catch document messages first.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| PDF parsing | Custom binary parser | PyMuPDF (fitz) | Font tables, encoding, compression are complex |
| Image-based PDF detection | Pixel diff / ML model | PyMuPDF image bbox coverage ratio | Built-in, fast, no extra deps |
| Async file download | Manual httpx to Telegram CDN | `bot.download(document, destination=BytesIO())` | Handles auth, chunking, retries |
| UPSERT logic | SELECT + conditional INSERT/UPDATE | SQLite `INSERT ... ON CONFLICT DO UPDATE` | Atomic, race-condition safe |

**Key insight:** All PDF complexity (encoding, fonts, embedded fonts, compression streams) is handled by PyMuPDF's MuPDF C core. Text extraction edge cases have been solved at the library level — don't reproduce them.

---

## Common Pitfalls

### Pitfall 1: PDF Telegram MIME Type Inconsistency

**What goes wrong:** Telegram sometimes sends PDFs with `mime_type = "application/octet-stream"` or other values for certain clients.
**Why it happens:** Mobile clients and some platforms don't set MIME correctly.
**How to avoid:** Filter on `F.document.mime_type == "application/pdf"` AND add a fallback check on `file_name.endswith(".pdf")` inside the handler, or handle the non-PDF case with a "please send a PDF" reply.
**Warning signs:** Users report bot not responding to their PDF.

### Pitfall 2: Empty Extraction Accepted Silently

**What goes wrong:** PyMuPDF extracts an empty string from an image-based PDF; empty string is stored as the CV; later phases fail silently.
**Why it happens:** No guard on extraction result length.
**How to avoid:** After extraction, if `len(full_text.strip()) < 50`, reject the upload entirely: "Could not extract text from this PDF. Please ensure it contains selectable text."
**Warning signs:** `cv_text` column in DB contains empty or whitespace-only strings.

### Pitfall 3: BytesIO Position Not Reset

**What goes wrong:** `fitz.open(stream=pdf_bytes.read(), ...)` returns empty document because BytesIO position is at end after `bot.download()`.
**Why it happens:** `bot.download()` writes to BytesIO and leaves the position at EOF.
**How to avoid:** Always call `pdf_bytes.seek(0)` before passing to PyMuPDF.
**Warning signs:** PyMuPDF opens a 0-page document, no errors thrown.

### Pitfall 4: Telegram File Size Limit

**What goes wrong:** `bot.download()` fails or times out for large PDFs.
**Why it happens:** Telegram Bot API allows documents up to 20MB. Most CVs are <1MB, but users might send wrong files.
**How to avoid:** Check `message.document.file_size` before downloading. Reject if > 5MB (reasonable CV limit) with a friendly message.
**Warning signs:** TimeoutError from bot.download on large files.

### Pitfall 5: Router Registration Order

**What goes wrong:** PDF documents are caught by `common_router` before `cv_router` can handle them (if common_router has a catch-all document handler).
**Why it happens:** aiogram processes routers in include order.
**How to avoid:** Register `cv_router` before `common_router` in main.py. Current Phase 1 common_router only has a `/start` handler, so this is low risk but must be maintained.

---

## Code Examples

Verified patterns from official sources:

### Full Handler Flow

```python
# bot/handlers/cv.py
import io
from aiogram import Router, F, Bot
from aiogram.types import Message
from bot.database import Database
from bot.cv_utils import extract_cv_text

cv_router = Router()
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

@cv_router.message(F.document.mime_type == "application/pdf")
async def handle_cv_upload(message: Message, bot: Bot, db: Database) -> None:
    doc = message.document

    # Guard: file size
    if doc.file_size and doc.file_size > MAX_FILE_SIZE_BYTES:
        await message.answer("File too large. Please send a PDF under 5 MB.")
        return

    await message.answer("Reading your CV...")

    # Download to memory
    pdf_bytes = io.BytesIO()
    await bot.download(doc, destination=pdf_bytes)
    pdf_bytes.seek(0)

    # Extract text + quality check
    cv_text, warnings = extract_cv_text(pdf_bytes)

    if len(cv_text.strip()) < 50:
        await message.answer(
            "Could not extract readable text from this PDF.\n"
            "Please make sure your CV is not a scanned image and contains selectable text."
        )
        return

    # Check if replacing
    is_update = await db.has_cv(message.from_user.id)
    await db.save_cv_text(message.from_user.id, cv_text)

    # Build response
    action = "updated" if is_update else "stored"
    response = f"Your CV has been {action}.\n"
    if warnings:
        response += "\nWarning: Some pages may not have extracted well:\n"
        response += "\n".join(f"- {w}" for w in warnings[:3])  # cap at 3 warnings

    await message.answer(response)
```

### Schema Init (addition to database.py init_db)

```python
# Source: SQLite ON CONFLICT DO UPDATE — https://www.sqlite.org/lang_upsert.html
await db.execute("""
    CREATE TABLE IF NOT EXISTS user_cvs (
        user_id     INTEGER PRIMARY KEY REFERENCES users(user_id),
        cv_text     TEXT    NOT NULL,
        uploaded_at TEXT    DEFAULT (datetime('now'))
    )
""")
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `fitz` import name | `pymupdf` import (fitz kept as alias) | PyMuPDF 1.24+ | `import fitz` still works; no code change needed |
| `bot.download_file(file_path, dest)` (two-step) | `bot.download(document, destination=dest)` (one-step) | aiogram 3.x | Simpler, no need to call get_file first |

**No deprecated patterns detected** for this phase's scope.

---

## Open Questions

1. **Table-heavy CV detection heuristic**
   - What we know: PyMuPDF extracts text from tables but may produce garbled ordering (column text merged without spacing)
   - What's unclear: No simple API to detect "this PDF is primarily table-based" without heuristics on character density vs whitespace ratio
   - Recommendation: Use word count per page (< 50 words but > 50 chars = suspect table layout). Warn user: "Your CV appears to use heavy table formatting, which may affect text quality." Flag for manual review in the warning message.

2. **PyMuPDF version to pin**
   - What we know: PyMuPDF is not yet in requirements.txt; project stack decision says to use it
   - What's unclear: Latest stable version as of research date
   - Recommendation: Run `pip install pymupdf` and pin whatever version installs (e.g., `pymupdf>=1.24.0`)

---

## Validation Architecture

> `workflow.nyquist_validation` not present in config.json — section omitted per instructions.

*(config.json has no `nyquist_validation` key; skip this section.)*

---

## Sources

### Primary (HIGH confidence)

- [aiogram 3 Magic Filters docs](https://docs.aiogram.dev/en/latest/dispatcher/filters/magic_filters.html) — F.document.mime_type filter pattern
- [aiogram 3 Download File docs](https://docs.aiogram.dev/en/stable/api/download_file.html) — bot.download() API
- [PyMuPDF Tutorial](https://pymupdf.readthedocs.io/en/latest/tutorial.html) — page.get_text(), fitz.open(stream=...)
- [SQLite UPSERT docs](https://www.sqlite.org/lang_upsert.html) — INSERT ... ON CONFLICT DO UPDATE

### Secondary (MEDIUM confidence)

- [PyMuPDF Discussion #1653](https://github.com/pymupdf/PyMuPDF/discussions/1653) — scanned PDF detection heuristics (image coverage ratio ≥ 0.95)
- [PyMuPDF Issue #567](https://github.com/pymupdf/PyMuPDF/issues/567) — empty text extraction from scanned pages behavior confirmed

### Tertiary (LOW confidence)

- WebSearch findings on aiosqlite BLOB vs TEXT storage — general SQLite documentation used instead; TEXT storage recommendation backed by official SQLite BLOB guidance

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already decided in project STATE.md; aiogram and aiosqlite in production from Phase 1; PyMuPDF in official stack decision
- Architecture: HIGH — handler/database pattern matches Phase 1 exactly; code patterns verified against official aiogram 3 and PyMuPDF docs
- Pitfalls: HIGH for BytesIO/MIME/size issues (common, documented); MEDIUM for table-heavy detection (heuristic, not API-backed)

**Research date:** 2026-02-26
**Valid until:** 2026-03-28 (stable libraries; aiogram 3.x API unlikely to change for these operations)
