---
status: resolved
phase: 05-review-flow
source: 05-01-SUMMARY.md, 05-02-SUMMARY.md
started: 2026-02-27T10:10:00Z
updated: 2026-02-27T12:00:00Z
---

## Current Test
<!-- OVERWRITE each test - shows where we are -->

[testing complete]

## Tests

### 1. Full CV Preview Sent Before Section Review
expected: After the bot rewrites the CV (via /generate → keyword approval → rewrite), it sends the complete rewritten CV as a text message before starting the section-by-section review. The message contains the full CV content, not just a section.
result: pass

### 2. Section Review Prompt — One Section at a Time
expected: After the full CV preview, the bot presents the first CV section (e.g., Summary or Professional Experience) with a prompt to approve or provide feedback. Only one section is shown at a time.
result: pass

### 3. Approve Section and Advance to Next
expected: Typing "approve", "ok", "yes", or similar advances to the next section. The bot confirms the section was approved and immediately presents the next one.
result: issue
reported: "No, nothing happens here's what error I get ERROR:aiogram.event:Cause exception while process update id=570773122 by bot id=8700835829 TelegramBadRequest: Telegram server says - Bad Request: message is too long — crash in _approve_current_section → _send_section → message.answer() at review.py:112"
severity: blocker

### 4. Free-text Feedback Triggers Section Rewrite
expected: Typing a feedback message (e.g., "make it shorter" or "emphasize leadership experience") causes the bot to revise only that section using the LLM and send the revised version for re-approval.
result: pass

### 5. Approve All 4 Sections → Review Complete
expected: After approving all 4 sections one by one, the bot announces "Review complete" (or similar) and the conversation ends the review flow.
result: skipped
reason: blocked by Test 3 issue — approve crashes with message too long

### 6. /discard During Review — Confirmation Prompt
expected: Typing /discard at any point during the review (any section) shows a confirmation prompt asking whether to discard the current draft.
result: pass

### 7. Discard Confirmed → Collect New Instructions
expected: Confirming discard causes the bot to ask for new instructions (e.g., "What would you like to change?") and then re-enter the full pipeline with those instructions.
result: pass

### 8. /start During Review — Progress Summary
expected: Typing /start while in the middle of section review shows a progress summary (e.g., "You're reviewing section 2/4") and offers to Resume or Discard.
result: pass

### 9. Bot Restart Preserves Review Progress (FSM Persistence)
expected: If the bot process is restarted mid-review, resuming the conversation shows the current review state — the bot picks up from where it left off (same section, same approved sections list).
result: pass

### 10. End-to-End Flow: /generate → Review → Complete
expected: The full flow works without errors: /generate → upload CV and job description → keyword approval → rewrite → full CV preview → section review (4 sections) → approve all → "Review complete".
result: issue
reported: "I get message to long after reviewing first section. I want messages to be split into multiple if they are exceeding telegram limit"
severity: blocker

## Summary

total: 10
passed: 7
issues: 2
pending: 0
skipped: 1
skipped: 0

## Gaps

- truth: "Typing approve/ok/yes advances to the next section without errors"
  status: resolved
  reason: "User reported: TelegramBadRequest: message is too long — crash in _approve_current_section → _send_section → message.answer() at review.py:112"
  severity: blocker
  test: 3
  root_cause: "_send_section at review.py:112-116 sends section_text with no length guard; LLM-generated section text can exceed Telegram's 4096 char limit"
  artifacts:
    - path: "bot/handlers/review.py"
      issue: "_send_section builds f-string with unbounded section_text and calls message.answer() without chunking"
  missing:
    - "send_long_message() utility that splits text on newline boundaries into ≤4096 char chunks"
    - "_send_section must split: header message, chunked body via send_long_message, footer prompt as final message"
  debug_session: ""

- truth: "End-to-end flow completes without errors including section review transitions"
  status: resolved
  reason: "User reported: message too long after reviewing first section — wants messages split into multiple if exceeding Telegram 4096 char limit"
  severity: blocker
  test: 10
  root_cause: "Same as Test 3 — _send_section has no length guard; same fix resolves both gaps"
  artifacts:
    - path: "bot/handlers/review.py"
      issue: "_send_section unbounded message.answer() call"
  missing:
    - "Same fix as Test 3 gap"
  debug_session: ""
