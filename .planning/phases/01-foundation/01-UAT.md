---
status: complete
phase: 01-foundation
source: [01-01-SUMMARY.md, 01-02-SUMMARY.md]
started: 2026-02-26T20:15:00Z
updated: 2026-02-26T20:15:00Z
---

## Current Test
<!-- OVERWRITE each test - shows where we are -->

[testing complete]

## Tests

### 1. Bot starts without errors
expected: Run `python3 bot/main.py` (with a valid .env). Bot starts with no import errors or exceptions. You should see aiogram's startup log. Ctrl+C stops it cleanly.
result: pass
note: must run as `python3 -m bot.main` from project root, not `python3 bot/main.py`

### 2. Non-whitelisted user is blocked
expected: Send any message to the bot from a Telegram account that has NOT been whitelisted. The bot should respond with "Access denied." and not process the message further.
result: pass

### 3. Admin can whitelist a user at runtime
expected: As the admin (ADMIN_ID), send `/adduser <telegram_id>` to the bot. Bot should confirm the user was added. The newly added user can now message the bot without receiving "Access denied." — no restart required.
result: pass
note: bug fixed — admin was not auto-admitted; middleware now checks user.id == admin_id before DB lookup

### 4. Whitelisted user gets /start response
expected: A whitelisted user sends `/start`. The bot responds with a welcome message.
result: pass

### 5. Admin /stats command works
expected: The admin sends `/stats`. Bot replies with usage statistics (e.g., user count or CV generation count).
result: pass

### 6. FSM state persists across restarts
expected: Stop the bot (`Ctrl+C`) and restart it. The bot still responds normally to whitelisted users — the FSM SQLite storage (fsm.db) survives the restart.
result: pass

## Summary

total: 6
passed: 6
issues: 0
pending: 0
skipped: 0

## Gaps

[none yet]
