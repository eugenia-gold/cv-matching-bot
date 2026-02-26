---
status: complete
phase: 02-cv-management
source: [02-01-SUMMARY.md]
started: 2026-02-26T20:30:00Z
updated: 2026-02-26T20:30:00Z
---

## Current Test
<!-- OVERWRITE each test - shows where we are -->

[testing complete]

## Tests

### 1. First PDF Upload — Stored Confirmation
expected: Send a valid PDF (with selectable text) to the bot as a whitelisted user. Bot replies "Your CV has been stored."
result: pass

### 2. Second PDF Upload — Silent Replace
expected: Send a second PDF to the same whitelisted user. Bot replies "Your CV has been updated." with no extra prompt — silent replace.
result: pass

### 3. Oversized PDF Rejected
expected: Send a PDF larger than 5 MB. Bot rejects it before downloading with a friendly size error message.
result: pass

### 4. Empty / Image-Only PDF Rejected
expected: Send a PDF that yields fewer than 50 characters of extracted text (e.g. a scanned image-only PDF with no selectable text). Bot replies with a clear "no selectable text" message and does NOT store the CV.
result: pass

### 5. Scanned PDF — Quality Warning
expected: Send a PDF where most pages are scanned (image coverage ≥ 90%). Bot stores the CV AND appends a quality warning to the confirmation message.
result: pass

### 6. Non-PDF Document — No Response
expected: Send a non-PDF document (e.g. a .docx or .txt file) as a whitelisted user. Bot does not respond to it (falls through to other handlers or is silently ignored).
result: pass

## Summary

total: 6
passed: 6
issues: 0
pending: 0
skipped: 0

## Gaps

[none yet]
