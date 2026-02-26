---
phase: 05-review-flow
plan: 01
subsystem: api
tags: [aiogram, fsm, anthropic, cv-review, telegram-bot]

requires:
  - phase: 04-llm-pipeline
    provides: rewrite_cv(), _run_pipeline(), LLMPipeline FSM, generate_router patterns

provides:
  - rewrite_section() in bot/llm.py for per-section LLM revision
  - ReviewFlow StatesGroup with 3 states (reviewing_section, confirming_discard, awaiting_new_instructions)
  - review_router with all review loop handlers
  - split_cv_into_sections() helper with regex detection and fallback

affects: [05-02-plan, phase-06-pdf-generation]

tech-stack:
  added: []
  patterns:
    - "Lazy imports inside function bodies to avoid circular imports between generate.py and review.py"
    - "StateFilter(ReviewFlow) for /discard and /start commands to intercept during any review state"
    - "asyncio.wait_for pattern with 60s timeout for per-section rewrite calls"

key-files:
  created:
    - bot/handlers/review.py
  modified:
    - bot/llm.py

key-decisions:
  - "Lazy import of LLMPipeline, _dispatch, _run_pipeline inside handle_new_instructions to avoid circular import at module level"
  - "split_cv_into_sections falls back to full text as summary when fewer than 2 headers found — preserves UX over strict parsing"
  - "handle_section_review checks 'resume' before APPROVE_WORDS to allow explicit resume command"
  - "SECTION_REWRITE_SYSTEM instructs model not to include a section header in output — consistent with later reassembly"

patterns-established:
  - "Lazy imports inside handler function bodies for cross-module FSM references"
  - "Normalized text (.strip().lower()) before all branch checks in message handlers"

requirements-completed: [REV-01, REV-02, REV-03, REV-04]

duration: 8min
completed: 2026-02-27
---

# Phase 5 Plan 01: Review Flow Core Summary

**Per-section CV review loop with aiogram FSM: rewrite_section() LLM helper, ReviewFlow 3-state machine, discard/resume/new-instructions handlers, and regex-based section splitter with graceful fallback**

## Performance

- **Duration:** ~8 min
- **Started:** 2026-02-27T00:00:00Z
- **Completed:** 2026-02-27T00:08:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Added `rewrite_section()` to `bot/llm.py` following established asyncio.wait_for pattern with SECTION_REWRITE_SYSTEM prompt
- Created `bot/handlers/review.py` with ReviewFlow (3 FSM states), review_router, and all 7+ handlers
- Implemented `split_cv_into_sections()` with regex detection of 4 standard CV section headers and fallback
- All handlers wired: section approval loop, discard confirm, new instructions re-pipeline, mid-review /start detection

## Task Commits

1. **Task 1: Add rewrite_section() to bot/llm.py** - `79544a0` (feat)
2. **Task 2: Create bot/handlers/review.py with complete ReviewFlow** - `10baabc` (feat)

## Files Created/Modified

- `bot/llm.py` - Added SECTION_REWRITE_SYSTEM constant and rewrite_section() async function
- `bot/handlers/review.py` - Complete ReviewFlow module: StatesGroup, router, all handlers, split_cv_into_sections()

## Decisions Made

- Lazy imports inside `handle_new_instructions` and `_run_pipeline_with_instructions` to avoid module-level circular import between review.py and generate.py
- `split_cv_into_sections` uses graceful fallback (full text as summary) when fewer than 2 section headers are found
- `handle_section_review` checks for "resume" text before APPROVE_WORDS to allow explicit mid-session resume
- SECTION_REWRITE_SYSTEM explicitly forbids output of section headers — output body content only, consistent with later document reassembly in Phase 6

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- `review_router` ready to be registered in `bot/main.py` (Plan 02)
- `ReviewFlow` and `review_router` exported and importable
- `split_cv_into_sections()` available for use when entering review flow after Phase 4 delivers rewritten_cv
- TODO in `_finish_review`: trigger Phase 6 PDF generation (stub comment in place)

---
*Phase: 05-review-flow*
*Completed: 2026-02-27*
