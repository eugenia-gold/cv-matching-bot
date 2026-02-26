# Stack Research

**Domain:** Telegram Bot — LLM-powered CV/ATS optimizer with PDF processing and web scraping
**Researched:** 2026-02-26
**Confidence:** MEDIUM-HIGH (core stack HIGH, scraping MEDIUM due to anti-bot variability)

---

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.12 | Runtime | LTS, supported by all libraries below; 3.12 is stable and widely available on VPS/hosting |
| aiogram | 3.25.0 | Telegram Bot framework | Modern async framework, built-in FSM for conversation flows, active maintenance (released Feb 2026), Python 3.10+ only |
| anthropic (SDK) | latest | LLM API client | Claude Haiku 4.5 ($1/$5 per M tokens) is cheapest capable model; Claude excels at text rewriting; 200K context fits large CVs |
| PyMuPDF (fitz) | 1.27.1 | PDF text extraction | Fastest extractor in benchmarks, best structure preservation, markdown output via pymupdf4llm; released Feb 2026 |
| WeasyPrint | 68.1 | PDF generation from HTML | Easier to build ATS-clean templates using HTML/CSS than low-level ReportLab; active (released Feb 2026) |
| Playwright (async) | 1.58.0 | Web scraping | Only option that reliably handles JS-rendered job boards (LinkedIn, Glassdoor); async API fits aiogram event loop |
| playwright-stealth | 2.0.2 | Anti-bot evasion | Patches headless browser signals; required for Glassdoor (JS + bot detection) |
| SQLite (stdlib) | built-in | Per-user state persistence | Zero-dependency, ships with Python; sufficient for whitelist of <20 users with one CV each |
| aiofiles | latest | Async file I/O | Non-blocking file reads for CV PDFs inside async bot handlers |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pymupdf4llm | latest | Convert PDF to LLM-ready markdown | Use for CV ingestion — produces cleaner text than raw fitz extraction |
| httpx | latest | Async HTTP client | For simple job pages that don't need JS rendering (plain HTML job postings) |
| beautifulsoup4 | 4.x | HTML parsing | Pair with httpx for non-JS pages; much lighter than Playwright for simple cases |
| python-dotenv | latest | Environment variable management | Load TELEGRAM_TOKEN, ANTHROPIC_API_KEY without hardcoding |
| jinja2 | latest | HTML template engine | Render CV HTML template before WeasyPrint PDF generation |
| tenacity | latest | Retry logic | Wrap LLM and scraping calls with exponential backoff |
| loguru | latest | Structured logging | Simpler than stdlib logging; easy to add file rotation for VPS deployment |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| uv | Fast package management + virtual envs | Replaces pip + venv; significantly faster dependency resolution |
| ruff | Linting and formatting | Replaces flake8 + black; single tool, fast |
| pytest + pytest-asyncio | Testing | Required for async aiogram handlers |
| ngrok / localtunnel | Local webhook testing | Use polling in dev to avoid needing ngrok; webhooks for production |

---

## Installation

```bash
# Create venv with uv
uv venv --python 3.12
source .venv/bin/activate

# Core
uv pip install aiogram==3.25.0 anthropic pymupdf==1.27.1 pymupdf4llm weasyprint==68.1 playwright==1.58.0 playwright-stealth==2.0.2

# Supporting
uv pip install httpx beautifulsoup4 python-dotenv jinja2 tenacity loguru aiofiles

# Dev dependencies
uv pip install -D pytest pytest-asyncio ruff

# Install Playwright browsers (Chromium only — sufficient)
playwright install chromium
```

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| aiogram 3 | python-telegram-bot v21 | If team is unfamiliar with asyncio — PTB has synchronous API and better beginner docs |
| aiogram 3 | python-telegram-bot v21 | If the bot is simple one-shot (no multi-step conversations) |
| Claude Haiku 4.5 | GPT-4o mini | If already have OpenAI credits; GPT-4o mini is $0.15/$0.60 per M tokens (cheaper) but shorter context |
| Claude Sonnet 4.5 | GPT-4o | For higher quality rewrites at higher cost; switch if Haiku output quality is insufficient |
| WeasyPrint | ReportLab 4.4.10 | If you need pixel-precise layout control or complex charts; ReportLab is more verbose but more powerful |
| PyMuPDF | pdfplumber | If you need to extract tables or coordinate-based data from CV; pdfplumber is better for structured tables |
| Playwright (async) | Selenium | Never — Playwright is faster, has native async, better stealth options |
| SQLite (stdlib) | PostgreSQL | If the user base grows beyond ~50 users or you need concurrent writes from multiple workers |
| SQLite (stdlib) | Redis | If you need shared state across multiple bot instances (horizontal scaling); overkill for this project |

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| PyPDF2 / pypdf (standalone) | Inferior text extraction quality vs PyMuPDF; struggles with multi-column layouts common in CVs | PyMuPDF 1.27.1 |
| Selenium | No native async support, slow, larger footprint than Playwright, worse stealth | Playwright async |
| requests (for scraping JS pages) | Cannot execute JavaScript — will get empty content from LinkedIn/Glassdoor | Playwright for JS pages, httpx for static pages |
| LangChain | Heavyweight abstraction for what is a simple prompt → response flow; adds dependencies and complexity for no gain here | Direct anthropic SDK calls |
| pdfkit (wkhtmltopdf) | Requires wkhtmltopdf binary install; abandoned/unmaintained; poor CSS support | WeasyPrint |
| Telegraf (Node.js) | Switching runtime to Node adds complexity with no benefit; Python ecosystem has better PDF and LLM tooling | aiogram |
| aiogram 2.x | EOL, incompatible with aiogram 3 patterns; FSM API completely changed | aiogram 3.x |

---

## Stack Patterns by Variant

**If deploying on a VPS (DigitalOcean, Hetzner, etc.):**
- Use long-polling mode in aiogram (simpler, no TLS cert needed, works behind NAT)
- Run with `systemd` service or `screen`/`tmux` for persistence
- Store SQLite DB file on a persistent volume path

**If deploying serverless (Fly.io, Railway):**
- Switch to webhook mode in aiogram (requires HTTPS endpoint)
- Playwright requires a full machine (not serverless functions) — use a persistent container
- Fly.io is preferred over Railway (Railway free tier expires; Fly.io has persistent free-tier machines)

**If Claude output quality is insufficient for rewrites:**
- Upgrade from Haiku 4.5 to Sonnet 4.5 (3x cost increase, significant quality jump)
- Add few-shot examples in the system prompt before scaling model

**If LinkedIn scraping gets blocked:**
- Fall back gracefully to asking the user to paste the job description text
- Do NOT attempt to solve LinkedIn blocking programmatically — it is a ToS violation and increasingly difficult

---

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| aiogram 3.25.0 | Python 3.10–3.14 | Does NOT support Python 3.9 |
| PyMuPDF 1.27.1 | Python 3.8–3.13 | No Python 3.14 wheels yet as of Feb 2026 |
| WeasyPrint 68.1 | Python 3.10–3.13 | Requires Pango, Cairo system libraries (apt install on Ubuntu) |
| Playwright 1.58.0 | Python 3.9+ | Chromium ~130 bundled; ~300MB download |
| playwright-stealth 2.0.2 | Python 3.9–3.14 | Must match Playwright version; 2.x targets Playwright 1.4x+ |

**WeasyPrint system dependencies (Ubuntu/Debian):**
```bash
apt-get install -y libpango-1.0-0 libpangocairo-1.0-0 libcairo2 libgdk-pixbuf2.0-0
```

---

## LLM Cost Estimate

For a whitelist bot with ~5 users, each running ~10 optimizations/month:

| Step | Model | Tokens (est.) | Monthly cost (50 runs) |
|------|-------|---------------|------------------------|
| Keyword extraction | Claude Haiku 4.5 | ~2K in + ~500 out | ~$0.002 |
| CV rewrite | Claude Haiku 4.5 | ~5K in + ~3K out | ~$0.02 |
| Section revisions (avg 3) | Claude Haiku 4.5 | ~2K in + ~1K out | ~$0.015 |
| **Total** | | | **~$0.04/month** |

Cost is negligible. No need to optimize aggressively. Use Haiku 4.5 as default; upgrade to Sonnet 4.5 only if rewrite quality is poor.

---

## Sources

- aiogram PyPI / docs.aiogram.dev — version 3.25.0 confirmed (Feb 10, 2026) — HIGH confidence
- PyMuPDF PyPI / libraries.io — version 1.27.1 confirmed (Feb 11, 2026) — HIGH confidence
- WeasyPrint PyPI / GitHub releases — version 68.1 confirmed (Feb 6, 2026) — HIGH confidence
- ReportLab PyPI — version 4.4.10 confirmed (Feb 12, 2026) — HIGH confidence
- Playwright PyPI — version 1.58.0 confirmed (Jan 30, 2026) — HIGH confidence
- playwright-stealth PyPI — version 2.0.2 confirmed (Feb 13, 2026) — HIGH confidence
- Anthropic pricing (platform.claude.com/docs) — Haiku 4.5 $1/$5, Sonnet 4.5 $3/$15 per M tokens — HIGH confidence
- OpenAI pricing (platform.openai.com) — GPT-4o $2.50/$10 per M tokens — HIGH confidence
- scrapfly.io, brightdata.com guides — LinkedIn/Glassdoor require Playwright + stealth — MEDIUM confidence (anti-bot landscape changes frequently)
- Hosting comparison (kuberns.com, nandann.com) — Fly.io preferred for persistent bots — MEDIUM confidence

---

*Stack research for: Telegram CV ATS Optimizer Bot*
*Researched: 2026-02-26*
