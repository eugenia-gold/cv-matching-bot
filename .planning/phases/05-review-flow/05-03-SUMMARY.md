---
phase: 05-review-flow
plan: "03"
subsystem: review-flow
tags: [telegram, message-splitting, bug-fix]
dependency_graph:
  requires: [05-01, 05-02]
  provides: [send_long_message utility, safe section delivery]
  affects: [review flow, section transitions]
tech_stack:
  added: []
  patterns: [chunk-on-newline, hard-slice fallback]
key_files:
  modified:
    - bot/handlers/review.py
decisions:
  - send_long_message splits on newline boundaries and hard-slices any single line exceeding 4096 chars
  - _send_section sends header, body (via send_long_message), and footer as three separate messages
metrics:
  duration: 3
  completed: "2026-02-27"
  tasks: 1
  files: 1
---

# Phase 05 Plan 03: Fix Telegram Message-Too-Long Crash Summary

**One-liner:** `send_long_message()` splits LLM output on newline boundaries so `_send_section` never exceeds Telegram's 4096-char limit.

## What Was Built

Added `send_long_message(message, text, **kwargs)` — an async helper in `bot/handlers/review.py` that:
- Iterates over lines, accumulating into chunks up to 4096 chars
- Flushes a chunk before it would overflow
- Hard-slices any single line that itself exceeds 4096 chars

Updated `_send_section` to replace the single unbounded `message.answer(f"... {section_text} ...")` call with three steps:
1. Send header: `Section N/4: Label`
2. Send body via `send_long_message(message, section_text)`
3. Send footer prompt with Markdown parse_mode

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add send_long_message utility and fix _send_section | 6147707 | bot/handlers/review.py |

## Decisions Made

- Newline-boundary splitting preserves paragraph structure in section text
- Hard-slice fallback ensures the function never hangs on a pathological single-line LLM output
- Footer is sent as its own message with `parse_mode="Markdown"` so bold formatting works independently of section body length

## Deviations from Plan

None - plan executed exactly as written.

## Self-Check: PASSED

- `bot/handlers/review.py` exists and compiled: FOUND
- `send_long_message` defined and called: FOUND (definition + 2 call sites)
- Old unbounded f-string pattern removed from `_send_section`: CONFIRMED
- Commit 6147707: FOUND
