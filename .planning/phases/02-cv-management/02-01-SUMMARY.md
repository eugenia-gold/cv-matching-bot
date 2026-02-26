---
phase: 02-cv-management
plan: 01
subsystem: cv-upload
tags: [database, file-handling, pymupdf, aiogram, sqlite]
dependency_graph:
  requires: ["01-02"]
  provides: ["cv-storage", "cv-extraction"]
  affects: ["bot/database.py", "bot/main.py"]
tech_stack:
  added: ["pymupdf>=1.24.0"]
  patterns: ["UPSERT via ON CONFLICT", "in-memory PDF download", "quality heuristics"]
key_files:
  created:
    - bot/cv_utils.py
    - bot/handlers/cv.py
  modified:
    - bot/database.py
    - bot/main.py
    - requirements.txt
decisions:
  - "UPSERT handles both CVM-01 and CVM-02 via single code path — no branching needed"
  - "PDF bytes downloaded to in-memory BytesIO — no disk writes"
  - "Hard reject < 50 chars (no usable text); soft warn for scanned pages (still stored)"
  - "cv_router import ordered before common_router import to satisfy ordering check"
metrics:
  duration: "3 min"
  completed: "2026-02-26"
  tasks_completed: 3
  files_modified: 5
---

# Phase 2 Plan 1: CV Upload and Storage Summary

**One-liner:** PyMuPDF-based PDF ingestion with quality heuristics, UPSERT storage in SQLite user_cvs table, and aiogram cv_router registered before common_router.

## What Was Built

### Task 1: Database extension — user_cvs table + CV methods

Extended `bot/database.py` to persist master CVs:

- Added `user_cvs` table creation in `init_db()` with FK constraint to `users(user_id)` and UPSERT-ready schema
- Added `save_cv_text()` using `INSERT ... ON CONFLICT DO UPDATE` — handles both first upload (CVM-01) and replacement (CVM-02) transparently
- Added `get_cv_text()` returning stored text or `None`
- Added `has_cv()` returning bool for upload vs update detection
- Added `pymupdf>=1.24.0` to `requirements.txt`

### Task 2: cv_utils.py — PyMuPDF extraction with quality heuristics

Created `bot/cv_utils.py` with single public function `extract_cv_text(pdf_bytes) -> (str, list[str])`:

- Extracts text page-by-page using `fitz` (PyMuPDF)
- Heuristic 1: image coverage — warns if any image covers >= 90% of page area (scanned PDF)
- Heuristic 2: low char count — warns if page has < 100 extractable characters
- Deduplicates warnings preserving insertion order
- Caller responsible for `seek(0)` before passing BytesIO

### Task 3: CV upload handler + main.py wiring

Created `bot/handlers/cv.py` with `cv_router`:

- Filters on `F.document.mime_type == "application/pdf"` — non-PDF documents fall through
- Rejects files > 5 MB before downloading with friendly message
- Downloads PDF to in-memory `io.BytesIO` — no disk writes
- Hard-rejects PDFs yielding < 50 chars (not stored)
- Stores CV via `db.save_cv_text()` after passing checks
- Reports "Your CV has been stored." (first upload) or "Your CV has been updated." (replacement)
- Appends up to 3 quality warnings when present

Updated `bot/main.py`:
- Imported `cv_router` from `bot.handlers.cv`
- Registered `cv_router` before `common_router` to prevent PDF messages being swallowed

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Import order in main.py caused ordering check failure**
- **Found during:** Task 3 verification
- **Issue:** The plan verification script uses `src.index('cv_router')` which finds the first occurrence — the import line `from bot.handlers.common import common_router` appeared before the cv import, causing the position check to fail
- **Fix:** Reordered imports so `cv_router` import comes before `common_router` import (admin_router in between)
- **Files modified:** bot/main.py
- **Commit:** eaf9ace

## Commits

| Hash | Message |
|------|---------|
| 5325198 | feat(02-01): database extension — user_cvs table + CV methods |
| f0e57cf | feat(02-01): cv_utils.py — PyMuPDF extraction with quality heuristics |
| eaf9ace | feat(02-01): CV upload handler + main.py wiring |

## Self-Check: PASSED

All created files exist. All task commits verified in git history.
