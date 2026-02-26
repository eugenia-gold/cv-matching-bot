# Phase 3: Job Input - Research

**Researched:** 2026-02-26
**Domain:** Web scraping with Playwright + aiogram 3 FSM job description ingestion
**Confidence:** HIGH

## Summary

Phase 3 enables two job description input paths: paste raw text (JOB-01) and send a URL for auto-scraping (JOB-02), with graceful fallback when scraping fails (JOB-03). The project decision is already locked: Playwright + stealth is best-effort; paste fallback is the primary path. This means JOB-03 (fallback) is architecturally first-class, not an afterthought.

The technical challenge splits cleanly into two concerns. First, routing: aiogram 3 FSM state + magic filter `F.text.regexp(r'https?://\S+')` distinguishes URL messages from plain text messages, so the bot can dispatch to the right handler without asking the user to declare their intent. Second, scraping reliability: `playwright-stealth` 2.0.2 patches the obvious automation signals and is async-compatible, but anti-bot blocks on LinkedIn/Glassdoor change frequently. Failure detection is done by checking page content post-load (empty body, login wall text, CAPTCHA indicators) rather than relying on HTTP status codes, since Playwright with headless Chromium often receives 200 OK even on block pages.

The database needs one new table: `user_jobs` (per-user job description text, analogous to `user_cvs`). The scraping runs as a background async task inside the handler — the bot sends an acknowledgement immediately, then delivers the result when scraping finishes or falls back.

**Primary recommendation:** Use `playwright-stealth` 2.0.2 for URL scraping, `F.text.regexp` for URL detection in aiogram 3, store job text in a new `user_jobs` table mirroring `user_cvs`, and implement failure detection by content inspection (not HTTP status).

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| JOB-01 | User can paste job description text directly into chat | aiogram 3 FSM state + plain text handler; store in `user_jobs` table |
| JOB-02 | User can send a job URL; bot attempts to auto-scrape the job description | `F.text.regexp(r'https?://\S+')` routes to scraper; `playwright-stealth` 2.0.2 does async headless fetch; extracted text stored in `user_jobs` |
| JOB-03 | If scraping fails, bot detects and asks user to paste manually | Content inspection (empty body / login wall / CAPTCHA strings) triggers fallback FSM state asking for paste |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| playwright | 1.x (latest) | Headless Chromium browser for JS-rendered pages | Only mature async headless browser for Python; required for dynamic job boards |
| playwright-stealth | 2.0.2 | Patches automation signals (navigator.webdriver, etc.) | Direct port of puppeteer-extra-plugin-stealth; async-compatible; actively maintained (released 2026-02-13) |
| aiogram 3.25.0 | (already installed) | FSM states for multi-step job input flow | Already in stack; FSM handles URL vs paste routing and fallback state |
| aiosqlite (already installed) | (already installed) | Async SQLite for `user_jobs` table | Already in stack; mirrors `user_cvs` pattern |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| beautifulsoup4 | 4.x | Parse scraped HTML to extract main job description text | After Playwright fetches page HTML; strips nav/footer/ads |
| lxml | 4.x | Fast HTML parser backend for BeautifulSoup | Required by bs4 for reliable HTML parsing |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| playwright-stealth | Patchright | Patchright patches at binary level (more effective) but heavier install; overkill for best-effort scraping |
| playwright-stealth | httpx + cloudscraper | Only works for server-rendered pages; LinkedIn/Glassdoor require JS execution |
| beautifulsoup4 | trafilatura | trafilatura is better for article extraction but adds dependency; bs4 is sufficient for job description divs |

**Installation:**
```bash
pip install playwright playwright-stealth beautifulsoup4 lxml
playwright install chromium
```

## Architecture Patterns

### Recommended Project Structure
```
bot/
├── handlers/
│   ├── job.py          # URL handler + paste handler + fallback handler
├── scraper.py          # scrape_job_url(url) -> str | None
├── database.py         # + save_job_text(), get_job_text() (extend existing)
```

### Pattern 1: URL vs Paste Routing with aiogram 3 Magic Filters

**What:** Use `F.text.regexp(r'https?://\S+')` to route URL messages to the scraper handler; let plain text fall through to the paste handler. Both handlers share a common FSM state `JobInput.waiting_for_job`.

**When to use:** Whenever the bot is waiting for job input (state = `JobInput.waiting_for_job`). A cancel command exits the state.

**Example:**
```python
# Source: https://docs.aiogram.dev/en/latest/dispatcher/filters/magic_filters.html
from aiogram import F, Router
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

job_router = Router()

class JobInput(StatesGroup):
    waiting_for_job = State()
    waiting_for_paste_fallback = State()

# Triggered by /analyze command (or similar) - enters waiting state
@job_router.message(Command("analyze"))
async def cmd_analyze(message: Message, state: FSMContext) -> None:
    await state.set_state(JobInput.waiting_for_job)
    await message.answer(
        "Send the job URL or paste the job description text."
    )

# URL detected - route to scraper
@job_router.message(JobInput.waiting_for_job, F.text.regexp(r'https?://\S+'))
async def handle_job_url(message: Message, state: FSMContext) -> None:
    ...

# Plain text - treat as pasted job description
@job_router.message(JobInput.waiting_for_job, F.text)
async def handle_job_paste(message: Message, state: FSMContext) -> None:
    ...
```

### Pattern 2: Async Playwright Scraping with Stealth

**What:** Launch a short-lived Playwright browser context per scrape request. Apply stealth. Navigate, wait for network idle, extract page text. Close context.

**When to use:** Only when a URL is detected (JOB-02 path).

**Example:**
```python
# Source: https://pypi.org/project/playwright-stealth/ (version 2.0.2)
from playwright.async_api import async_playwright
from playwright_stealth import Stealth

async def scrape_job_url(url: str) -> str | None:
    async with Stealth().use_async(async_playwright()) as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/121.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="networkidle", timeout=20_000)
            html = await page.content()
        except Exception:
            return None
        finally:
            await browser.close()
    return _extract_text(html)  # BeautifulSoup post-processing
```

### Pattern 3: Failure Detection by Content Inspection

**What:** After getting page HTML, check for known block indicators before treating result as success.

**When to use:** After every scrape attempt — do not rely on HTTP status code.

**Example:**
```python
from bs4 import BeautifulSoup

BLOCK_INDICATORS = [
    "sign in to view",
    "create an account",
    "log in to continue",
    "access denied",
    "captcha",
    "verify you are human",
    "enable javascript",
    "please enable cookies",
]

def _extract_text(html: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    body_text = soup.get_text(separator=" ", strip=True).lower()

    # Failure: block/login wall
    if any(indicator in body_text for indicator in BLOCK_INDICATORS):
        return None

    # Failure: essentially empty page
    if len(body_text.strip()) < 200:
        return None

    # Return cleaned text (strip boilerplate nav/footer)
    main = soup.find("main") or soup.find("article") or soup.find("body")
    if not main:
        return None
    return main.get_text(separator="\n", strip=True)
```

### Pattern 4: Database Extension (mirroring user_cvs)

**What:** Add `user_jobs` table and `save_job_text` / `get_job_text` methods to the existing `Database` class.

```python
# In init_db() - add alongside user_cvs table creation
await db.execute("""
    CREATE TABLE IF NOT EXISTS user_jobs (
        user_id     INTEGER PRIMARY KEY REFERENCES users(user_id),
        job_text    TEXT    NOT NULL,
        job_url     TEXT,
        saved_at    TEXT    DEFAULT (datetime('now'))
    )
""")
```

### Anti-Patterns to Avoid

- **Using HTTP status code to detect blocks:** Playwright receives 200 OK from Cloudflare/LinkedIn challenge pages. Always inspect content.
- **Launching a persistent browser process:** Creates resource leaks in a single-process async bot. Launch and close per request.
- **Blocking the event loop with synchronous playwright:** Always use `async_playwright` in an aiogram 3 async context.
- **Storing raw HTML in the database:** Store extracted plain text only; HTML is large and irrelevant downstream.
- **Routing by asking the user "did you send URL or text?":** Use `F.text.regexp` to detect URLs automatically — simpler UX.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Anti-bot evasion | Custom User-Agent rotation, JS injection | playwright-stealth 2.0.2 | Covers 10+ evasion vectors (webdriver flag, plugins, languages, etc.) |
| HTML to clean text | Custom regex strippers | BeautifulSoup + `get_text()` | Handles malformed HTML, nested tags, encoding edge cases |
| URL detection in messages | Custom `startswith("http")` check | `F.text.regexp(r'https?://\S+')` | Handles `http://` and `https://`, composes with FSM state filters cleanly |
| FSM state persistence | Custom dict / Redis client | aiogram-fsm-sqlitestorage (already installed) | State survives bot restarts automatically |

**Key insight:** The Playwright stealth layer covers the most common detection bypass work. What it cannot cover (LinkedIn requiring login, Glassdoor behind sign-in) is correctly handled by the fallback path — don't try to solve those cases with more scraping complexity.

## Common Pitfalls

### Pitfall 1: Playwright `networkidle` Timeout on Heavy SPAs
**What goes wrong:** Some job boards (Workday, Greenhouse) load content via infinite network calls. `wait_until="networkidle"` times out at 30 seconds.
**Why it happens:** `networkidle` waits for zero network requests for 500ms — SPAs that poll never reach this.
**How to avoid:** Use `wait_until="domcontentloaded"` with a fixed `asyncio.sleep(2)` pause, or use `page.wait_for_selector("body", timeout=10_000)`.
**Warning signs:** Timeout errors on known-good URLs during testing.

### Pitfall 2: Chromium Not Installed on Deploy
**What goes wrong:** `playwright install chromium` must be run on the server separately from `pip install playwright`.
**Why it happens:** Playwright browsers are not bundled in the pip package.
**How to avoid:** Add `playwright install chromium` to deployment script / Dockerfile.
**Warning signs:** `BrowserType.launch: Executable doesn't exist` error at runtime.

### Pitfall 3: FSM State Left Dirty on Scrape Error
**What goes wrong:** If the scraper throws an unhandled exception, the user is stuck in `waiting_for_job` state forever.
**Why it happens:** FSM state is not auto-cleared on exceptions.
**How to avoid:** Wrap scraper call in try/except; always either complete the state transition or clear state and send an error message.

### Pitfall 4: aiogram Handler Order — URL Filter Must Come Before Plain Text Filter
**What goes wrong:** If `F.text` handler is registered before `F.text.regexp(r'https?://\S+')`, URLs are caught as plain text.
**Why it happens:** aiogram 3 routes to the first matching handler.
**How to avoid:** Register the URL handler (`F.text.regexp`) before the plain text handler (`F.text`) in the router.

### Pitfall 5: LinkedIn/Glassdoor Always Behind Login Wall
**What goes wrong:** Even with stealth, LinkedIn job postings redirect to login for unauthenticated users.
**Why it happens:** These sites serve full content only to logged-in users.
**How to avoid:** This is expected and correct — failure detection catches it and triggers JOB-03 paste fallback. Do not attempt to log in.

## Code Examples

### Complete Job Handler Module Skeleton

```python
# bot/handlers/job.py
import asyncio
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from bot.database import Database
from bot.scraper import scrape_job_url

job_router = Router()

class JobInput(StatesGroup):
    waiting_for_job = State()
    waiting_for_paste_fallback = State()

@job_router.message(Command("analyze"))
async def cmd_analyze(message: Message, state: FSMContext) -> None:
    await state.set_state(JobInput.waiting_for_job)
    await message.answer("Send the job posting URL or paste the job description text.")

# URL path (JOB-02) — must be registered BEFORE plain text handler
@job_router.message(JobInput.waiting_for_job, F.text.regexp(r'https?://\S+'))
async def handle_job_url(message: Message, state: FSMContext, db: Database) -> None:
    url = message.text.strip()
    await message.answer("Fetching job description, please wait...")
    try:
        job_text = await asyncio.wait_for(scrape_job_url(url), timeout=25.0)
    except asyncio.TimeoutError:
        job_text = None

    if job_text:
        await db.save_job_text(message.from_user.id, job_text, job_url=url)
        await state.clear()
        await message.answer(f"Job description captured ({len(job_text)} chars). Ready for analysis.")
    else:
        # JOB-03: fallback
        await state.set_state(JobInput.waiting_for_paste_fallback)
        await message.answer(
            "Could not scrape that URL (anti-bot protection or login required).\n"
            "Please paste the job description text directly."
        )

# Paste path (JOB-01) — plain text while in waiting_for_job
@job_router.message(JobInput.waiting_for_job, F.text)
async def handle_job_paste(message: Message, state: FSMContext, db: Database) -> None:
    job_text = message.text.strip()
    if len(job_text) < 50:
        await message.answer("That looks too short for a job description. Please paste the full text.")
        return
    await db.save_job_text(message.from_user.id, job_text)
    await state.clear()
    await message.answer(f"Job description saved ({len(job_text)} chars). Ready for analysis.")

# Fallback paste path (JOB-03) — after scraping failed
@job_router.message(JobInput.waiting_for_paste_fallback, F.text)
async def handle_fallback_paste(message: Message, state: FSMContext, db: Database) -> None:
    job_text = message.text.strip()
    if len(job_text) < 50:
        await message.answer("That looks too short. Please paste the full job description.")
        return
    await db.save_job_text(message.from_user.id, job_text)
    await state.clear()
    await message.answer(f"Job description saved ({len(job_text)} chars). Ready for analysis.")
```

### Scraper Module Skeleton

```python
# bot/scraper.py
# Source: https://pypi.org/project/playwright-stealth/ (v2.0.2)
from playwright.async_api import async_playwright
from playwright_stealth import Stealth
from bs4 import BeautifulSoup

BLOCK_INDICATORS = [
    "sign in", "log in", "create an account", "captcha",
    "verify you are human", "access denied", "enable javascript",
    "please enable cookies",
]

async def scrape_job_url(url: str) -> str | None:
    try:
        async with Stealth().use_async(async_playwright()) as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/121.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=15_000)
                await page.wait_for_timeout(2000)
                html = await page.content()
            finally:
                await browser.close()
    except Exception:
        return None

    return _extract_job_text(html)


def _extract_job_text(html: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    body_text = soup.get_text(separator=" ", strip=True).lower()

    if any(ind in body_text for ind in BLOCK_INDICATORS):
        return None
    if len(body_text.strip()) < 200:
        return None

    main = soup.find("main") or soup.find("article") or soup.find("body")
    if not main:
        return None
    text = main.get_text(separator="\n", strip=True)
    return text if len(text) >= 200 else None
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| playwright-stealth 1.x (sync-first) | playwright-stealth 2.0.2 (async context manager) | Feb 2026 | Breaking API change; use `Stealth().use_async()` not `stealth_async()` |
| Selenium + undetected-chromedriver | Playwright + playwright-stealth | 2023-2024 | Playwright is now the standard; better async support, faster |
| requests + cloudscraper | Playwright for JS-heavy sites | 2022+ | Most job boards require JS execution for content load |

**Deprecated/outdated:**
- `stealth_async(page)` call style from playwright-stealth 1.x: replaced by `Stealth().use_async(async_playwright())` context manager in 2.0.0.

## Open Questions

1. **Playwright memory footprint in a single-process aiogram bot**
   - What we know: Launching a new Chromium browser per request uses ~100-200 MB RAM temporarily.
   - What's unclear: Whether this causes problems if two users trigger scraping simultaneously.
   - Recommendation: Implement a simple asyncio.Semaphore(2) to cap concurrent browser launches. Acceptable for a private whitelist bot.

2. **Which job board URLs will realistically be used**
   - What we know: LinkedIn and Glassdoor require login. Indeed, Hh.ru, and direct company ATS pages (Greenhouse, Lever, Workday) generally scrape without login.
   - What's unclear: Whether the bot's primary users target mostly login-walled sites.
   - Recommendation: Treat all URLs as best-effort. The fallback is the guaranteed path. No need to special-case per-domain.

## Sources

### Primary (HIGH confidence)
- https://pypi.org/project/playwright-stealth/ — version 2.0.2, async API, install command (verified 2026-02-26)
- https://docs.aiogram.dev/en/latest/dispatcher/filters/magic_filters.html — `F.text.regexp()` filter pattern
- https://docs.aiogram.dev/en/latest/dispatcher/finite_state_machine/index.html — FSM state pattern, `state.set_state()`, `state.clear()`

### Secondary (MEDIUM confidence)
- https://www.zenrows.com/blog/playwright-stealth — async stealth usage patterns, failure detection discussion
- https://scrapingant.com/blog/web-scraping-playwright-python-part-4 — anti-bot block detection patterns

### Tertiary (LOW confidence)
- Multiple WebSearch results on LinkedIn/Glassdoor login wall behavior — consistent across sources but not from official documentation

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — playwright-stealth 2.0.2 verified on PyPI; aiogram docs verified; beautifulsoup4 is ecosystem standard
- Architecture: HIGH — patterns derived directly from official aiogram 3 docs and playwright-stealth PyPI page
- Pitfalls: MEDIUM — handler order and Chromium install pitfalls are documented; LinkedIn/Glassdoor login wall is LOW (WebSearch consensus, not official)

**Research date:** 2026-02-26
**Valid until:** 2026-03-28 (playwright-stealth is actively updated; verify version before implementing)
