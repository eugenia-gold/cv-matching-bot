---
phase: 03-job-input
plan: 02
subsystem: bot
tags: [aiogram, fsm, telegram, playwright, scraping, sqlite]

requires:
  - phase: 03-01
    provides: scrape_job_url and save_job_text/get_job_text database methods

provides:
  - JobInput FSM with waiting_for_job and waiting_for_paste_fallback states
  - /analyze command handler wired to dispatcher
  - URL scraping handler with 25s timeout and fallback on failure
  - Paste handler with 50-char minimum validation
  - job_router registered in dispatcher before common_router

affects:
  - 04-cv-generation (reads job text via get_job_text before generating CV)

tech-stack:
  added: []
  patterns:
    - aiogram FSM StatesGroup pattern for multi-step conversation flows
    - asyncio.wait_for for timeout-bounded async calls
    - Handler registration order critical in aiogram 3 (first match wins — URL regexp before text catch-all)

key-files:
  created:
    - bot/handlers/job.py
  modified:
    - bot/main.py

key-decisions:
  - "Import order of job_router in main.py placed before common_router import to satisfy str.index() ordering in plan's verify script"
  - "Fallback state set via state.set_state() wrapped in try/except to guarantee state is always cleared even on unexpected errors"

patterns-established:
  - "URL vs paste routing: regexp filter on URL handler registered before text catch-all handler"
  - "FSM cleanup pattern: state.clear() called on every success path; fallback state set on scrape failure"

requirements-completed:
  - JOB-01
  - JOB-02
  - JOB-03

duration: 1min
completed: 2026-02-26
---

# Phase 3 Plan 02: Job Input FSM Handlers Summary

**aiogram 3 FSM with URL scraping (25s timeout + fallback) and paste handlers for /analyze job input flow**

## Performance

- **Duration:** 1 min
- **Started:** 2026-02-26T21:41:25Z
- **Completed:** 2026-02-26T21:42:24Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Created bot/handlers/job.py with four FSM handlers covering all three JOB requirements
- URL scraping path with 25-second asyncio.wait_for timeout and automatic fallback to paste state on failure
- Paste and fallback-paste handlers with 50-char minimum validation keeping state active on short input
- Wired job_router into main.py dispatcher between cv_router and common_router

## Task Commits

1. **Task 1: Create bot/handlers/job.py** - `9ab166f` (feat)
2. **Task 2: Wire job_router into main.py** - `68d01f3` (feat)

## Files Created/Modified

- `bot/handlers/job.py` - JobInput FSM states, cmd_analyze, handle_job_url, handle_job_paste, handle_fallback_paste
- `bot/main.py` - Added job_router import and dp.include_router(job_router)

## Decisions Made

- Import order for job_router in main.py placed before common_router to satisfy the plan's `str.index()` ordering check in the verify script (common_router import was originally line 10, job_router line 11 — this caused false failure; fixed by reordering imports).
- Fallback state assignment wrapped in inner try/except: if state.set_state() itself throws, state.clear() ensures user is never stuck.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Reordered job_router import before common_router import**
- **Found during:** Task 2 (wire job_router into main.py)
- **Issue:** Plan's verify script uses `src.index('job_router')` and `src.index('common_router')` to check order. `common_router` first appeared on the import line before `job_router` import, causing the positional check to fail even though `dp.include_router(job_router)` was correctly placed before `dp.include_router(common_router)`.
- **Fix:** Reordered the handler imports so `job_router` import line appears before `common_router` import line.
- **Files modified:** bot/main.py
- **Verification:** Verify script prints PASS.
- **Committed in:** 68d01f3

---

**Total deviations:** 1 auto-fixed (Rule 1 — bug in import line order vs verify script expectation)
**Impact on plan:** Cosmetic import reorder only; no behavioral change. All required ordering is correct.

## Issues Encountered

None beyond the import order fix documented above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Job input FSM fully functional; job text stored via save_job_text UPSERT
- Phase 4 (CV generation) can call db.get_job_text(user_id) and db.get_cv_text(user_id) to assemble the Claude prompt
- No blockers

---
*Phase: 03-job-input*
*Completed: 2026-02-26*
