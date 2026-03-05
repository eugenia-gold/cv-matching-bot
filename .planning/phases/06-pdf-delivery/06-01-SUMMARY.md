---
phase: 06-pdf-delivery
plan: 01
subsystem: pdf-generator
tags: [pdf, weasyprint, cv, ats]
dependency_graph:
  requires: []
  provides: [bot/pdf_generator.py]
  affects: [bot/handlers/review.py, bot/handlers/generate.py]
tech_stack:
  added: [weasyprint>=60.0]
  patterns: [sync-fn-via-asyncio-to-thread, deferred-import-for-optional-dep]
key_files:
  created: [bot/pdf_generator.py]
  modified: [requirements.txt]
decisions:
  - WeasyPrint imported inside render_cv_to_pdf function body to give clean ImportError on missing system deps (Pango/Cairo)
  - _build_cv_html produces ATS-clean HTML with no table/img/float/multi-column elements
  - render_cv_to_pdf is synchronous; callers use asyncio.to_thread() to avoid blocking event loop
metrics:
  duration: 3 min
  completed_date: "2026-03-05"
  tasks: 2
  files: 2
---

# Phase 6 Plan 01: PDF Generator Summary

**One-liner:** ATS-clean PDF rendering module using WeasyPrint with plain-text CV to HTML conversion, job title extraction, and safe filename normalization.

## What Was Built

`bot/pdf_generator.py` provides three public functions and one private helper:

- `_build_cv_html(cv_text)` — converts plain-text CV to ATS-safe HTML (no `<table>`, no `<img>`, no floats). Section headers (short uppercase/title-case lines) become `<h2>`, bullets become `<ul><li>`, empty lines become `<br>`, all other lines become `<p>`.
- `render_cv_to_pdf(cv_text)` — synchronous function that renders the HTML via WeasyPrint with A4 margins and a clean sans-serif stylesheet. WeasyPrint is imported inside the function body so missing system deps produce a clear `ImportError` at call time, not at import time.
- `extract_job_title(job_text)` — extracts a human-readable title via explicit label regex first, then first short non-empty line fallback, then "Position".
- `normalize_filename(title)` — produces `CV_<TitleCase>.pdf` with only alphanumeric characters.

`requirements.txt` updated with `weasyprint>=60.0`.

## Verified Test Output

```
All extract/normalize tests passed
weasyprint>=60.0
weasyprint present in requirements.txt
(cv_text: str) -> bytes
```

## Deviations from Plan

None - plan executed exactly as written.

## Commits

| Task | Commit  | Description |
|------|---------|-------------|
| 1    | 2bbf761 | feat(06-01): add bot/pdf_generator.py with render, extract, and normalize functions |
| 2    | db61565 | chore(06-01): add weasyprint>=60.0 to requirements.txt |

## Self-Check: PASSED

- bot/pdf_generator.py: FOUND
- requirements.txt weasyprint line: FOUND
- Commit 2bbf761: FOUND
- Commit db61565: FOUND
