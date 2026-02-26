---
phase: 05-review-flow
plan: 02
subsystem: bot
tags: [aiogram, fsm, review-flow, generate, router]

requires:
  - phase: 05-01
    provides: ReviewFlow FSM, review_router, split_cv_into_sections, _send_full_cv_preview, _send_section

provides:
  - generate.py transitions into ReviewFlow.reviewing_section after successful CV rewrite
  - main.py includes review_router before common_router
  - End-to-end pipeline: /generate -> keyword approval -> rewrite -> review -> approve all -> complete

affects:
  - 05-review-flow (completes phase integration)
  - 06-pdf-output (inherits full pipeline)

tech-stack:
  added: []
  patterns:
    - Lazy import inside function body (_send_section_from_review) to avoid circular import between generate.py and review.py
    - Router registration order: review_router before common_router to preserve FSM state-scoped handler priority

key-files:
  created: []
  modified:
    - bot/handlers/generate.py
    - bot/main.py

key-decisions:
  - "review_router registered after generate_router and before common_router to ensure ReviewFlow state-scoped handlers take priority over generic /start"
  - "_send_section_from_review wrapper uses lazy import to avoid circular import cycle between generate and review modules"
  - "BufferedInputFile removed from generate.py imports — no longer used after answer_document call was replaced by review flow"

patterns-established:
  - "Lazy import pattern: import private helpers inside function body when cross-module reference would cause circular dependency"
  - "Router order in main.py: state-scoped routers always registered before common_router"

requirements-completed: [REV-01, REV-02, REV-03, REV-04]

duration: 3min
completed: 2026-02-27
---

# Phase 5 Plan 02: Wire Review Flow into Bot Summary

**generate.py now hands off to ReviewFlow after rewrite, and review_router is registered in main.py — completing the end-to-end pipeline from /generate to CV section review**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-02-27T10:03:18Z
- **Completed:** 2026-02-27T10:06:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- generate.py imports ReviewFlow, split_cv_into_sections, and _send_full_cv_preview from review.py
- _do_rewrite_and_deliver no longer clears state on success path; instead sets up sections dict and transitions to ReviewFlow.reviewing_section
- Full CV preview and first section are sent immediately after score message
- review_router wired in main.py between generate_router and common_router

## Task Commits

1. **Task 1: Modify generate.py to transition into ReviewFlow** - `0473b99` (feat)
2. **Task 2: Wire review_router in main.py** - `6162711` (feat)

## Files Created/Modified
- `bot/handlers/generate.py` - Removed answer_document delivery, added ReviewFlow transition with sections setup and _send_section_from_review helper
- `bot/main.py` - Added review_router import and registration before common_router

## Decisions Made
- Used a lazy import inside `_send_section_from_review` to delegate to review.py's private `_send_section` — avoids circular import while keeping generate.py clean
- Router registration order enforced: generate_router -> review_router -> common_router

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Full end-to-end pipeline is now connected: /generate -> keyword approval -> rewrite -> review sections -> approve all -> Review complete
- Phase 6 (PDF output) can build on top of the approved_sections list stored in FSM state

---
*Phase: 05-review-flow*
*Completed: 2026-02-27*
