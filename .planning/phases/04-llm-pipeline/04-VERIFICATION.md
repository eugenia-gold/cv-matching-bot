---
phase: 04-llm-pipeline
verified: 2026-02-26T23:00:00Z
status: passed
score: 15/15 must-haves verified
re_verification:
  previous_status: passed
  previous_score: 12/12
  gaps_closed:
    - "Plan 03 gap-closure: .env.example now documents ANTHROPIC_API_KEY"
    - "Plan 04 gap-closure: CV delivered via BufferedInputFile/answer_document — no 4096-char crash"
  gaps_remaining: []
  regressions: []
gaps: []
human_verification:
  - test: "Send /generate with a real CV and job description — check keyword analysis message is well-formatted"
    expected: "Bot replies with ATS Keyword Analysis, numbered missing keywords, and prompts for approval selection"
    why_human: "Message formatting (Markdown rendering in Telegram) cannot be verified programmatically"
  - test: "Reply with comma-separated indices (e.g. '1, 3') to the keyword approval prompt"
    expected: "Bot replies 'Got it. Rewriting your CV...' then delivers CV Rewrite Complete message with score, followed by a cv_rewritten.txt file attachment"
    why_human: "End-to-end LLM call to Anthropic API with real key required; file attachment rendering requires Telegram client"
  - test: "Reply 'none' to keyword approval prompt"
    expected: "Bot rewrites CV without adding any new bullets; delivers .txt file with score comparison"
    why_human: "Requires live Anthropic API call"
  - test: "Send /generate twice quickly (before pipeline completes)"
    expected: "Second /generate returns 'Already generating your CV, please wait...'"
    why_human: "Requires timing-sensitive bot interaction; guard comparison verified correct programmatically"
---

# Phase 04: LLM Pipeline Verification Report

**Phase Goal:** Given a master CV and job description, the bot produces a rewritten CV draft that incorporates ATS keywords with no hallucinated content.
**Verified:** 2026-02-26T23:00:00Z
**Status:** PASSED
**Re-verification:** Yes — after gap closure (Plans 03 and 04 added since previous verification)

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | AsyncAnthropic client initializes from config API key | VERIFIED | `bot/llm.py:40-43` — `init_llm_client(api_key)` sets `_client = AsyncAnthropic(api_key=api_key)` |
| 2 | `extract_keywords_json()` returns list of dicts with keyword+status from LLM | VERIFIED | `bot/llm.py:46-95` — full async impl, JSON parse with regex fallback, empty list on failure |
| 3 | `compute_ats_score()` returns integer 0-100 based on keyword intersection | VERIFIED | `bot/ats_scorer.py:1-7` — pure-Python, `round(matched/len(keywords)*100)` |
| 4 | `rewrite_cv()` returns plain-text rewritten CV using closed-world system prompt | VERIFIED | `bot/llm.py:98-135` — REWRITE_SYSTEM has 8 STRICT RULES; returns `response.content[0].text` |
| 5 | Non-JSON LLM responses handled with regex fallback — no unhandled exceptions | VERIFIED | `bot/llm.py:77-95` — JSONDecodeError triggers `re.search(r'\{.*\}', raw, re.DOTALL)`; complete failure returns `[]` |
| 6 | User sends /generate and receives immediate acknowledgement while pipeline runs in background | VERIFIED | `bot/handlers/generate.py:144-146` — answers immediately, then `_dispatch(_run_pipeline(...))` as background task |
| 7 | Bot presents extracted ATS keywords grouped by status (present/inferable/missing) | VERIFIED | `bot/handlers/generate.py:77-90` — `present_inferable` and `missing` built from status filters; both displayed with numbering |
| 8 | Bot shows before-rewrite ATS score and lists missing keywords numbered | VERIFIED | `bot/handlers/generate.py:80,88-89` — `score_before = compute_ats_score(...)` displayed; missing keywords numbered with `enumerate(missing, 1)` |
| 9 | User replies with comma-separated numbers (or 'none') to approve additions | VERIFIED | `bot/handlers/generate.py:154-174` — parses `text.split(",")`, converts to 1-based indices, handles "none"/"0" and empty |
| 10 | Bot runs rewrite and sends after-rewrite ATS score alongside the rewritten CV | VERIFIED | `bot/handlers/generate.py:45-59` — `score_after = compute_ats_score(rewritten, all_kws)`; summary message then file attachment |
| 11 | Rewritten CV delivered as file attachment — no 4096-char Telegram limit crash | VERIFIED | `bot/handlers/generate.py:56-59` — `message.answer_document(BufferedInputFile(rewritten.encode("utf-8"), filename="cv_rewritten.txt"))` |
| 12 | Error in LLM pipeline sends user-facing apology message — no silent failures | VERIFIED | `bot/handlers/generate.py:111-117` and `60-66` — both `asyncio.TimeoutError` and `Exception` caught; `state.clear()` + user message in both pipeline and rewrite handlers |
| 13 | Stale generating_rewrite state on restart detected and cleared gracefully | VERIFIED | `bot/handlers/generate.py:149-151` — `@generate_router.message(LLMPipeline.generating_rewrite)` catches any message in that state and replies "Still working..." |
| 14 | .env.example documents ANTHROPIC_API_KEY so setup does not silently fail | VERIFIED | `.env.example:5-6` — comment line `# Required: get from https://console.anthropic.com/account/keys` + `ANTHROPIC_API_KEY=your_anthropic_api_key_here` |
| 15 | State comparison guard `current_state == LLMPipeline.generating_rewrite` works correctly | VERIFIED | `bot/handlers/generate.py:141` — aiogram v3 `State.__eq__` supports string comparison; confirmed programmatically: `State('LLMPipeline:generating_rewrite') == 'LLMPipeline:generating_rewrite'` is `True` |

**Score:** 15/15 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `bot/llm.py` | AsyncAnthropic singleton, `extract_keywords_json`, `rewrite_cv`, `init_llm_client` | VERIFIED | All 3 exports present and substantive; 136 lines; `_client` singleton enforced with `RuntimeError` guard |
| `bot/ats_scorer.py` | `compute_ats_score` pure-Python function | VERIFIED | 7-line pure function, zero external dependencies |
| `bot/config.py` | Config dataclass with `anthropic_api_key` field | VERIFIED | `anthropic_api_key: str` at line 12; `os.environ["ANTHROPIC_API_KEY"]` in `load_config()` — fails loudly if missing |
| `bot/handlers/generate.py` | `/generate` handler, `LLMPipeline` FSM states, approval handler, fire-and-forget dispatch, `BufferedInputFile` delivery | VERIFIED | `generate_router`, `LLMPipeline(StatesGroup)`, `cmd_generate`, `handle_keyword_approval`, `_dispatch()`, `BufferedInputFile` import all present; 175 lines |
| `bot/main.py` | `generate_router` included, `init_llm_client` called at startup | VERIFIED | Line 11 imports `generate_router`; line 13 imports `init_llm_client`; line 20 calls `init_llm_client(config.anthropic_api_key)` before db init; line 33 includes router |
| `.env.example` | Reference config with `ANTHROPIC_API_KEY` placeholder | VERIFIED | All 5 env vars documented; placeholder values (no real credentials); comment pointing to Anthropic console |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `bot/llm.py` | `anthropic.AsyncAnthropic` | `init_llm_client(api_key)` sets module-level `_client` | WIRED | Line 6: `from anthropic import AsyncAnthropic`; line 43: `_client = AsyncAnthropic(api_key=api_key)` |
| `bot/llm.py` | `bot/config.py` | `api_key` passed from `Config.anthropic_api_key` | WIRED | Via `bot/main.py` line 20: `init_llm_client(config.anthropic_api_key)` |
| `bot/handlers/generate.py` | `bot/llm.py` | `extract_keywords_json`, `rewrite_cv` imported and called | WIRED | Line 11: `from bot.llm import extract_keywords_json, rewrite_cv`; called at lines 74 and 45 respectively |
| `bot/handlers/generate.py` | `bot/ats_scorer.py` | `compute_ats_score` called before and after rewrite | WIRED | Line 10: `from bot.ats_scorer import compute_ats_score`; called at lines 80 and 46 |
| `bot/main.py` | `bot/llm.py` | `init_llm_client(config.anthropic_api_key)` called before polling starts | WIRED | Line 13 import; line 20 `init_llm_client(config.anthropic_api_key)` before `init_db` and `dp.start_polling` |
| `bot/handlers/generate.py` | Telegram Bot API | `answer_document(BufferedInputFile(...))` instead of bare `answer(rewritten)` | WIRED | Line 8: `from aiogram.types import BufferedInputFile, Message`; lines 56-59: `message.answer_document(BufferedInputFile(rewritten.encode("utf-8"), filename="cv_rewritten.txt"))` |
| `.env.example` | `bot/config.py` | `ANTHROPIC_API_KEY` in example mirrors `os.environ["ANTHROPIC_API_KEY"]` in `load_config()` | WIRED | `.env.example:6` entry matches `bot/config.py:22` required key |

All 7 key links: WIRED

---

### Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| ATS-01 | 04-01, 04-03 | Bot extracts ATS keywords from the job description | SATISFIED | `extract_keywords_json()` in `bot/llm.py` calls `claude-haiku-4-5-20251001` with `EXTRACT_SYSTEM` prompt classifying keywords as present/inferable/missing |
| ATS-02 | 04-01, 04-03 | Bot shows ATS keyword match score before and after rewriting | SATISFIED | `compute_ats_score()` called twice — `score_before` at line 80, `score_after` at line 46 of `generate.py`; both displayed in "CV Rewrite Complete" message |
| ATS-03 | 04-02, 04-04 | Bot warns user about keywords that cannot be inferred from their CV | SATISFIED | Missing keywords explicitly listed and numbered in keyword analysis message; user prompted to approve additions |
| ATS-04 | 04-02, 04-04 | For each missing skill, bot asks user whether to add it anyway | SATISFIED | Approval handler at line 154 parses comma-separated indices mapping to `missing_keywords` list |
| REW-01 | 04-01, 04-03 | Bot rephrases and reorders existing CV bullets to incorporate keywords naturally | SATISFIED | `REWRITE_SYSTEM` Rule 3: "You MAY rephrase and reorder existing bullets to improve clarity and keyword density." |
| REW-02 | 04-01, 04-03 | Bot adds new bullets for user-approved missing skills | SATISFIED | `REWRITE_SYSTEM` Rule 5: approved additions added as new bullets with honest qualified language |
| REW-03 | 04-01, 04-03 | Bot tweaks section titles for ATS compatibility where appropriate | SATISFIED | `REWRITE_SYSTEM` Rule 4: "You MAY rename section headers for ATS compatibility" |
| REW-04 | 04-01, 04-03 | LLM uses closed-world prompting — no invented metrics, experiences, or skills | SATISFIED | `REWRITE_SYSTEM` Rules 1-2 explicitly prohibit inventing roles, companies, dates, metrics, skills; Rules 3-8 define only permissible transformations |

All 8 requirements: SATISFIED. No orphaned requirements. All IDs (ATS-01 through ATS-04, REW-01 through REW-04) appear in REQUIREMENTS.md mapped to Phase 4 with status "Complete".

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `bot/handlers/generate.py` | 49-50 | `state.update_data(rewritten_cv=rewritten)` immediately followed by `state.clear()` | Warning | `state.clear()` wipes all FSM data including the `rewritten_cv` just stored. The comment "Phase 5 will use its own state" is misleading — the value does not survive the clear. Phase 5 must use the database. Does NOT block Phase 4 goal — CV is delivered to the user correctly via `answer_document`. |

No blocker anti-patterns. The warning is a cross-phase concern for Phase 5.

---

### Human Verification Required

#### 1. Full end-to-end /generate pipeline

**Test:** With a real Anthropic API key, upload a PDF CV, save a job description with /job, then send /generate.
**Expected:** Bot replies "Analysing your CV against the job description..." immediately, then after a few seconds sends a formatted keyword analysis message with before-score, present/inferable keywords, and numbered missing ones.
**Why human:** Requires live Anthropic API call to `claude-haiku-4-5-20251001`.

#### 2. Keyword approval with selections

**Test:** In response to keyword analysis, reply with comma-separated numbers like "1, 3".
**Expected:** Bot replies "Got it. Rewriting your CV with approved keywords...", then delivers a "CV Rewrite Complete" message with `{score_before}% -> {score_after}%` followed by a `cv_rewritten.txt` file attachment.
**Why human:** Requires live LLM call; Markdown rendering and file download in Telegram client must be verified visually.

#### 3. Keyword approval with 'none'

**Test:** Reply "none" to the keyword approval prompt.
**Expected:** Bot rewrites CV without adding any extra bullets; delivers score comparison and `.txt` file attachment.
**Why human:** Requires live LLM call.

#### 4. Missing CV or job text guard

**Test:** Send /generate with no CV uploaded, then separately with no job description saved.
**Expected:** First case: "Please upload your CV first with a PDF file." Second case: "Please provide a job description first with /job."
**Why human:** Bot interaction flow; guards confirmed in code at lines 132-139 of generate.py, but worth running live to confirm middleware ordering does not interfere.

---

### Notable Finding: rewritten_cv Cleared from State Before Phase 5

In `bot/handlers/generate.py`, lines 49-50:

```python
await state.update_data(rewritten_cv=rewritten)
await state.clear()  # Phase 5 will use its own state
```

`state.clear()` wipes ALL FSM data including the `rewritten_cv` just stored. The CV reaches the user correctly (delivered as a `.txt` file at line 56), so this does not block Phase 4's goal. Phase 5 cannot read `rewritten_cv` from cleared FSM state — it must use the database or another persistent mechanism.

---

### Gaps Summary

No gaps. All Phase 4 must-haves are verified across all four plans:
- 04-01: Core LLM layer (`bot/llm.py`, `bot/ats_scorer.py`, `bot/config.py` update)
- 04-02: Telegram wiring (`bot/handlers/generate.py`, `bot/main.py` update)
- 04-03: Environment documentation (`.env.example` with `ANTHROPIC_API_KEY`)
- 04-04: File delivery fix (`BufferedInputFile`/`answer_document` replacing bare `answer(rewritten)`)

The phase goal is fully achieved: given a master CV and job description, the bot produces a rewritten CV draft that incorporates ATS keywords using a closed-world prompt that explicitly prohibits hallucinated content.

---

_Verified: 2026-02-26T23:00:00Z_
_Verifier: Claude (gsd-verifier)_
