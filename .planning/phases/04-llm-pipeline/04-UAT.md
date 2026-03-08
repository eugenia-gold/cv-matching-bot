---
status: diagnosed
phase: 04-llm-pipeline
source: 04-01-SUMMARY.md, 04-02-SUMMARY.md
started: 2026-02-26T22:00:00Z
updated: 2026-02-26T22:30:00Z
---

## Current Test
<!-- OVERWRITE each test - shows where we are -->

[testing complete]

## Tests

### 1. Guard - No CV uploaded
expected: Send /generate without having uploaded a CV. Bot should reply with a message indicating you need to upload a CV first (not silently fail or crash).
result: issue
reported: "i pasted /generate into bot. he did not respond"
severity: major

### 2. Guard - No job text set
expected: With a CV uploaded but no job description set, send /generate. Bot should reply asking you to set a job description first.
result: pass

### 3. Keyword extraction and approval flow
expected: With both CV and job text set, send /generate. Bot extracts keywords from the job description and shows a numbered list asking which ones to add/keep. You can reply with comma-separated numbers (e.g. "1,3,5") to approve specific keywords, or proceed.
result: issue
reported: "TelegramBadRequest: message is too long — rewrite completes but delivery fails because Telegram has a 4096 char limit"
severity: major

### 4. Already generating guard
expected: If you trigger /generate while a generation is already in progress, bot should respond with a message like "already generating" instead of starting a second pipeline run.
result: pass

### 5. Before/after ATS score display
expected: After the rewrite completes, the bot shows both the original ATS score and the new ATS score in the final message (e.g. "ATS score: 45% → 78%"), so you can see the improvement.
result: pass

### 6. Rewritten CV delivered
expected: After approving keywords (or skipping), the bot sends the rewritten CV text as a message (or file). The content is a rewritten version of your CV tailored to the job description.
result: issue
reported: "same TelegramBadRequest: message is too long — rewritten CV exceeds 4096 char Telegram limit, never delivered"
severity: major

## Summary

total: 6
passed: 3
issues: 3
pending: 0
skipped: 0

## Gaps

- truth: "Bot replies with 'upload a CV first' message when /generate sent without CV"
  status: failed
  reason: "User reported: i pasted /generate into bot. he did not respond"
  severity: major
  test: 1
  root_cause: "Bot was not running at test time — startup crashed with KeyError: ANTHROPIC_API_KEY before polling began. Guard code at generate.py:130-132 is correctly implemented. Root cause is config.py:22 using os.environ[] (hard crash) instead of os.environ.get() with a fallback or .env loading. No actual bug in guard logic."
  artifacts:
    - path: "bot/config.py"
      issue: "Line 22: anthropic_api_key=os.environ['ANTHROPIC_API_KEY'] raises KeyError if env var not set, crashing startup"
  missing:
    - "Document ANTHROPIC_API_KEY requirement in README or .env.example"
  debug_session: ""

- truth: "Rewritten CV is delivered to user after generation completes"
  status: failed
  reason: "User reported: TelegramBadRequest: message is too long — rewrite completes but delivery fails because Telegram has a 4096 char limit"
  severity: major
  test: 3
  root_cause: "generate.py:56 calls message.answer(rewritten) with no length check. Telegram enforces a 4096-character limit per message. A full rewritten CV easily exceeds this. Fix: chunk text into <=4096-char segments and send sequentially, or send as a .txt file attachment."
  artifacts:
    - path: "bot/handlers/generate.py"
      issue: "Line 56: message.answer(rewritten) — no chunking or length guard before sending"
  missing:
    - "Split rewritten text into chunks of <=4096 chars and send each, OR send as InputFile text attachment"
  debug_session: ""
