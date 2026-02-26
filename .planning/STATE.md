# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-26)

**Core value:** A job applicant sends a vacancy link and gets back an ATS-optimized PDF CV — without manually editing their CV for every application.
**Current focus:** Phase 1 — Foundation

## Current Position

Phase: 1 of 6 (Foundation)
Plan: 0 of TBD in current phase
Status: Ready to plan
Last activity: 2026-02-26 — Roadmap created

Progress: [░░░░░░░░░░] 0%

## Performance Metrics

**Velocity:**
- Total plans completed: 0
- Average duration: -
- Total execution time: 0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| - | - | - | - |

**Recent Trend:**
- Last 5 plans: none yet
- Trend: -

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Stack: Python 3.12 + aiogram 3 + Claude Haiku 4.5 + PyMuPDF + WeasyPrint + SQLite + Redis
- Scraping: Playwright + stealth as best-effort; paste fallback is primary path
- PDF output: Clean ATS-friendly single-column template (not pixel-perfect replica)
- Access: Whitelist-based via Telegram user IDs; no public auth

### Pending Todos

None yet.

### Blockers/Concerns

- Research flag: Playwright stealth config against LinkedIn/Glassdoor changes frequently — validate before Phase 3 implementation
- Research flag: aiogram 3 FSM branching for approve/edit/regenerate loop is complex — review docs before Phase 5
- Gap to confirm: WeasyPrint requires Pango/Cairo system libraries — verify deployment VPS supports these before Phase 6

## Session Continuity

Last session: 2026-02-26
Stopped at: Roadmap created, ready to plan Phase 1
Resume file: None
