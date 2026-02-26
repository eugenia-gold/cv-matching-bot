---
phase: 04-llm-pipeline
plan: 02
subsystem: api
tags: [aiogram, fsm, llm, anthropic, ats-score, telegram-bot]

requires:
  - phase: 04-llm-pipeline/04-01
    provides: extract_keywords_json, rewrite_cv, compute_ats_score, init_llm_client

provides:
  - /generate command handler with CV/job guards
  - LLMPipeline FSM (approving_missing_keywords, generating_rewrite)
  - Keyword approval flow with comma-separated index parsing
  - Fire-and-forget background task dispatch using task-set pattern
  - Before/after ATS score display in final message
  - generate_router wired into main.py

affects: [05-rewrite-delivery, 06-pdf-output]

tech-stack:
  added: []
  patterns:
    - "Fire-and-forget asyncio tasks stored in module-level set to prevent GC"
    - "FSM state guards prevent duplicate pipeline runs"

key-files:
  created:
    - bot/handlers/generate.py
  modified:
    - bot/main.py

key-decisions:
  - "Task-set pattern (_background_tasks set) used to prevent GC of fire-and-forget coroutines"
  - "_do_rewrite_and_deliver extracted as shared function called both from pipeline (no-missing path) and approval handler"
  - "init_llm_client called before db init to fail fast on bad API key"

patterns-established:
  - "Background tasks: _dispatch(coro) adds to _background_tasks set with done_callback discard"
  - "FSM guards: check current state before dispatching new background task"

requirements-completed: [ATS-03, ATS-04]

duration: 3min
completed: 2026-02-26
---

# Phase 4 Plan 02: LLM Pipeline Bot Integration Summary

**Telegram /generate command wired to LLM pipeline with FSM keyword approval, fire-and-forget background dispatch, and before/after ATS score delivery**

## Performance

- **Duration:** 3 min
- **Started:** 2026-02-26T21:50:15Z
- **Completed:** 2026-02-26T21:53:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Created bot/handlers/generate.py with full FSM-driven LLM pipeline flow
- /generate command guards against missing CV/job text; shows "already generating" if pipeline running
- Keyword approval handler parses comma-separated 1-based indices, silently skips out-of-range values
- All errors caught in background tasks with user-facing apology and state clear
- generate_router and init_llm_client wired into main.py at correct positions

## Task Commits

1. **Task 1: Create bot/handlers/generate.py** - `c6f3d06` (feat)
2. **Task 2: Wire generate_router into main.py** - `9495375` (feat)

## Files Created/Modified
- `bot/handlers/generate.py` - LLMPipeline FSM, /generate handler, approval handler, background pipeline/rewrite functions
- `bot/main.py` - Added generate_router include and init_llm_client call at startup

## Decisions Made
- Task-set pattern used for fire-and-forget to prevent asyncio GC of background tasks
- `_do_rewrite_and_deliver` extracted as shared async function (used by both no-missing-keywords path and approval handler)
- `init_llm_client` called immediately after `load_config()` before any db setup to fail fast on bad API key

## Deviations from Plan
None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- /generate pipeline fully functional end-to-end
- Rewritten CV text stored in FSM state (rewritten_cv key) for Phase 5 PDF delivery
- Phase 5 can register handlers on new FSM states after rewrite completes
