---
status: complete
phase: 03-job-input
source: 03-01-SUMMARY.md, 03-02-SUMMARY.md
started: 2026-02-26T22:00:00Z
updated: 2026-02-26T22:00:00Z
---

## Current Test
<!-- OVERWRITE each test - shows where we are -->

[testing complete]

## Tests

### 1. /analyze command starts job input
expected: Send /analyze to the bot. Bot replies asking you to send a job posting URL or paste the job text.
result: pass

### 2. URL scraping path
expected: Send a real job posting URL (e.g. a LinkedIn or Indeed job listing). Bot replies confirming it scraped the job text and saved it. The process completes within ~25 seconds.
result: pass

### 3. Scrape failure fallback to paste
expected: Send a URL that cannot be scraped (e.g. a login-protected or CAPTCHA-blocked page). Bot detects failure and asks you to paste the job description text manually instead.
result: pass

### 4. Paste job text (manual input)
expected: When bot prompts for paste, send at least 50 characters of job description text. Bot confirms the job text was saved successfully.
result: pass

### 5. Short paste rejected
expected: When bot prompts for paste, send fewer than 50 characters (e.g. "Software Engineer"). Bot rejects the input with a message asking for more detail, keeping the conversation active (not resetting state).
result: pass

## Summary

total: 5
passed: 5
issues: 0
pending: 0
skipped: 0

## Gaps

[none yet]
