---
phase: 04-llm-pipeline
plan: 04
subsystem: bot/handlers
tags: [bugfix, telegram, cv-delivery, aiogram]
dependency_graph:
  requires: []
  provides: [gap-2-fix, gap-3-fix]
  affects: [bot/handlers/generate.py]
tech_stack:
  added: []
  patterns: [BufferedInputFile, answer_document]
key_files:
  modified:
    - bot/handlers/generate.py
decisions:
  - Send rewritten CV as .txt file attachment via BufferedInputFile to bypass Telegram 4096-char message limit
metrics:
  duration: 3 min
  completed: "2026-02-26"
  tasks_completed: 1
  files_modified: 1
---

# Phase 4 Plan 4: CV Delivery Fix (Telegram 4096-char limit) Summary

**One-liner:** Send rewritten CV as a .txt file attachment via BufferedInputFile instead of bare message.answer() to bypass Telegram's 4096-character message limit.

## What Was Built

Fixed a crash in `_do_rewrite_and_deliver` where `message.answer(rewritten)` would raise `TelegramBadRequest` whenever the rewritten CV exceeded 4096 characters.

The fix:
1. Added `BufferedInputFile` to the `aiogram.types` import.
2. Replaced `await message.answer(rewritten)` with `await message.answer_document(BufferedInputFile(rewritten.encode("utf-8"), filename="cv_rewritten.txt"), caption="Your rewritten CV — save this file.")`.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Replace message.answer(rewritten) with file attachment delivery | 07b0cdc | bot/handlers/generate.py |

## Deviations from Plan

None - plan executed exactly as written.

## Decisions Made

- BufferedInputFile with answer_document is the correct aiogram 3 pattern for sending in-memory files; no disk writes required.

## Self-Check: PASSED

- bot/handlers/generate.py modified and verified (ast.parse + assertions all passed)
- Commit 07b0cdc exists in git log
