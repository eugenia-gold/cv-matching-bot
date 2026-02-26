# Architecture Research

**Domain:** Telegram Bot + LLM Processing Pipeline (CV ATS Optimizer)
**Researched:** 2026-02-26
**Confidence:** HIGH (aiogram docs + official Telegram Bot API + multiple corroborating sources)

## Standard Architecture

### System Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                        Telegram Platform                          │
│   User ──→ [Telegram App] ──→ [Telegram Bot API servers]         │
└──────────────────────────────────┬───────────────────────────────┘
                                   │ webhook POST / long-poll GET
┌──────────────────────────────────▼───────────────────────────────┐
│                         Bot Process                               │
│  ┌──────────────┐  ┌─────────────────┐  ┌──────────────────────┐ │
│  │  Dispatcher  │  │  FSM / Handlers  │  │  Middleware Stack    │ │
│  │  (aiogram)   │──│  (Router tree)   │──│  (auth, logging)    │ │
│  └──────┬───────┘  └────────┬────────┘  └──────────────────────┘ │
│         │                  │                                      │
│  ┌──────▼──────────────────▼──────────┐                          │
│  │           Service Layer            │                          │
│  │  ┌─────────┐  ┌──────┐  ┌───────┐ │                          │
│  │  │ Job     │  │ CV   │  │ PDF   │ │                          │
│  │  │ Manager │  │ Svc  │  │ Svc   │ │                          │
│  │  └────┬────┘  └──┬───┘  └───┬───┘ │                          │
│  └───────┼──────────┼──────────┼─────┘                          │
└──────────┼──────────┼──────────┼──────────────────────────────── ┘
           │          │          │
┌──────────▼──────────▼──────────▼──────────────────────────────── ┐
│                       External Services                           │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────────────┐│
│  │  Redis   │  │  OpenAI  │  │  SQLite  │  │  Web Scraper      ││
│  │ (FSM /   │  │   API    │  │ (users,  │  │ (job description) ││
│  │  cache)  │  │  (LLM)   │  │  CVs,    │  │                   ││
│  └──────────┘  └──────────┘  │  jobs)   │  └───────────────────┘│
│                               └──────────┘                       │
└──────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| Dispatcher | Receives Telegram updates; routes to correct handler | aiogram 3 Dispatcher + Router |
| Middleware Stack | Whitelist auth check, logging, rate limiting per user | aiogram middleware chain |
| FSM / Handler Layer | Manages multi-step conversation state per user | aiogram StatesGroup + FSMContext |
| Job Manager | Fires LLM/PDF tasks as async background coroutines; sends result back to user | asyncio.create_task() or arq worker |
| CV Service | Parses uploaded PDF, stores extracted text per user, retrieves for optimization | pdfplumber + SQLite row per user |
| LLM Service | Calls OpenAI API; keyword extraction, CV rewriting | openai Python SDK async client |
| PDF Service | Renders approved CV text to ATS-clean PDF output | reportlab or WeasyPrint |
| Web Scraper | Fetches job description from URL; graceful fallback | httpx + BeautifulSoup |
| SQLite | Persistent storage for user records, CV text, job drafts | aiosqlite |
| Redis | Ephemeral FSM state storage; survives bot restarts | aiogram RedisStorage |

## Recommended Project Structure

```
src/
├── bot/
│   ├── handlers/           # One file per conversation flow
│   │   ├── cv_upload.py    # Handle master CV PDF upload
│   │   ├── job_input.py    # URL or paste job description
│   │   ├── review.py       # Section-by-section approval flow
│   │   └── common.py       # /start, /help, error handlers
│   ├── middleware/
│   │   ├── auth.py         # Whitelist check
│   │   └── logging.py      # Request logging
│   ├── states.py           # All FSM StatesGroup definitions
│   └── keyboards.py        # Inline keyboard builders
├── services/
│   ├── cv_service.py       # PDF parse, store, retrieve CV per user
│   ├── llm_service.py      # OpenAI calls: extract keywords, rewrite CV
│   ├── pdf_service.py      # Render final clean PDF output
│   ├── scraper_service.py  # Fetch job description from URL
│   └── job_service.py      # Orchestrate full optimization pipeline
├── db/
│   ├── models.py           # Table definitions (users, cvs, jobs)
│   └── queries.py          # DB access functions (aiosqlite)
├── config.py               # Settings from env vars (token, whitelist, etc.)
└── main.py                 # Bot startup: Dispatcher, storage, webhook/polling
```

### Structure Rationale

- **bot/handlers/:** Each handler file maps to one user-facing flow. Keeps conversation logic separate and testable.
- **services/:** All business logic is framework-agnostic Python. Handlers call services; services do not import from handlers.
- **db/:** Isolates all database concerns. Services call db/queries.py, never raw SQL inline.
- **states.py:** Central place for all FSM state definitions avoids circular imports.

## Architectural Patterns

### Pattern 1: FSM-Driven Conversation (aiogram 3 FSMContext)

**What:** Each user has an independent state machine. Handlers are registered per-state. Moving the user to a new state changes which handler responds next.

**When to use:** Any multi-step flow (e.g., CV upload → job input → review loop → PDF output). Essential for this project.

**Trade-offs:** Clean and testable. State stored in Redis survives restarts. Complexity grows if you have many branching paths — keep states linear where possible.

**Example:**
```python
class CVOptimizeFlow(StatesGroup):
    waiting_for_job_input = State()
    reviewing_section = State()
    awaiting_feedback = State()

@router.message(CVOptimizeFlow.waiting_for_job_input)
async def handle_job_input(message: Message, state: FSMContext):
    await state.update_data(job_text=message.text)
    await state.set_state(CVOptimizeFlow.reviewing_section)
    await message.answer("Processing your job description...")
    asyncio.create_task(run_optimization_pipeline(message.chat.id, state))
```

### Pattern 2: Fire-and-Forget Async Task for LLM Calls

**What:** Immediately acknowledge the user's request, then run the slow LLM/PDF work as a background asyncio task. The task sends the result back to the user via `bot.send_message()` when done.

**When to use:** Any operation taking more than ~1 second. LLM API calls typically take 5-30 seconds for CV-length text.

**Trade-offs:** Simple for a single-process bot. No external queue needed for small user base. Not resilient to process crashes mid-job — acceptable for a whitelist personal tool. If you need crash-resilience, use arq (Redis-backed async job queue).

**Example:**
```python
async def run_optimization_pipeline(chat_id: int, state: FSMContext):
    data = await state.get_data()
    try:
        # slow work happens here
        optimized_cv = await llm_service.rewrite_cv(data["cv_text"], data["job_text"])
        await bot.send_message(chat_id, optimized_cv)
        await state.set_state(CVOptimizeFlow.reviewing_section)
    except Exception as e:
        await bot.send_message(chat_id, f"Something went wrong: {e}")
        await state.clear()
```

### Pattern 3: Whitelist Middleware (Auth Gate)

**What:** A middleware that runs before every handler. Checks `message.from_user.id` against an allowed list from config. Rejects unauthorized users silently or with a polite message.

**When to use:** Always — for this project's access model.

**Trade-offs:** Extremely simple. Hardcoded list in config is fine for <10 users. Zero database overhead.

**Example:**
```python
class WhitelistMiddleware(BaseMiddleware):
    def __init__(self, allowed_ids: list[int]):
        self.allowed_ids = allowed_ids

    async def __call__(self, handler, event: Message, data: dict):
        if event.from_user.id not in self.allowed_ids:
            await event.answer("Not authorized.")
            return
        return await handler(event, data)
```

## Data Flow

### Primary Flow: CV Optimization Request

```
User sends job URL or pasted text
    ↓
Dispatcher routes to handler (state: waiting_for_job_input)
    ↓
Middleware: whitelist check passes
    ↓
Handler: saves job_text to FSMContext, transitions state
    ↓
Handler: sends "Processing..." message immediately
    ↓
asyncio.create_task() → job_service.run_pipeline()
    ├── scraper_service.fetch_job_description(url)   [if URL given]
    ├── llm_service.extract_keywords(job_text)
    ├── cv_service.get_user_cv(user_id)              [from SQLite]
    └── llm_service.rewrite_cv(cv_text, keywords)
    ↓
bot.send_message(chat_id, full_cv_preview)
State transitions to: reviewing_section
    ↓
User reviews sections one by one (approval or feedback)
    ↓
On full approval: pdf_service.render_pdf(final_cv_text)
    ↓
bot.send_document(chat_id, pdf_bytes)
State cleared
```

### CV Upload Flow

```
User sends PDF document
    ↓
cv_service.parse_pdf(file_bytes)        [pdfplumber]
    ↓
cv_service.store_cv(user_id, cv_text)   [SQLite upsert]
    ↓
bot.send_message("CV stored. Send a job URL to optimize.")
```

### State Management

```
[FSMContext keyed by (user_id, chat_id)]
    ↓ stored in
[Redis] ── survives bot process restart
    │
    ├── current_state: "CVOptimizeFlow:reviewing_section"
    ├── job_text: "Senior Software Engineer at..."
    ├── optimized_sections: [...list of section texts...]
    └── current_section_index: 2
```

### Key Data Flows

1. **CV text lifecycle:** PDF bytes → pdfplumber text extraction → SQLite storage (per user_id row) → retrieved at optimization time → rewritten by LLM → approved by user → rendered to PDF bytes → sent as Telegram document.

2. **Job description lifecycle:** URL or raw text → optional HTTP scrape → stored in FSMContext (ephemeral, not persisted to DB) → keyword extraction → used to guide LLM rewrite → discarded when state is cleared.

3. **LLM interaction:** Always async; called from background task; uses streaming where possible to reduce perceived latency; result chunks can be accumulated before sending (CV-length output warrants collecting full response first).

## Scaling Considerations

| Scale | Architecture Adjustments |
|-------|--------------------------|
| 0-10 users (this project) | Single process, polling mode, asyncio tasks, SQLite. No external queue needed. |
| 10-500 users | Switch to webhook mode; keep single process; SQLite remains adequate; consider arq for job queue if crash-resilience matters. |
| 500+ users | Move to PostgreSQL; add arq/Celery workers; horizontal scaling requires webhook mode (polling can't be clustered). |

### Scaling Priorities

1. **First bottleneck:** LLM API rate limits and latency. Mitigation: per-user concurrency limits in middleware; exponential backoff on OpenAI calls.
2. **Second bottleneck:** SQLite write contention under concurrent users. Mitigation: switch to PostgreSQL when >50 concurrent users expected.

## Anti-Patterns

### Anti-Pattern 1: Blocking the Event Loop with LLM Calls

**What people do:** `await openai_client.call()` directly inside a handler without creating a background task, causing all other users to wait.

**Why it's wrong:** aiogram 3 is single-threaded asyncio. A 10-second LLM call blocks the entire bot for all users.

**Do this instead:** `asyncio.create_task(run_pipeline(...))` immediately after sending "processing" acknowledgment. The handler returns instantly; the task runs concurrently.

### Anti-Pattern 2: Storing Conversation State in In-Process Memory

**What people do:** Use a global Python dict `user_states: dict[int, str]` keyed by user_id.

**Why it's wrong:** State is lost on every bot restart/deploy. For a personal tool this is annoying but tolerable; for any production use it breaks conversations mid-flow.

**Do this instead:** Use aiogram's RedisStorage for FSMContext. State survives restarts. Redis is lightweight and free on most VPS setups.

### Anti-Pattern 3: Polling in Production with Multiple Workers

**What people do:** Run two bot instances with long polling to get redundancy.

**Why it's wrong:** Both instances compete for the same update queue — messages get processed twice or dropped. Telegram's getUpdates endpoint gives each update to one caller at a time but race conditions occur.

**Do this instead:** Use webhook mode for production. One HTTP endpoint receives each update exactly once. Scale horizontally safely behind a load balancer if needed.

### Anti-Pattern 4: Monolithic Handler Files

**What people do:** Put all handlers (CV upload, job input, review, PDF delivery) in one `bot.py` file.

**Why it's wrong:** Handlers share FSM state logic across flows; cross-contamination of state transitions causes bugs as flows grow.

**Do this instead:** One file per conversation flow in `handlers/`. Import all routers and include them in the main Dispatcher at startup.

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Telegram Bot API | aiogram 3 Dispatcher (webhook or polling) | Use webhook in production; polling for local dev |
| OpenAI API | `openai` async Python SDK; called from service layer | Always from background task, not handler directly |
| Redis | aiogram RedisStorage for FSMContext; optional job queue | Required if crash-resilient job queue needed (arq) |
| Web Scraper | httpx async GET + BeautifulSoup HTML parse | LinkedIn/Glassdoor block scrapers; must handle 403 gracefully and prompt user to paste |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Handler layer -> Service layer | Direct async function calls | Services must not import from handlers (one-way dependency) |
| Job pipeline -> Bot (result delivery) | `bot.send_message(chat_id, ...)` + `state.set_state()` | Background task holds reference to bot instance passed at startup |
| Service layer -> DB | `await db_queries.get_cv(user_id)` calls via aiosqlite | All DB access through db/queries.py; no raw SQL in services |
| FSM state -> Redis | Managed entirely by aiogram; transparent to handler code | Use `await state.get_data()` / `await state.update_data()` |

## Build Order Implications

Components have the following dependency chain — build in this order:

1. **Bot skeleton + whitelist middleware** — Dispatcher, routing, auth gate. Everything else plugs in here.
2. **FSM state definitions + CV upload handler** — Establishes per-user data isolation (SQLite user record) and the base CV store.
3. **Job description ingestion** — URL scraper (with fallback) + FSMContext storage of job text.
4. **LLM service + keyword extraction** — Isolated service; testable independently of bot.
5. **LLM rewrite pipeline + background task orchestration** — Ties LLM service to CV service; introduces async fire-and-forget pattern.
6. **Section-by-section review flow** — FSM states for approval loop; most complex conversation flow.
7. **PDF rendering service** — Last because it requires approved final text as input.
8. **End-to-end integration + webhook setup** — Wire all components together; switch from polling to webhook.

## Sources

- [aiogram 3 FSM documentation](https://docs.aiogram.dev/en/latest/dispatcher/finite_state_machine/index.html) — HIGH confidence
- [aiogram RedisStorage](https://docs.aiogram.dev/en/latest/dispatcher/finite_state_machine/storages.html) — HIGH confidence
- [grammY: Long Polling vs Webhooks](https://grammy.dev/guide/deployment-types) — HIGH confidence (framework-agnostic principles apply)
- [Building Scalable Telegram Bot with BullMQ and Webhooks](https://medium.com/@pushpesh0/building-a-scalable-telegram-bot-with-node-js-bullmq-and-webhooks-6b0070fcbdfc) — MEDIUM confidence
- [Building Robust Telegram Bots](https://henrywithu.com/building-robust-telegram-bots/) — MEDIUM confidence
- [FastAPI BackgroundTasks vs Celery vs Arq](https://medium.com/@komalbaparmar007/fastapi-background-tasks-vs-celery-vs-arq-picking-the-right-asynchronous-workhorse-b6e0478ecf4a) — MEDIUM confidence
- [python-telegram-bot background non-blocking task discussion](https://github.com/python-telegram-bot/python-telegram-bot/issues/3062) — MEDIUM confidence

---
*Architecture research for: Telegram Bot + LLM CV Optimization Pipeline*
*Researched: 2026-02-26*
