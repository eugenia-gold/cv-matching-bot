# Phase 5: Review Flow - Research

**Researched:** 2026-02-26
**Domain:** aiogram 3 FSM multi-step review loop, SQLite state persistence, section parsing, LLM section rewrite
**Confidence:** HIGH (based on existing codebase patterns + aiogram 3 official docs)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Section presentation:**
- Fixed 4-section structure: Summary, Work Experience, Skills, Education
- Bot sends each section as a message, then asks "Approve or revise?"
- Section header shown: e.g. "Section 2/4: Work Experience"
- After all sections approved: bot announces "Review complete" and transitions to Phase 6 (PDF delivery)

**Revision loop behavior:**
- User provides free-text feedback on a section → bot rewrites ONLY that section and re-presents it
- Unlimited revision rounds per section — no artificial cap
- Bot does NOT explain what changed; it just shows the new version
- After every rewrite, the same "Approve or revise?" prompt is shown (consistent flow)

**Discard & restart flow:**
- Triggered via explicit command: `/restart` or `/discard`
- Bot asks for confirmation: "Are you sure? This will discard the current draft."
- After confirmation, bot asks: "Any new instructions for the rewrite?" (optional)
- Preserved on restart: master CV + job description
- Wiped on restart: the rewritten draft only

**State persistence:**
- Full review progress stored in the database: which sections are approved, current section index, the rewritten draft text
- `/start` command mid-review: bot detects in-progress review and offers "Resume" or "Discard and start over"
- On resume: bot shows progress summary — e.g. "You approved 2/4 sections. Resuming at Work Experience."

### Claude's Discretion

- Exact database schema for storing section approval state
- FSM state design for the review loop
- Exact wording of bot messages (section prompts, confirmations, resume summary)
- How rewritten CV sections are parsed/split from the full draft text

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| REV-01 | Bot sends full modified CV as text preview before section-by-section approval begins | Rewritten CV already stored in FSM data after Phase 4; send as text message (short) or document (long) at review start |
| REV-02 | Bot walks user through each changed section for explicit sign-off | FSM state `ReviewFlow.reviewing_section` with `current_section_index` in state data; handler loops through SECTIONS list |
| REV-03 | User can type free-text comments on a section; bot revises and re-presents that section | LLM `rewrite_section()` call on feedback text; stay in same FSM state until user approves |
| REV-04 | User can discard the draft and restart the rewrite with new instructions | `/restart` or `/discard` command handled at any `ReviewFlow.*` state; confirm flow using `ReviewFlow.confirming_discard`; on confirm clear draft from FSM data and re-enter Phase 4 pipeline |
</phase_requirements>

---

## Summary

Phase 5 implements a multi-step section review loop on top of the existing aiogram 3 FSM + SQLiteStorage infrastructure already in place. The rewritten CV produced by Phase 4 is stored in `state.update_data(rewritten_cv=...)` before `state.clear()` is called. The critical gap is that Phase 4 currently calls `state.clear()` after delivering the document, wiping FSM data. Phase 5 must either (a) not call `state.clear()` at the end of Phase 4 and instead transition directly into the review FSM state, or (b) store the rewritten CV in the app database before clearing so review can start from DB.

The review loop itself is straightforward with aiogram 3 FSM: a `ReviewFlow` StatesGroup with states for normal section review, awaiting revision feedback, and awaiting discard confirmation. Section splitting is the only non-trivial problem: the plain-text CV produced by the LLM needs to be split into the 4 fixed sections. A regex/header-match approach is recommended since the LLM is already instructed to use standard section headers.

State persistence across bot restarts is fully covered by the existing `SQLiteStorage` backend (aiogram-fsm-sqlitestorage). All FSM data including the full rewritten draft, current section index, and approval flags survives restarts automatically without any extra database schema.

**Primary recommendation:** Use aiogram 3 FSM state data (SQLiteStorage-backed) as the sole persistence layer for review progress. Add `review_db` methods to `Database` only for the final "complete" transition signal; do not duplicate CV draft storage in app.db since FSM storage already persists it.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| aiogram | 3.25.0 (pinned) | Telegram bot framework, FSM, routing | Already in use; established pattern |
| aiogram-fsm-sqlitestorage | 1.0.0 (pinned) | SQLite-backed FSM storage (survives restarts) | Already in use; solves persistence requirement |
| aiosqlite | >=0.20.0 | Async SQLite for app DB | Already in use |
| anthropic | >=0.40.0 | LLM for per-section rewrite | Already in use via `llm.py` |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| re (stdlib) | — | Regex-based CV section splitting | Splitting plain-text CV by section headers |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| FSM data for review progress | app.db `user_reviews` table | FSM storage is already restart-safe; duplicating in app.db adds schema complexity with no benefit |
| Regex header splitting | LLM-assisted parsing | LLM splitting is slower and costs tokens; regex is fast and reliable when LLM is prompted to use standard headers |

**Installation:** No new packages required — all dependencies are already in `requirements.txt`.

---

## Architecture Patterns

### Recommended Project Structure

```
bot/
├── handlers/
│   ├── generate.py    # Phase 4 — must NOT call state.clear() at end; transitions to ReviewFlow
│   └── review.py      # NEW — Phase 5 review handler (review_router)
├── llm.py             # Add rewrite_section() function
└── main.py            # Include review_router
```

### Pattern 1: FSM State Transitions from Phase 4 into Phase 5

**What:** Phase 4 (`generate.py`) ends by setting `ReviewFlow.reviewing_section` state instead of calling `state.clear()`. The rewritten CV and section index are stored via `state.update_data()`.

**When to use:** Always — this is the only handoff from Phase 4 to Phase 5.

**Example:**
```python
# In generate.py _do_rewrite_and_deliver — MODIFIED for Phase 5
await state.update_data(
    rewritten_cv=rewritten,
    sections=split_cv_into_sections(rewritten),   # dict with 4 keys
    current_section_index=0,
    approved_sections=[],
    pending_new_instructions=None,
)
await state.set_state(ReviewFlow.reviewing_section)
await _send_section(message, state)   # send first section immediately
```

### Pattern 2: ReviewFlow StatesGroup Design

```python
class ReviewFlow(StatesGroup):
    reviewing_section     = State()   # waiting for "approve" or feedback text
    confirming_discard    = State()   # waiting for yes/no on discard
    awaiting_new_instructions = State()  # waiting for optional new instructions after discard confirm
```

### Pattern 3: Section Review Handler

**What:** Single handler on `ReviewFlow.reviewing_section` that branches on message text. "Approve" (case-insensitive) or "ok" → advance index. Anything else → treat as revision feedback.

```python
@review_router.message(ReviewFlow.reviewing_section)
async def handle_section_review(message: Message, state: FSMContext, db) -> None:
    text = (message.text or "").strip().lower()
    if text in ("approve", "ok", "yes", "approved"):
        await _approve_current_section(message, state, db)
    else:
        await _request_section_revision(message, state)
```

### Pattern 4: Discard Command at Any Review State

**What:** `/restart` or `/discard` command is handled regardless of which `ReviewFlow` sub-state the user is in, by registering the handler with `StateFilter(ReviewFlow)` (matches any state in the group).

```python
from aiogram.filters import Command, StateFilter

@review_router.message(StateFilter(ReviewFlow), Command("restart", "discard"))
async def cmd_discard(message: Message, state: FSMContext) -> None:
    await state.set_state(ReviewFlow.confirming_discard)
    await message.answer(
        "Are you sure? This will discard the current draft.\n"
        "Reply 'yes' to confirm or 'no' to continue reviewing."
    )
```

### Pattern 5: /start Mid-Review Resume Detection

**What:** The existing `common.py` `/start` handler must check current FSM state. If user is in `ReviewFlow.*`, offer resume or discard.

```python
# In common.py or review.py — intercept /start during review
@review_router.message(StateFilter(ReviewFlow), Command("start"))
async def cmd_start_mid_review(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    approved = len(data.get("approved_sections", []))
    sections = data.get("sections", {})
    total = len(sections)
    section_names = list(sections.keys())
    current_idx = data.get("current_section_index", 0)
    current_name = section_names[current_idx] if current_idx < total else "done"
    await message.answer(
        f"You have a review in progress.\n"
        f"Approved {approved}/{total} sections. Currently at: {current_name}.\n\n"
        "Type 'resume' to continue or /discard to start over."
    )
```

### Pattern 6: Section Splitting

**What:** Split plain-text CV into 4 sections using regex on common header variants. Returns `dict[str, str]` with keys `summary`, `experience`, `skills`, `education`.

```python
import re

SECTION_PATTERNS = {
    "summary": re.compile(r"(?i)^(summary|profile|objective|professional summary)[^\n]*$", re.MULTILINE),
    "experience": re.compile(r"(?i)^(experience|work experience|professional experience|employment)[^\n]*$", re.MULTILINE),
    "skills": re.compile(r"(?i)^(skills|technical skills|core competencies|competencies)[^\n]*$", re.MULTILINE),
    "education": re.compile(r"(?i)^(education|academic background|qualifications)[^\n]*$", re.MULTILINE),
}

def split_cv_into_sections(cv_text: str) -> dict[str, str]:
    """
    Split plain-text CV into 4 sections.
    Returns dict with keys: summary, experience, skills, education.
    Missing sections get empty string.
    """
    ...
```

### Pattern 7: Per-Section LLM Rewrite

**What:** New `rewrite_section()` function in `llm.py` takes the section text and user feedback and returns revised section text only.

```python
async def rewrite_section(section_name: str, section_text: str, feedback: str) -> str:
    """Revise a single CV section based on user feedback. Returns revised section text only."""
    ...
```

### Anti-Patterns to Avoid

- **Calling `state.clear()` in Phase 4 before Phase 5 starts:** Wipes rewritten CV from FSM data. Remove `state.clear()` from `_do_rewrite_and_deliver` and replace with `state.set_state(ReviewFlow.reviewing_section)`.
- **Storing rewritten CV in app.db again:** FSM storage already persists it; double storage creates sync issues.
- **Using global variables for review progress:** Not restart-safe; always use FSM data.
- **Registering `/discard` handler only on `reviewing_section` state:** User might be in `confirming_discard` or `awaiting_new_instructions` — use `StateFilter(ReviewFlow)` to catch all.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| State persistence across restarts | Custom DB table for in-progress review | FSM storage (SQLiteStorage) | Already integrated; restart-safe by design |
| Command matching | Custom text parsing for `/restart` | `Command("restart", "discard")` aiogram filter | Handles prefix, case, bot@username suffixes |
| State-scoped command handling | Manual state checks in every handler | `StateFilter(ReviewFlow)` | aiogram 3 native; cleaner, no if-branches |

**Key insight:** The hard part of this phase (state persistence across restarts) is already solved by the existing SQLiteStorage setup. The remaining work is purely handler logic and section parsing.

---

## Common Pitfalls

### Pitfall 1: Phase 4 `state.clear()` Wipes Review Data

**What goes wrong:** `_do_rewrite_and_deliver` currently calls `await state.clear()` after delivering the document. When Phase 5 is added this call wipes the rewritten CV before review can start.

**Why it happens:** Phase 4 was written to be self-contained; it didn't know about Phase 5.

**How to avoid:** Remove `state.clear()` from Phase 4 delivery. Replace with `state.set_state(ReviewFlow.reviewing_section)` and store section data. Only call `state.clear()` when review completes or is discarded.

**Warning signs:** Review state is empty / `state.get_data()` returns `{}` on entering review.

### Pitfall 2: Section Splitting Failure

**What goes wrong:** LLM output uses unexpected header variants; regex finds zero splits; all content ends up in one "section".

**Why it happens:** LLM is instructed to output plain text only — headers are text, not markdown. Header naming varies.

**How to avoid:** Test `split_cv_into_sections()` with real LLM output. Implement graceful fallback: if fewer than 4 sections found, treat whole CV text as one section (still completes the review loop). Log a warning.

**Warning signs:** `len(sections) < 4` at parse time.

### Pitfall 3: `/start` Command Not Caught Mid-Review

**What goes wrong:** The existing `common_router` `/start` handler fires because `common_router` is registered last, but it doesn't check FSM state, so it ignores that review is in progress.

**Why it happens:** Handler registration order matters in aiogram 3 — first matching handler wins. `review_router` must be registered before `common_router` in `main.py`.

**How to avoid:** Register `review_router` in `main.py` before `common_router`. Add a `/start`-scoped handler inside `review_router` using `StateFilter(ReviewFlow)`.

**Warning signs:** `/start` during review resets user without offering resume.

### Pitfall 4: Discard Confirmation State Stuck

**What goes wrong:** User types `/discard`, bot asks for confirmation, user ignores it. Later any message is treated as "yes/no" to discard rather than review feedback.

**Why it happens:** Bot is stuck in `confirming_discard` state.

**How to avoid:** In `confirming_discard` handler, only accept "yes"/"no". On "no", return to `reviewing_section` and re-send the current section. Add `/discard` as a second trigger that re-shows the confirmation prompt.

### Pitfall 5: Section Index Out of Bounds After Resume

**What goes wrong:** After restart, `current_section_index` equals 4 (all approved) but code tries to access `sections[4]`.

**Why it happens:** Race condition or double-increment bug.

**How to avoid:** Always check `current_section_index < len(sections)` before accessing. If all approved, call `_finish_review()` directly.

---

## Code Examples

### Full ReviewFlow StatesGroup

```python
# bot/handlers/review.py
from aiogram.fsm.state import State, StatesGroup

class ReviewFlow(StatesGroup):
    reviewing_section         = State()
    confirming_discard        = State()
    awaiting_new_instructions = State()
```

### Sending Current Section

```python
SECTION_LABELS = {
    "summary": "Summary",
    "experience": "Work Experience",
    "skills": "Skills",
    "education": "Education",
}
SECTION_ORDER = ["summary", "experience", "skills", "education"]

async def _send_section(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    sections = data["sections"]
    idx = data["current_section_index"]
    key = SECTION_ORDER[idx]
    label = SECTION_LABELS[key]
    text = sections[key]
    total = len(SECTION_ORDER)
    await message.answer(
        f"Section {idx + 1}/{total}: {label}\n\n{text}\n\n"
        "Type *approve* to accept this section, or send your feedback to revise it.",
        parse_mode="Markdown",
    )
```

### Approving a Section

```python
async def _approve_current_section(message: Message, state: FSMContext, db) -> None:
    data = await state.get_data()
    idx = data["current_section_index"]
    approved = data.get("approved_sections", [])
    approved.append(SECTION_ORDER[idx])
    next_idx = idx + 1

    if next_idx >= len(SECTION_ORDER):
        # All sections approved
        await state.update_data(approved_sections=approved, current_section_index=next_idx)
        await state.clear()
        await message.answer(
            "Review complete. Generating your final CV PDF..."
        )
        # TODO Phase 6: trigger PDF generation
    else:
        await state.update_data(approved_sections=approved, current_section_index=next_idx)
        await _send_section(message, state)
```

### Section Rewrite on Feedback

```python
async def _request_section_revision(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    idx = data["current_section_index"]
    key = SECTION_ORDER[idx]
    sections = data["sections"]
    feedback = message.text or ""

    await message.answer("Revising this section...")
    revised = await rewrite_section(key, sections[key], feedback)

    sections[key] = revised
    await state.update_data(sections=sections)
    await _send_section(message, state)
```

### Registering review_router in main.py

```python
# main.py — add after generate_router, before common_router
from bot.handlers.review import review_router
...
dp.include_router(generate_router)
dp.include_router(review_router)   # NEW — must precede common_router
dp.include_router(common_router)
```

### Delivering Full CV at Review Start (REV-01)

```python
# Called before _send_section() at start of review
async def _send_full_cv_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    rewritten = data["rewritten_cv"]
    if len(rewritten) <= 4000:
        await message.answer(f"Here is your full rewritten CV:\n\n{rewritten}")
    else:
        await message.answer_document(
            BufferedInputFile(rewritten.encode("utf-8"), filename="cv_draft.txt"),
            caption="Full rewritten CV draft. Now let's review each section.",
        )
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| MemoryStorage (lost on restart) | SQLiteStorage (persistent) | aiogram 3 ecosystem | Review state survives bot restarts automatically |
| Manual DB tables for conversation progress | FSM data (state.update_data) | aiogram 3 | No extra schema needed for review progress |

**Deprecated/outdated:**
- aiogram 2 pattern of `dp.register_message_handler(...)`: not used in this project; all handlers use decorators with filters.

---

## Open Questions

1. **How does Phase 6 get triggered after review completes?**
   - What we know: Phase 6 handles PDF generation; it hasn't been implemented yet.
   - What's unclear: Whether Phase 6 will be triggered by a direct function call, a state transition, or a command.
   - Recommendation: At review completion, call `state.clear()` and send a "Review complete" message. Add a `# TODO Phase 6` comment at the transition point. Phase 6 will hook in here.

2. **Section splitting fallback when LLM output doesn't use standard headers**
   - What we know: LLM is instructed to output plain text only; header naming not strictly enforced.
   - What's unclear: How reliably the LLM uses recognizable section headers.
   - Recommendation: Implement regex splitting with a broad pattern list. Add a fallback that treats the entire text as one "Full CV" pseudo-section if splitting fails, so review flow still works.

3. **`/restart` with new instructions re-entering Phase 4**
   - What we know: After discard confirmed and new instructions captured, the pipeline must re-run.
   - What's unclear: Whether `_run_pipeline` (generate.py) can be called from review.py without circular import.
   - Recommendation: Extract `_run_pipeline` into a shared module (`bot/pipeline.py`) callable from both `generate.py` and `review.py`.

---

## Validation Architecture

> nyquist_validation not set in config.json — skipping this section (no `workflow.nyquist_validation` key found).

---

## Sources

### Primary (HIGH confidence)
- aiogram 3 official docs — FSM StatesGroup, FSMContext, `state.set_state`, `state.update_data`, `state.get_data`, `state.clear`: https://docs.aiogram.dev/en/latest/dispatcher/finite_state_machine/index.html
- aiogram 3 official docs — Command filter, StateFilter: https://docs.aiogram.dev/en/latest/dispatcher/filters/command.html
- Existing codebase (`bot/handlers/generate.py`, `bot/database.py`, `bot/main.py`, `bot/llm.py`) — verified current patterns

### Secondary (MEDIUM confidence)
- aiogram 3 official docs — Filtering events, StateFilter usage: https://docs.aiogram.dev/en/latest/dispatcher/filters/index.html

### Tertiary (LOW confidence)
- None

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new dependencies; all libraries already in requirements.txt and working
- Architecture: HIGH — patterns derived directly from existing codebase and official aiogram 3 FSM docs
- Pitfalls: HIGH — `state.clear()` conflict is verified from reading Phase 4 source; others are structural deductions
- Section splitting: MEDIUM — regex approach is standard but LLM header variance is unknown without live testing

**Research date:** 2026-02-26
**Valid until:** 2026-03-28 (stable libraries; aiogram 3 API is stable)
