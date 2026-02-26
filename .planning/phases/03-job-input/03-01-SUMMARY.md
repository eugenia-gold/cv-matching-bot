---
phase: 03-job-input
plan: 01
subsystem: database, scraping
tags: [playwright, playwright-stealth, beautifulsoup4, lxml, aiosqlite, sqlite]

requires:
  - phase: 02-cv-management
    provides: Database class and user_cvs table pattern used as template

provides:
  - user_jobs SQLite table with UPSERT via save_job_text()
  - get_job_text() retrieval method on Database class
  - bot/scraper.py with scrape_job_url() async function
  - Content-based failure detection for blocked/empty pages

affects: [03-job-input handlers, 04-cv-generation, any phase reading job text from DB]

tech-stack:
  added: [playwright>=1.40.0, playwright-stealth==2.0.2, beautifulsoup4>=4.12.0, lxml>=4.9.0]
  patterns: [UPSERT mirroring save_cv_text, semaphore-capped browser launches, content-inspection failure detection]

key-files:
  created: [bot/scraper.py]
  modified: [bot/database.py, requirements.txt]

key-decisions:
  - "playwright-stealth==2.0.2 pinned (stealth API changes frequently)"
  - "Semaphore(2) caps concurrent Playwright browser instances to limit RAM"
  - "domcontentloaded wait strategy chosen over networkidle to avoid SPA timeouts"
  - "Content-based block detection (BLOCK_INDICATORS list) rather than HTTP status codes"
  - "user_jobs mirrors user_cvs schema: one row per user, UPSERT on save"

patterns-established:
  - "DB UPSERT: INSERT ... ON CONFLICT(user_id) DO UPDATE SET ... (mirrors save_cv_text)"
  - "Scraper returns None on any failure path (blocked, empty, exception)"

requirements-completed: [JOB-02, JOB-03]

duration: 5min
completed: 2026-02-26
---

# Phase 3 Plan 01: Scraper and Job Storage Foundation Summary

**Async Playwright stealth scraper with content-based block detection, plus user_jobs SQLite table with UPSERT save/get methods mirroring the CV storage pattern**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-02-26T21:00:00Z
- **Completed:** 2026-02-26T21:05:00Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- Added user_jobs table to init_db() alongside user_cvs with same FK/UPSERT design
- Implemented save_job_text() and get_job_text() on Database class
- Created bot/scraper.py with scrape_job_url() using Playwright stealth, 2-slot semaphore, and domcontentloaded strategy
- _extract_job_text() returns None for login walls, CAPTCHAs, and short/empty pages

## Task Commits

Each task was committed atomically:

1. **Task 1: Add user_jobs table and save/get methods to Database** - `ad6ab1f` (feat)
2. **Task 2: Create bot/scraper.py with Playwright stealth scraping** - `04cc86e` (feat)

## Files Created/Modified
- `bot/database.py` - Added user_jobs CREATE TABLE and save_job_text()/get_job_text() methods
- `bot/scraper.py` - New file: async Playwright scraper with stealth, semaphore, block detection
- `requirements.txt` - Added playwright, playwright-stealth, beautifulsoup4, lxml

## Decisions Made
- playwright-stealth pinned to 2.0.2 per plan (stealth config is volatile across versions)
- Semaphore(2) chosen to balance concurrency against RAM on single VPS
- domcontentloaded + 2s wait chosen over networkidle to handle SPAs that never fire networkidle
- BLOCK_INDICATORS covers login walls and CAPTCHAs — returning None allows handler to fall back to paste mode

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- The plan's automated verification script used incomplete playwright mocks (missing async_playwright attribute on playwright.async_api). Fixed the mock in-session to correctly verify _extract_job_text logic. No changes to scraper.py required.

## User Setup Required
- `playwright install chromium` must be run on the deployment server after `pip install playwright`. The binary is not included in the pip package.

## Next Phase Readiness
- save_job_text() and get_job_text() are ready for job input handlers in Phase 3 plans 02-03
- scrape_job_url() is ready for URL handler integration
- playwright install chromium step needed before scraping works in production

---
*Phase: 03-job-input*
*Completed: 2026-02-26*
