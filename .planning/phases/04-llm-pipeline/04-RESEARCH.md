# Phase 4: LLM Pipeline - Research

**Researched:** 2026-02-26
**Domain:** Anthropic Python SDK, async task dispatch, ATS keyword extraction, closed-world CV rewriting
**Confidence:** HIGH

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| ATS-01 | Bot extracts ATS keywords from the job description | Two-call LLM pattern: first call extracts keywords as JSON list |
| ATS-02 | Bot shows ATS keyword match score before and after rewriting | Simple keyword intersection scoring on CV text vs keyword list; computed client-side in Python |
| ATS-03 | Bot warns user about keywords that cannot be inferred from their CV background | First LLM call classifies each keyword as "present", "inferable", or "missing" against CV text |
| ATS-04 | For each missing skill, bot asks user whether to add it anyway | Inline Telegram inline-keyboard or sequenced text Q&A in FSM state for user approval |
| REW-01 | Bot rephrases/reorders existing bullets to incorporate keywords naturally | Second LLM call rewrites CV with approved keywords; system prompt anchors output to master CV facts |
| REW-02 | Bot adds new bullets for user-approved missing skills | Approved additions passed explicitly in prompt; closed-world constraint applies |
| REW-03 | Bot tweaks section titles for ATS compatibility | Included in rewrite prompt instructions |
| REW-04 | LLM uses closed-world prompting — no invented metrics, experiences, or skills | System prompt pattern verified — see Architecture Patterns section |
</phase_requirements>

---

## Summary

Phase 4 adds the core intelligence of the bot: given a stored master CV and job description (both already in SQLite from Phases 2-3), it must extract ATS keywords, score match quality, get user approval for missing skills, then produce a closed-world rewritten CV. The entire operation is LLM-powered via the Anthropic Python SDK.

The design splits into two LLM calls: (1) a fast keyword extraction/classification call that returns JSON, and (2) a rewrite call that takes CV text + approved keywords and returns a restructured CV. Between these calls, an interactive FSM step handles the "missing keyword approval" conversation (ATS-03, ATS-04). The score computation (ATS-02) is pure Python string/set operations — no LLM needed.

The critical implementation challenge is fire-and-forget async dispatch: aiogram handlers must acknowledge the user immediately then deliver results when the LLM completes. Python's `asyncio.create_task` works but requires maintaining a strong reference to prevent garbage collection. The `anthropic` package's `AsyncAnthropic` client integrates cleanly with aiogram's event loop since both are asyncio-native.

**Primary recommendation:** Use `AsyncAnthropic` client with `claude-haiku-4-5-20251001` for both LLM calls. Keep keyword extraction as structured JSON output. Use `asyncio.create_task` with a module-level task set for fire-and-forget. Store the rewritten CV draft in FSM state (not DB) since Phase 5 will walk through section approval before it becomes permanent.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| anthropic | >=0.84.0 | Anthropic API client | Official SDK; AsyncAnthropic integrates directly with asyncio/aiogram |
| claude-haiku-4-5-20251001 | model | LLM for extraction + rewriting | Project-decided model; fastest, cheapest, 200K context window |
| aiogram | 3.25.0 | Already in stack | Handles FSM for approval flow between LLM calls |
| aiosqlite | >=0.20.0 | Already in stack | Retrieve cv_text and job_text for LLM input |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| json (stdlib) | built-in | Parse LLM JSON responses | Keyword extraction call returns JSON; parse with json.loads |
| re (stdlib) | built-in | Keyword matching/scoring | Simple set intersection for ATS score computation |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| claude-haiku-4-5-20251001 | claude-sonnet-4-6 | 3x more expensive; not needed for structured extraction tasks |
| asyncio.create_task | aiojobs library | aiojobs adds safety but adds a dependency; task-set pattern sufficient |
| JSON in LLM response | XML structured output | JSON is simpler to parse; LLM follows JSON schema reliably with system prompt |

**Installation:**
```bash
pip install anthropic>=0.84.0
```

---

## Architecture Patterns

### Recommended File Structure
```
bot/
├── llm.py              # LLM client, keyword extraction, CV rewriting functions
├── ats_scorer.py       # Pure-Python keyword match scoring (no LLM)
├── handlers/
│   └── generate.py     # /generate command handler + approval FSM states
├── database.py         # Already exists; may need rewritten_cv storage
└── config.py           # Add ANTHROPIC_API_KEY loading
```

### Pattern 1: AsyncAnthropic Client Initialization
**What:** Create a single `AsyncAnthropic` instance at module level in `llm.py`, reused across requests.
**When to use:** Always — avoid creating per-request clients.
**Example:**
```python
# Source: https://github.com/anthropics/anthropic-sdk-python README
import os
from anthropic import AsyncAnthropic

_client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

async def call_claude(system: str, user: str, max_tokens: int = 2048) -> str:
    message = await _client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return message.content[0].text
```

### Pattern 2: Two-Call LLM Pipeline
**What:** Call 1 extracts + classifies keywords as JSON. Call 2 rewrites the CV using approved keywords.
**When to use:** Separation of concerns — extraction is fast (~1s), rewrite is slower (~5-10s); allows user approval between them.

Call 1 — Keyword Extraction + Classification:
```python
EXTRACT_SYSTEM = """
You are an ATS keyword analyst. Given a job description and a candidate's CV, respond ONLY with valid JSON.
Extract all ATS-relevant keywords and skills from the job description.
For each keyword, classify it as:
  - "present": clearly mentioned or demonstrated in the CV
  - "inferable": CV background makes it highly likely the candidate has this skill
  - "missing": not present or inferable from the CV

Respond with this exact JSON structure:
{
  "keywords": [
    {"keyword": "...", "status": "present"|"inferable"|"missing"}
  ]
}
No explanation. No markdown. Only JSON.
"""

async def extract_keywords(cv_text: str, job_text: str) -> list[dict]:
    user_msg = f"JOB DESCRIPTION:\n{job_text}\n\nCANDIDATE CV:\n{cv_text}"
    raw = await call_claude(EXTRACT_SYSTEM, user_msg, max_tokens=1024)
    return json.loads(raw)["keywords"]
```

Call 2 — Closed-World CV Rewrite:
```python
REWRITE_SYSTEM = """
You are a professional CV writer. Rewrite the candidate's CV to incorporate the approved ATS keywords naturally.

STRICT RULES — violation means failure:
1. Do NOT invent roles, companies, dates, metrics, or skills not present in the original CV.
2. Do NOT add skills the candidate did not approve adding.
3. You MAY rephrase bullet points to use keyword language naturally.
4. You MAY reorder bullets within a section for emphasis.
5. You MAY rename section headers for ATS compatibility (e.g. "Experience" instead of "Work History").
6. For explicitly approved additions, add them as new bullet points with honest language (e.g. "Familiar with X" not "Expert in X").
7. Preserve all factual content from the original CV.

Output the complete rewritten CV as plain text.
"""

async def rewrite_cv(cv_text: str, approved_keywords: list[str], approved_additions: list[str]) -> str:
    user_msg = (
        f"ORIGINAL CV:\n{cv_text}\n\n"
        f"KEYWORDS TO INCORPORATE (already present/inferable):\n{', '.join(approved_keywords)}\n\n"
        f"USER-APPROVED NEW SKILLS TO ADD:\n{', '.join(approved_additions) if approved_additions else 'None'}"
    )
    return await call_claude(REWRITE_SYSTEM, user_msg, max_tokens=4096)
```

### Pattern 3: Fire-and-Forget with Strong Task Reference
**What:** Dispatch LLM call as background task; respond to user immediately.
**When to use:** Any LLM call from aiogram handler (LLM takes 5-15s, Telegram has no visible wait).

```python
# Module-level task set to prevent GC
_background_tasks: set = set()

async def handle_generate(message: Message, state: FSMContext, db: Database) -> None:
    await message.answer("Processing your CV... I'll send results when ready.")
    task = asyncio.create_task(_run_pipeline(message, state, db))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

async def _run_pipeline(message: Message, state: FSMContext, db: Database) -> None:
    try:
        cv_text = await db.get_cv_text(message.from_user.id)
        job_text = await db.get_job_text(message.from_user.id)
        keywords = await extract_keywords(cv_text, job_text)
        # ... continue pipeline
    except Exception as e:
        logger.exception("Pipeline failed for user %s", message.from_user.id)
        await message.answer("Something went wrong. Please try /generate again.")
```

### Pattern 4: ATS Score Computation (No LLM)
**What:** Score = keywords found in CV text / total keywords. Computed twice: before rewrite (on original CV) and after (on rewritten CV).
```python
def compute_ats_score(cv_text: str, keywords: list[str]) -> float:
    cv_lower = cv_text.lower()
    matched = sum(1 for kw in keywords if kw.lower() in cv_lower)
    return matched / len(keywords) if keywords else 0.0
```

### Pattern 5: FSM State for Approval Flow
**What:** After keyword extraction, bot presents missing keywords one by one (or as a batch) and collects user yes/no per keyword.
**When to use:** Between Call 1 and Call 2.

New FSM states needed:
```python
class LLMPipeline(StatesGroup):
    approving_missing_keywords = State()  # User responding to missing keyword prompts
    generating_rewrite = State()          # LLM rewrite in progress (bot busy)
```

FSM state data (stored via `state.update_data()`):
- `keywords`: full keyword list with statuses
- `pending_missing`: list of keywords awaiting approval
- `approved_additions`: list user said yes to

### Anti-Patterns to Avoid
- **Calling LLM synchronously in handler:** Blocks the event loop; aiogram drops the handler after a few seconds. Always use `create_task`.
- **Creating new `AsyncAnthropic()` per request:** Wastes connections; use module-level singleton.
- **Trusting raw LLM JSON without try/except:** LLM occasionally returns malformed JSON; always wrap `json.loads` in try/except with fallback.
- **Storing rewritten CV in DB before user approval:** Phase 5 does section review; the draft must live in FSM state until approved.
- **Passing entire job description to rewrite call without token check:** Job descriptions + CVs can easily exceed 10K tokens; validate input lengths before calling.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HTTP calls to Claude API | Custom httpx requests | `anthropic.AsyncAnthropic` | Handles auth, retries, rate-limit backoff, response parsing |
| Retry on API errors | Manual retry loop | SDK's built-in retry | SDK retries on 529/503 with exponential backoff by default |
| JSON schema enforcement | Custom parser | System prompt + `json.loads` + try/except | Sufficient for 1-2 field structures; full JSON schema validation unnecessary overhead |

**Key insight:** The Anthropic SDK handles all API complexity. The only custom code needed is prompt engineering and the scoring function.

---

## Common Pitfalls

### Pitfall 1: Task Garbage Collection
**What goes wrong:** `asyncio.create_task(...)` returns a task that has no strong reference. The GC may collect it before it finishes, silently cancelling the LLM call.
**Why it happens:** The event loop holds only weak references to tasks.
**How to avoid:** Maintain a module-level `set` of running tasks; add task on creation, discard in done callback.
**Warning signs:** Pipeline silently disappears mid-run with no error logged.

### Pitfall 2: LLM Returns Non-JSON for Keyword Extraction
**What goes wrong:** Model wraps JSON in markdown (```json...```) or adds a preamble sentence.
**Why it happens:** Instruction following is imperfect; system prompt "respond ONLY with JSON" is necessary but not guaranteed.
**How to avoid:** Wrap json.loads in try/except; use regex to extract JSON block as fallback (`re.search(r'\{.*\}', raw, re.DOTALL)`).
**Warning signs:** `json.JSONDecodeError` in logs.

### Pitfall 3: Config Omits ANTHROPIC_API_KEY
**What goes wrong:** `AsyncAnthropic()` raises `AuthenticationError` at runtime because key is not set.
**Why it happens:** Config dataclass (`bot/config.py`) currently only has `bot_token`, `admin_id`, `db_path`, `fsm_db_path`. ANTHROPIC_API_KEY is not loaded.
**How to avoid:** Add `anthropic_api_key: str` to `Config` dataclass; load from `os.environ["ANTHROPIC_API_KEY"]`; pass to `AsyncAnthropic(api_key=config.anthropic_api_key)`.
**Warning signs:** Bot starts fine but crashes on first `/generate` call.

### Pitfall 4: Token Overflow on Long CVs + Job Descriptions
**What goes wrong:** Combined CV text + job description + system prompt exceeds model context or produces very slow/expensive calls.
**Why it happens:** Users may have multi-page CVs (5K+ tokens) and lengthy job descriptions (2K+ tokens). With 200K context window this isn't a hard failure, but rewrite calls with `max_tokens=4096` can be slow.
**How to avoid:** Log input token counts; warn user if CV exceeds ~3000 words. Haiku 4.5 has 200K context and 64K max output — limits are generous.
**Warning signs:** Unusually slow responses; high API costs per call.

### Pitfall 5: Wrong Model ID
**What goes wrong:** Using `claude-3-haiku-20240307` (deprecated) instead of `claude-haiku-4-5-20251001`.
**Why it happens:** Old model name is in training data and docs; Claude 3 Haiku is being retired April 19, 2026.
**How to avoid:** Use `claude-haiku-4-5-20251001` explicitly. The STATE.md says "Claude Haiku 4.5" — this is the correct model.
**Warning signs:** API deprecation warnings in logs; failures after April 2026.

### Pitfall 6: FSM State Lost on Bot Restart During LLM Call
**What goes wrong:** User triggers generate, bot restarts before LLM completes, user is in limbo.
**Why it happens:** The background task is not recoverable across restarts; FSM state may be in `generating_rewrite`.
**How to avoid:** Add a handler for `LLMPipeline.generating_rewrite` that detects stale state and offers `/generate` again. Clear state and apologize gracefully.

---

## Code Examples

### Full Async Client + Structured Call
```python
# Source: https://github.com/anthropics/anthropic-sdk-python README + platform.claude.com/docs/en/api/messages
import json
import logging
from anthropic import AsyncAnthropic

logger = logging.getLogger(__name__)
_client: AsyncAnthropic | None = None


def init_llm_client(api_key: str) -> None:
    global _client
    _client = AsyncAnthropic(api_key=api_key)


async def extract_keywords_json(cv_text: str, job_text: str) -> list[dict]:
    """Returns list of {"keyword": str, "status": "present"|"inferable"|"missing"}."""
    system = (
        "You are an ATS keyword analyst. Respond ONLY with valid JSON. "
        "No markdown, no explanation.\n"
        'Return: {"keywords": [{"keyword": "...", "status": "present"|"inferable"|"missing"}]}'
    )
    user = f"JOB DESCRIPTION:\n{job_text}\n\nCANDIDATE CV:\n{cv_text}"
    msg = await _client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    raw = msg.content[0].text
    try:
        return json.loads(raw)["keywords"]
    except (json.JSONDecodeError, KeyError):
        import re
        m = re.search(r'\{.*\}', raw, re.DOTALL)
        if m:
            return json.loads(m.group())["keywords"]
        logger.error("Keyword extraction returned non-JSON: %s", raw[:200])
        return []
```

### Score Computation
```python
def compute_ats_score(cv_text: str, keywords: list[str]) -> int:
    """Returns integer percentage 0-100."""
    if not keywords:
        return 0
    cv_lower = cv_text.lower()
    matched = sum(1 for kw in keywords if kw.lower() in cv_lower)
    return round(matched / len(keywords) * 100)
```

### Fire-and-Forget Dispatch
```python
import asyncio

_background_tasks: set = set()

def dispatch_background(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| claude-3-haiku-20240307 | claude-haiku-4-5-20251001 | Oct 2025 | Old model deprecated Apr 19 2026; must use new ID |
| anthropic SDK <0.20 | anthropic SDK 0.84+ | 2024-2026 | AsyncAnthropic is stable; API stable |

**Deprecated/outdated:**
- `claude-3-haiku-20240307`: Retiring April 19, 2026. Use `claude-haiku-4-5-20251001`.
- Synchronous `Anthropic` client in async contexts: Use `AsyncAnthropic` only.

---

## Open Questions

1. **Missing keyword approval UX: inline keyboard vs text Q&A**
   - What we know: aiogram supports both inline keyboards and text-based FSM flows; project uses text FSM so far
   - What's unclear: Whether to ask about each missing keyword individually or batch them (e.g. "Missing: Kubernetes, Terraform, Helm — reply with numbers to add")
   - Recommendation: Batch presentation is better UX; present all missing keywords numbered, ask user to reply with comma-separated numbers or "none". Reduces message volume.

2. **Where to store the rewritten CV draft**
   - What we know: FSM state in SQLite (aiogram-fsm-sqlitestorage) persists across restarts; max payload size is not documented
   - What's unclear: Whether a full rewritten CV text (potentially 5-10KB) fits cleanly in FSM state
   - Recommendation: Store in FSM state as string for now; it will survive restarts. Phase 5 will consume it from there. Add a `rewritten_cvs` table to DB as fallback if FSM state proves too large.

3. **Error handling when LLM call times out**
   - What we know: Anthropic SDK has default timeouts; haiku model typically responds in 3-15 seconds for these tasks
   - What's unclear: Exact SDK timeout defaults
   - Recommendation: Wrap `_client.messages.create` with `asyncio.wait_for(..., timeout=60.0)` and send user an apology message on timeout.

---

## Sources

### Primary (HIGH confidence)
- `https://platform.claude.com/docs/en/about-claude/models/overview` - Model IDs verified; Haiku 4.5 confirmed as `claude-haiku-4-5-20251001`; Claude 3 Haiku deprecation April 19, 2026 confirmed
- `https://platform.claude.com/docs/en/api/messages` - System parameter format, message structure, max_tokens confirmed
- `https://github.com/anthropics/anthropic-sdk-python` - AsyncAnthropic usage, version 0.84.0 as of Feb 25 2026

### Secondary (MEDIUM confidence)
- Python asyncio docs - `asyncio.create_task` garbage collection behavior; weak reference issue confirmed in CPython issue tracker
- Existing codebase (`bot/database.py`, `bot/handlers/job.py`, `bot/config.py`) - Current architecture, FSM pattern, DB schema

### Tertiary (LOW confidence)
- WebSearch on fire-and-forget task safety - Confirmed by multiple community sources; the task-set pattern is the standard mitigation

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - Model IDs and SDK version verified against official Anthropic docs (Feb 2026)
- Architecture: HIGH - Based on existing codebase patterns (FSM, async handlers) + verified SDK usage
- Pitfalls: MEDIUM - GC pitfall and JSON parsing verified; token overflow and FSM restart scenarios are based on known patterns

**Research date:** 2026-02-26
**Valid until:** 2026-03-26 (30 days; Anthropic API is stable but model deprecation deadline is April 19, 2026)
