---
phase: 06-pdf-delivery
plan: 02
subsystem: telegram-delivery
tags: [pdf, weasyprint, aiogram, fsm, bufferedinputfile]

requires:
  - phase: 06-01
    provides: [bot/pdf_generator.py with render_cv_to_pdf, extract_job_title, normalize_filename]
provides:
  - "_finish_review in bot/handlers/review.py delivers ATS-optimized PDF (or text fallback) via Telegram"
affects: [vps-deployment, weasyprint-system-deps]

tech-stack:
  added: []
  patterns: [read-fsm-state-before-clear, asyncio-to-thread-for-sync-pdf, bufferedinputfile-answer-document]

key-files:
  created: []
  modified: [bot/handlers/review.py]

key-decisions:
  - "FSM state data is read before state.clear() — fix to original ordering bug where clear() preceded get_data()"
  - "Final CV is assembled from sections dict in SECTION_ORDER order, not from rewritten_cv string"
  - "PDF generation failure triggers graceful text fallback (first 3000 chars of assembled CV)"
  - "WeasyPrint system deps (libpango, libharfbuzz, libpangoft2) must be installed on VPS before PDF delivery works in production"

patterns-established:
  - "PDF delivery: asyncio.to_thread(render_cv_to_pdf) + BufferedInputFile + answer_document"

requirements-completed: [PDF-01, PDF-02, PDF-03]

duration: 5min
completed: "2026-03-05"
---

# Phase 6 Plan 02: Wire PDF Delivery into Review Flow Summary

**_finish_review now assembles final CV from approved sections and delivers an ATS-optimized PDF via Telegram, with graceful text fallback when WeasyPrint system deps are absent.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-03-05T19:42:14Z
- **Completed:** 2026-03-05T19:47:00Z
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments

- Replaced the `# TODO Phase 6` stub in `_finish_review` with full PDF generation and Telegram delivery
- FSM state is now read before `state.clear()` — critical ordering fix preserving `sections` and `job_text`
- Final CV reconstructed from `sections` dict in `SECTION_ORDER` canonical order (not the draft `rewritten_cv`)
- PDF sent as document attachment via `BufferedInputFile + answer_document` with a normalized filename (`CV_*.pdf`)
- Graceful fallback confirmed working: on dev macOS (no Pango/Cairo) the bot delivered CV as text with the message "PDF generation failed. Here is your approved CV as text:" — acceptance condition (b) met

## Task Commits

1. **Task 1: Replace _finish_review TODO stub** - `f024ce9` (feat)
2. **Task 2: End-to-end smoke test** - human-verified (no code commit; fallback path confirmed)

## Files Created/Modified

- `bot/handlers/review.py` — `_finish_review` function body replaced: reads state, assembles CV, generates PDF via asyncio.to_thread, sends via answer_document, falls back to text on exception

## Decisions Made

- Read `state.get_data()` before `state.clear()` — original stub had this backwards
- Lazy import of `bot.pdf_generator` inside `_finish_review` body (consistent with project pattern for cross-module FSM references)
- Graceful fallback truncates fallback text to 3000 chars to stay within Telegram limits

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

**WeasyPrint system dependency gap on dev macOS:**
WeasyPrint requires `libpango-1.0-0`, `libharfbuzz0b`, and `libpangoft2-1.0-0` (or equivalent). These are not present on the developer's macOS machine. The graceful fallback triggered correctly and delivered the CV as text.

**VPS setup required before PDF delivery works in production:**
Run on the deployment server:
```bash
apt install -y libpango-1.0-0 libharfbuzz0b libpangoft2-1.0-0 libpangocairo-1.0-0
# or install via pipx/apt:
apt install -y weasyprint
```
Alternatively, install `weasyprint` system package which pulls in all required shared libraries.

## User Setup Required

**VPS action needed before PDF delivery works in production:**
- Install WeasyPrint system dependencies: `apt install -y libpango-1.0-0 libharfbuzz0b libpangoft2-1.0-0 libpangocairo-1.0-0`
- Then verify: `python3 -c "from weasyprint import HTML; print('WeasyPrint OK')"`

Until this is done, the bot will continue to deliver the CV as a text fallback — no crash, no data loss.

## Next Phase Readiness

- Phase 6 is complete. The full pipeline (scrape job -> rewrite CV -> review sections -> deliver PDF) is wired end-to-end.
- Only remaining gap: WeasyPrint system deps on VPS for production PDF generation.
- No further phases planned in current roadmap.

---
*Phase: 06-pdf-delivery*
*Completed: 2026-03-05*
