---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: unknown
last_updated: "2026-03-05T20:22:27.121Z"
progress:
  total_phases: 6
  completed_phases: 6
  total_plans: 14
  completed_plans: 14
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-26)

**Core value:** A job applicant sends a vacancy link and gets back an ATS-optimized PDF CV — without manually editing their CV for every application.
**Current focus:** Phase 3 — Job Input

## Current Position

Phase: 3 of 6 (Job Input)
Plan: 2 of 3 in current phase
Status: In progress
Last activity: 2026-02-26 — Completed 03-01 scraper and job storage foundation

Progress: [███░░░░░░░] 20%

## Performance Metrics

**Velocity:**
- Total plans completed: 3
- Average duration: 1.7 min
- Total execution time: 0.08 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 2 | 2 min | 1 min |
| 02-cv-management | 1 | 3 min | 3 min |
| 03-job-input | 1 | 5 min | 5 min |

**Recent Trend:**
- Last 5 plans: 01-01 (1 min), 01-02 (1 min), 02-01 (3 min)
- Trend: baseline

*Updated after each plan completion*
| Phase 03-job-input P01 | 5 | 2 tasks | 3 files |
| Phase 03-job-input P02 | 1 | 2 tasks | 2 files |
| Phase 04-llm-pipeline P01 | 2 | 2 tasks | 4 files |
| Phase 04-llm-pipeline P02 | 3 | 2 tasks | 2 files |
| Phase 04-llm-pipeline P03 | 2 | 1 tasks | 1 files |
| Phase 04-llm-pipeline P04 | 3 | 1 tasks | 1 files |
| Phase 05-review-flow P01 | 8 | 2 tasks | 2 files |
| Phase 05-review-flow P02 | 3 | 2 tasks | 2 files |
| Phase 05-review-flow P03 | 3 | 1 tasks | 1 files |
| Phase 06-pdf-delivery P01 | 3 | 2 tasks | 2 files |
| Phase 06-pdf-delivery P02 | 5 | 2 tasks | 1 files |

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
- [Phase 02-cv-management]: UPSERT handles CVM-01 and CVM-02 via single code path in save_cv_text
- [Phase 02-cv-management]: PDF bytes downloaded to in-memory BytesIO — no disk writes for CV content
- [Phase 03-job-input]: playwright-stealth==2.0.2 pinned; Semaphore(2) for RAM control; domcontentloaded+2s wait for SPAs; user_jobs mirrors user_cvs UPSERT pattern
- [Phase 03-job-input]: Handler import order in main.py: job_router import placed before common_router import for correct str.index ordering
- [Phase 04-01]: AsyncAnthropic singleton initialized once via init_llm_client(); RuntimeError raised if called before init
- [Phase 04-01]: extract_keywords_json uses regex fallback on JSONDecodeError before returning []
- [Phase 04-llm-pipeline]: Task-set pattern used for fire-and-forget background tasks to prevent asyncio GC
- [Phase 04-llm-pipeline]: init_llm_client called before db init to fail fast on bad Anthropic API key
- [Phase 04-03]: Replace real-looking credential values with placeholders in .env.example to avoid committing real tokens
- [Phase 04-04]: Send rewritten CV as .txt file via BufferedInputFile/answer_document to bypass Telegram 4096-char limit
- [Phase 05-review-flow]: Lazy imports inside handler function bodies for cross-module FSM references to avoid circular import between review.py and generate.py
- [Phase 05-review-flow]: split_cv_into_sections falls back to full text as summary when fewer than 2 headers found
- [Phase 05-review-flow]: review_router registered after generate_router and before common_router for FSM handler priority
- [Phase 05-review-flow]: send_long_message splits on newline boundaries; _send_section now sends header+chunked body+footer as three separate messages to avoid TelegramBadRequest on long section text
- [Phase 06-01]: WeasyPrint imported inside render_cv_to_pdf function body for clear ImportError on missing system deps
- [Phase 06-pdf-delivery]: FSM state read before state.clear() in _finish_review to preserve sections and job_text
- [Phase 06-pdf-delivery]: WeasyPrint system deps (libpango/libharfbuzz/libpangoft2) required on VPS before PDF delivery works in production; graceful text fallback used on dev

### Pending Todos

None yet.

### Blockers/Concerns

- Research flag: Playwright stealth config against LinkedIn/Glassdoor changes frequently — validate before Phase 3 implementation
- Research flag: aiogram 3 FSM branching for approve/edit/regenerate loop is complex — review docs before Phase 5
- Gap to confirm: WeasyPrint requires Pango/Cairo system libraries — verify deployment VPS supports these before Phase 6

## Session Continuity

Last session: 2026-02-26
Stopped at: Completed 03-01-PLAN.md (scraper and job storage foundation)
Resume file: None
