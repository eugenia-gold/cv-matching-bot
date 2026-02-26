# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-26)

**Core value:** A job applicant sends a vacancy link and gets back an ATS-optimized PDF CV — without manually editing their CV for every application.
**Current focus:** Phase 1 — Foundation

## Current Position

Phase: 1 of 6 (Foundation)
Plan: 2 of 5 in current phase
Status: In progress
Last activity: 2026-02-26 — Completed 01-02 bot middleware, handlers, and entry point

Progress: [██░░░░░░░░] 10%

## Performance Metrics

**Velocity:**
- Total plans completed: 2
- Average duration: 1 min
- Total execution time: 0.03 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 2 | 2 min | 1 min |

**Recent Trend:**
- Last 5 plans: 01-01 (1 min), 01-02 (1 min)
- Trend: baseline

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Stack: Python 3.12 + aiogram 3 + Claude Haiku 4.5 + PyMuPDF + WeasyPrint + SQLite + Redis
- Scraping: Playwright + stealth as best-effort; paste fallback is primary path
- PDF output: Clean ATS-friendly single-column template (not pixel-perfect replica)
- Access: Whitelist-based via Telegram user IDs; no public auth
- [01-01] Two separate SQLite files (app.db / fsm.db) to avoid schema collision with aiogram-fsm-sqlitestorage
- [01-01] ADMIN_ID cast to int in load_config() to prevent silent type mismatch in admin guard
- [01-01] INSERT OR IGNORE for add_user — idempotent whitelist additions
- [01-02] WhitelistMiddleware on dp.update.outer_middleware() to cover all update types (not just Message)
- [01-02] Non-user events dropped silently when event_from_user is None
- [01-02] admin_router included before common_router for correct command precedence

### Pending Todos

None yet.

### Blockers/Concerns

- Research flag: Playwright stealth config against LinkedIn/Glassdoor changes frequently — validate before Phase 3 implementation
- Research flag: aiogram 3 FSM branching for approve/edit/regenerate loop is complex — review docs before Phase 5
- Gap to confirm: WeasyPrint requires Pango/Cairo system libraries — verify deployment VPS supports these before Phase 6

## Session Continuity

Last session: 2026-02-26
Stopped at: Completed 01-02-PLAN.md (bot middleware, handlers, entry point)
Resume file: None
