# Project Research Summary

**Project:** Telegram CV ATS Optimizer Bot
**Domain:** Telegram Bot + LLM-powered CV/ATS optimization pipeline
**Researched:** 2026-02-26
**Confidence:** MEDIUM-HIGH

## Executive Summary

This is a private Telegram bot (whitelist access, ~5 users) that ingests a user's master CV as a PDF, accepts a job description URL or pasted text, extracts ATS-relevant keywords, and uses an LLM to rewrite the CV with minimal changes to maximize keyword match. The user reviews and approves the output section by section through Telegram inline keyboards, and receives a final ATS-safe single-column PDF. The recommended approach is Python 3.12 + aiogram 3 (async FSM-driven conversation) + Claude Haiku 4.5 for LLM rewrites + PyMuPDF for PDF ingestion + WeasyPrint for PDF generation, all persisted to SQLite with aiogram RedisStorage for conversation state. This stack is well-matched to the scale and scope of the project, has minimal dependencies, and can be deployed on a single VPS with long-polling at negligible cost (~$0.04/month in LLM API usage for typical usage).

The primary architectural mandate is the fire-and-forget async task pattern: LLM and PDF work must never block the Telegram event loop. In webhook mode this is a hard requirement (Telegram's 5-second response deadline). In long-polling mode it is still required to keep the bot responsive for multiple users. The section-by-section approval flow driven by aiogram FSM is the genuine differentiator versus web-based competitors (Jobscan, Resume Worded) that offer no human-in-the-loop control. This flow is the most complex component to build and must be planned carefully.

Key risks are: (1) LLM hallucination injecting fake experience into CVs — mitigated by explicit closed-world prompting from day one; (2) conversation state loss on restarts — mitigated by using aiogram RedisStorage before writing any handlers; (3) job URL scraping failing for LinkedIn/Glassdoor — mitigated by designing the paste fallback as the primary path, not an afterthought. LinkedIn scraping via Playwright + stealth is best-effort only and should not be treated as a reliable feature.

## Key Findings

### Recommended Stack

Python 3.12 with aiogram 3.25.0 provides a modern async Telegram bot framework with native FSM support, which is essential for the multi-step approval conversation. Claude Haiku 4.5 offers the best cost-to-capability ratio for CV rewriting at effectively zero cost for this usage volume. PyMuPDF 1.27.1 with pymupdf4llm is the fastest and highest-quality PDF text extractor for LLM ingestion. WeasyPrint 68.1 renders HTML/CSS templates to ATS-clean PDFs more easily than low-level alternatives. Playwright 1.58.0 with playwright-stealth 2.0.2 handles JS-rendered job boards. SQLite covers all persistence needs at this scale.

**Core technologies:**
- Python 3.12: Runtime — LTS, supported by all libraries, stable VPS deployment target
- aiogram 3.25.0: Telegram bot framework — native async, built-in FSM, active maintenance
- Claude Haiku 4.5 (anthropic SDK): LLM rewrites — cheapest capable model, 200K context, ~$0.04/month total cost
- PyMuPDF 1.27.1 + pymupdf4llm: CV PDF ingestion — fastest extractor, markdown output, best structure preservation
- WeasyPrint 68.1: PDF generation — HTML/CSS template approach, easier ATS-clean layout than ReportLab
- Playwright 1.58.0 + playwright-stealth 2.0.2: Job URL scraping — only option for JS-rendered job boards
- SQLite (stdlib) + aiosqlite: Persistence — zero-dependency, sufficient for <20 users
- Redis: aiogram FSMContext storage — state survives bot restarts
- uv + ruff: Dev tooling — faster pip replacement and combined linter/formatter

### Expected Features

See `.planning/research/FEATURES.md` for full feature analysis.

**Must have (v1 table stakes):**
- Whitelist access control — security gate, must be implemented first
- Master CV upload (PDF) + per-user storage — without this nothing works
- Job description ingestion: URL scrape with mandatory paste fallback — paste is the reliable path
- Keyword extraction from job description — drives the rewrite
- LLM CV draft generation with minimal-change strategy — primary output
- Full CV preview in Telegram before section review
- Section-by-section approval with inline keyboard + free-text comment revision
- Final PDF generation (ATS-safe single-column template)
- Graceful scrape failure detection with helpful fallback message

**Should have (v1.x differentiators):**
- Keyword coverage report (X/Y keywords matched) — visible proof the tool worked
- Inline diff view showing original vs rewritten bullet — builds user trust
- Per-run CV archive — retrieval of previous optimized versions

**Defer (v2+):**
- ATS score estimate before/after — complex to calibrate accurately
- Cover letter generation — different flow, scope creep for v1
- Multiple CV versions per user — adds state complexity without clear need
- Word/docx input support — PDF only for v1; users can convert freely

**Anti-features to avoid:** pixel-perfect original layout preservation (fights ATS goals), aggressive keyword stuffing (penalized by modern ATS), public user auth (architectural shift, out of scope).

### Architecture Approach

The architecture is a single-process aiogram 3 async bot with a clean layered structure: middleware (whitelist auth) -> handlers (one file per conversation flow) -> service layer (CV, LLM, PDF, scraper services) -> data layer (SQLite for persistent data, Redis for ephemeral FSM state). The critical pattern is fire-and-forget: handlers immediately acknowledge and dispatch slow work (LLM calls, PDF rendering) to asyncio background tasks that deliver results back to the user via `bot.send_message()` when complete. All components must be built in dependency order, with the bot skeleton and persistence chosen before any conversation handlers are written.

**Major components:**
1. Dispatcher + Middleware Stack — aiogram routing with whitelist auth gate on every update
2. FSM Handler Layer — one file per flow (cv_upload.py, job_input.py, review.py), StatesGroup state machine
3. Job Pipeline Service — orchestrates: scrape -> keyword extract -> LLM rewrite; runs as background task
4. CV Service — PDF parse (PyMuPDF), text store/retrieve per user_id (SQLite)
5. LLM Service — Claude Haiku 4.5 calls for keyword extraction and CV section rewriting
6. PDF Service — WeasyPrint HTML/CSS template rendering of approved CV
7. Web Scraper Service — httpx for static pages, Playwright + stealth for JS-rendered; always detects failure
8. SQLite DB Layer — users, cv_text, job state tables; all access via db/queries.py
9. Redis FSMContext Storage — conversation state survives restarts

### Critical Pitfalls

1. **Webhook timeout on LLM processing** — dispatch all LLM/PDF work via `asyncio.create_task()` before the handler returns; acknowledge immediately. Use long-polling in development to avoid this until deployment.
2. **LLM hallucination of CV content** — use closed-world prompting from day one: "Only use information from the master CV. Do not add skills, roles, or metrics not present in the source." Show diff of changes so fabrications are visible.
3. **Conversation state lost on restart** — use aiogram RedisStorage for FSMContext from the first handler written; never use in-memory Python dicts for state.
4. **PDF parsing fails on complex CV layouts** — validate extracted text quality (check length, detect merged text); provide paste fallback for users with image-based or table-heavy CVs. Test with 5+ real CVs before wiring to LLM.
5. **Job URL scraping fails silently for LinkedIn/Glassdoor** — implement paste fallback as the first-class path; detect failure by checking response status, content length < 500 chars, or presence of "sign in" text.

Additional pitfalls to handle: Telegram 4096-character message limit (chunk long LLM output), Telegram rate limits during section review (add 0.5-1s inter-message delay + retry_after backoff), user data isolation (always key by Telegram user_id, never by username), bot token in environment variables from commit zero.

## Implications for Roadmap

Based on research, the architecture's build-order dependency chain maps cleanly to a 5-phase structure.

### Phase 0: Project Initialization
**Rationale:** Security and tooling must be set up before any code runs — bot token in .env, .gitignore configured, Redis and SQLite connections established. Retrofitting these is painful.
**Delivers:** Deployable bot skeleton that starts, handles whitelist auth, and responds to /start. Development environment with uv, ruff, pytest-asyncio configured.
**Addresses:** Whitelist access control, environment security
**Avoids:** Bot token hardcoded in source (Pitfall 13), user data not isolated by user_id (Pitfall 10), concurrent updates breaking FSM (Pitfall 8)

### Phase 1: CV Upload and Storage
**Rationale:** Master CV is the foundation of every optimization run. Nothing else works without it. PDF parsing quality must be validated before wiring to the LLM.
**Delivers:** User can upload a PDF CV; bot extracts and stores the text per user_id; bot warns on poor extraction quality.
**Addresses:** Master CV storage, PDF text extraction
**Uses:** PyMuPDF 1.27.1 + pymupdf4llm, aiosqlite, aiogram FSM (waiting_for_cv state)
**Avoids:** PDF parsing failure (Pitfall 4) — validate extraction before proceeding

### Phase 2: Job Description Ingestion
**Rationale:** Job input is the second required ingredient. Paste fallback must be built before scraping logic — not after. Scraping is enhancement, not foundation.
**Delivers:** User can send a job URL (scraped with Playwright, httpx fallback) or paste text directly. Scraping failures detected and user prompted to paste.
**Addresses:** Job description ingestion, URL scraping, paste fallback
**Uses:** Playwright 1.58.0 + playwright-stealth, httpx + BeautifulSoup, tenacity for retry
**Avoids:** Silent scraping failure (Pitfall 5)

### Phase 3: LLM Pipeline (Keyword Extraction + CV Rewriting)
**Rationale:** Both LLM calls (keyword extraction and CV rewriting) are isolated service functions, testable independently of the bot. Build and test the LLM service before wiring into the conversation flow.
**Delivers:** Given a job description and master CV, produces a rewritten CV draft with keywords integrated. Includes fire-and-forget background task pattern.
**Addresses:** Keyword extraction, LLM CV draft generation with minimal-change strategy
**Uses:** anthropic SDK (Claude Haiku 4.5), asyncio.create_task(), tenacity for API retry
**Avoids:** Webhook timeout (Pitfall 1), LLM hallucination (Pitfall 2), keyword stuffing (Pitfall 12), context window overflow (Pitfall 11)

### Phase 4: Section Review Conversation Flow
**Rationale:** The most complex conversation flow. FSM states for the approval loop require the LLM pipeline output to exist first. This is the key differentiator feature.
**Delivers:** User sees full CV preview, then reviews and approves/edits each section one by one via inline keyboard. Free-text feedback triggers LLM revision of specific sections.
**Addresses:** Full CV preview, section-by-section approval, user comment + revision
**Uses:** aiogram FSMContext, inline keyboards, RedisStorage for state persistence
**Avoids:** State loss on restart (Pitfall 3), Telegram rate limits (Pitfall 7), 4096-char message limit (Pitfall 9)

### Phase 5: PDF Generation and Delivery
**Rationale:** Final output step — only possible after all sections are approved. PDF template design determines ATS compatibility of the output.
**Delivers:** Approved CV rendered as a clean single-column ATS-safe PDF, delivered as a Telegram document.
**Addresses:** Final PDF generation, ATS-safe output format
**Uses:** WeasyPrint 68.1, Jinja2 HTML template, aiofiles
**Avoids:** PDF file size limit (Pitfall 6), sendDocument failure not detected

### Phase 6: v1.x Enhancements
**Rationale:** Add after core flow is validated working. These features improve transparency but are not required for the primary use case.
**Delivers:** Keyword coverage report, inline diff view of changes, per-run CV archive.
**Addresses:** Keyword coverage report (v1.x), inline diff view (v1.x), per-run archive (v1.x)

### Phase Ordering Rationale

- Phases 0-2 establish prerequisites in hard dependency order: security -> data -> inputs. No phase can be skipped.
- Phase 3 (LLM service) is intentionally decoupled from the conversation flow so it can be unit-tested with direct function calls before any Telegram integration.
- Phase 4 (review flow) is the most complex and is deferred until Phase 3 output is confirmed correct — testing with a broken LLM service inside a multi-step conversation is extremely painful.
- Phase 5 (PDF) is last because it requires finalized text (post-approval) as input.
- This order matches the build-order dependency chain documented in ARCHITECTURE.md.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 2 (scraping):** Playwright stealth configuration against specific job boards changes frequently; may need targeted research on current working configurations before implementation
- **Phase 4 (section review flow):** aiogram 3 FSM with complex branching (approve / edit / regenerate per section) is non-trivial; worth reviewing aiogram 3 FSM docs and examples before writing handlers

Phases with standard patterns (skip research-phase):
- **Phase 0:** Standard Python project setup — uv, ruff, dotenv, gitignore — no research needed
- **Phase 1:** PyMuPDF + aiosqlite + aiogram file handling are well-documented
- **Phase 3:** Direct anthropic SDK async calls are well-documented; no novel integration
- **Phase 5:** WeasyPrint + Jinja2 HTML templates are standard patterns

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All library versions verified on PyPI (Feb 2026); version compatibility checked; official sources |
| Features | MEDIUM-HIGH | Feature set derived from competitor analysis and ATS domain research; section-by-section flow is novel for this domain |
| Architecture | HIGH | aiogram 3 official docs, well-documented FSM patterns, async task patterns corroborated by multiple sources |
| Pitfalls | MEDIUM-HIGH | Telegram API limits HIGH (official docs); LLM hallucination MEDIUM (domain research); scraping MEDIUM (anti-bot landscape changes) |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **LinkedIn/Glassdoor scraping reliability:** This is explicitly flagged as "best effort" — anti-bot measures evolve. The implementation plan should treat scraping as optional enhancement and paste as the default flow. Validate Playwright + stealth configuration against current LinkedIn behavior before building the URL path.
- **PDF layout edge cases:** Real-world CV PDFs vary enormously. The extraction validation logic and fallback UX should be designed for failure tolerance. Testing with actual user CVs before launch is strongly recommended.
- **Claude Haiku 4.5 output quality for CV rewriting:** Cost estimates favor Haiku 4.5, but actual rewrite quality is only confirmed by running real examples. Budget for a quick quality check against Claude Sonnet 4.5 before committing to Haiku as the production default.
- **WeasyPrint system library dependencies on deployment target:** WeasyPrint requires Pango/Cairo system libraries (apt install). Confirm the deployment VPS supports these before finalizing PDF service design.

## Sources

### Primary (HIGH confidence)
- aiogram 3 docs (docs.aiogram.dev) — FSM, middleware, RedisStorage patterns
- PyMuPDF PyPI / release notes — version 1.27.1, Feb 2026
- WeasyPrint PyPI / GitHub — version 68.1, Feb 2026
- Playwright PyPI — version 1.58.0, Jan 2026
- Anthropic pricing (platform.claude.com/docs) — Haiku 4.5 token pricing
- Telegram Bot API docs (core.telegram.org) — file limits, rate limits, webhook timeouts

### Secondary (MEDIUM confidence)
- scrapfly.io/blog — LinkedIn/Glassdoor scraping 2026 current state
- Multiple ATS optimization guides (Jobscan, Interview Guys, EDLIGO) — keyword density and stuffing penalties
- Python PDF extractors comparison 2025 (Medium) — extraction quality benchmarks
- WeasyPrint vs ReportLab comparison — PDF generation approach trade-offs
- Hosting comparison (kuberns.com, nandann.com) — VPS vs serverless for persistent bots

### Tertiary (LOW confidence)
- Hosted scraping infrastructure options — specific configurations may have changed since research

---
*Research completed: 2026-02-26*
*Ready for roadmap: yes*
