---
phase: 04-llm-pipeline
verified: 2026-02-26T22:15:00Z
status: passed
score: 12/12 must-haves verified
re_verification: false
gaps: []
human_verification:
  - test: "Send /generate with a real CV and job description — check keyword analysis message is well-formatted and ATS score is displayed"
    expected: "Bot replies with ATS Keyword Analysis, numbered missing keywords, and prompts for approval selection"
    why_human: "Message formatting (Markdown rendering in Telegram) cannot be verified programmatically"
  - test: "Reply with comma-separated indices (e.g. '1, 3') to the keyword approval prompt — check rewritten CV is delivered"
    expected: "Bot replies with 'CV Rewrite Complete' message showing before/after ATS score, then sends full rewritten CV text"
    why_human: "End-to-end LLM call to Anthropic API with real key required; cannot simulate without live credentials"
  - test: "Reply 'none' to keyword approval prompt"
    expected: "Bot rewrites CV without adding any new bullets, delivers rewritten text with score comparison"
    why_human: "Requires live Anthropic API call"
  - test: "Send /generate twice quickly (before pipeline completes)"
    expected: "Second /generate returns 'Already generating your CV, please wait...'"
    why_human: "Requires timing-sensitive bot interaction"
---

# Phase 04: LLM Pipeline Verification Report

**Phase Goal:** Build the LLM pipeline — keyword extraction, ATS scoring, CV rewriting — and wire it into the Telegram bot via the /generate command with keyword approval flow.
**Verified:** 2026-02-26T22:15:00Z
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | AsyncAnthropic client initializes from config API key | VERIFIED | `bot/llm.py:40-43` — `init_llm_client(api_key)` sets `_client = AsyncAnthropic(api_key=api_key)` |
| 2 | `extract_keywords_json()` returns list of dicts with keyword+status from LLM | VERIFIED | `bot/llm.py:46-95` — full async impl with JSON parse + regex fallback + empty list on failure |
| 3 | `compute_ats_score()` returns integer 0-100 based on keyword intersection | VERIFIED | `bot/ats_scorer.py:1-7` — pure-Python, correct `round(matched/len(keywords)*100)` |
| 4 | `rewrite_cv()` returns plain-text rewritten CV using closed-world system prompt | VERIFIED | `bot/llm.py:98-135` — REWRITE_SYSTEM has 8 STRICT RULES, returns `response.content[0].text` |
| 5 | Non-JSON LLM responses handled with regex fallback — no unhandled exceptions | VERIFIED | `bot/llm.py:77-95` — JSONDecodeError triggers `re.search(r'\{.*\}', raw, re.DOTALL)`, complete failure returns `[]` |
| 6 | User sends /generate and receives immediate acknowledgement while pipeline runs in background | VERIFIED | `bot/handlers/generate.py:141-143` — answers immediately, then `_dispatch(_run_pipeline(...))` as background task |
| 7 | Bot presents extracted ATS keywords grouped by status (present/inferable/missing) | VERIFIED | `bot/handlers/generate.py:73-88` — `present_inferable` list built from status filter, `missing` list built separately and displayed with numbers |
| 8 | Bot shows before-rewrite ATS score and lists missing keywords numbered | VERIFIED | `bot/handlers/generate.py:77,84-87` — `score_before = compute_ats_score(...)` displayed, missing keywords numbered with `enumerate(missing, 1)` |
| 9 | User replies with comma-separated numbers (or 'none') to approve additions | VERIFIED | `bot/handlers/generate.py:151-171` — parses `text.split(",")`, converts to 1-based indices, handles "none"/"0" and empty |
| 10 | Bot runs rewrite and sends after-rewrite ATS score alongside the rewritten CV text | VERIFIED | `bot/handlers/generate.py:45-56` — `score_after = compute_ats_score(rewritten, all_kws)` then two `message.answer()` calls |
| 11 | Error in LLM pipeline sends user-facing apology message — no silent failures | VERIFIED | `bot/handlers/generate.py:108-114` — both `asyncio.TimeoutError` and generic `Exception` caught with `state.clear()` and user message |
| 12 | Stale generating_rewrite state on restart detected and cleared gracefully | VERIFIED | `bot/handlers/generate.py:146-148` — `@generate_router.message(LLMPipeline.generating_rewrite)` catches any message in that state and replies "Still working..." |

**Score:** 12/12 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `bot/llm.py` | AsyncAnthropic singleton, `extract_keywords_json`, `rewrite_cv`, `init_llm_client` | VERIFIED | All 3 exports present and substantive; `_client` singleton enforced with `RuntimeError` guard |
| `bot/ats_scorer.py` | `compute_ats_score` pure-Python function | VERIFIED | 7-line pure function, no external deps |
| `bot/config.py` | Config dataclass with `anthropic_api_key` field | VERIFIED | `anthropic_api_key: str` field at line 12; `os.environ["ANTHROPIC_API_KEY"]` in `load_config()` (fails loudly if missing) |
| `bot/handlers/generate.py` | `/generate` handler, `LLMPipeline` FSM states, approval handler, fire-and-forget dispatch | VERIFIED | `generate_router`, `LLMPipeline(StatesGroup)`, `cmd_generate`, `handle_keyword_approval`, `_dispatch()` all present |
| `bot/main.py` | `generate_router` included, `init_llm_client` called at startup | VERIFIED | Lines 11,13 import both; line 20 calls `init_llm_client(config.anthropic_api_key)` before db init; line 33 includes router |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `bot/llm.py` | `anthropic.AsyncAnthropic` | `init_llm_client(api_key)` sets module-level `_client` | WIRED | Line 6: `from anthropic import AsyncAnthropic`; line 43: `_client = AsyncAnthropic(api_key=api_key)` |
| `bot/llm.py` | `bot/config.py` | `api_key` passed from `Config.anthropic_api_key` | WIRED | Verified via `bot/main.py` line 20: `init_llm_client(config.anthropic_api_key)` |
| `bot/handlers/generate.py` | `bot/llm.py` | `extract_keywords_json`, `rewrite_cv` imported and called in `_run_pipeline` / `_do_rewrite_and_deliver` | WIRED | Line 11: `from bot.llm import extract_keywords_json, rewrite_cv`; called at lines 71 and 45 respectively |
| `bot/handlers/generate.py` | `bot/ats_scorer.py` | `compute_ats_score` called before and after rewrite | WIRED | Line 10: `from bot.ats_scorer import compute_ats_score`; called at lines 77 and 46 |
| `bot/main.py` | `bot/llm.py` | `init_llm_client(config.anthropic_api_key)` called before polling starts | WIRED | Line 13: import; line 20: `init_llm_client(config.anthropic_api_key)` before `init_db` and `dp.start_polling` |

All 5 key links: WIRED

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| ATS-01 | 04-01 | Bot extracts ATS keywords from the job description | SATISFIED | `extract_keywords_json()` in `bot/llm.py` calls claude-haiku with `EXTRACT_SYSTEM` prompt |
| ATS-02 | 04-01 | Bot shows ATS keyword match score before and after rewriting | SATISFIED | `compute_ats_score()` called twice — `score_before` at line 77, `score_after` at line 46 of generate.py; both displayed in final message |
| ATS-03 | 04-02 | Bot warns user about keywords that cannot be inferred from their CV | SATISFIED | Missing keywords explicitly listed and numbered; user prompted to approve additions |
| ATS-04 | 04-02 | For each missing skill, bot asks user whether to add it anyway | SATISFIED | Approval handler at line 151 parses comma-separated indices mapping to `missing_keywords` list |
| REW-01 | 04-01 | Bot rephrases and reorders existing CV bullets to incorporate keywords naturally | SATISFIED | REWRITE_SYSTEM Rule 3: "You MAY rephrase and reorder existing bullets..." |
| REW-02 | 04-01 | Bot adds new bullets for user-approved missing skills | SATISFIED | REWRITE_SYSTEM Rule 5: approved additions added as new bullets with honest qualified language |
| REW-03 | 04-01 | Bot tweaks section titles for ATS compatibility where appropriate | SATISFIED | REWRITE_SYSTEM Rule 4: "You MAY rename section headers for ATS compatibility" |
| REW-04 | 04-01 | LLM uses closed-world prompting — no invented metrics, experiences, or skills | SATISFIED | REWRITE_SYSTEM Rules 1-2 explicitly prohibit inventing roles, companies, dates, metrics, skills |

All 8 requirements: SATISFIED. No orphaned requirements found.

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `bot/handlers/generate.py` | 50 | `await state.clear()` called before final `message.answer()` calls | Info | `state.clear()` at line 50 wipes FSM data, but `rewritten_cv` was just stored via `state.update_data(rewritten_cv=rewritten)` at line 49 — then `state.clear()` removes it. Phase 5 cannot read `rewritten_cv` from state after clear. SUMMARY claims "rewritten CV text stored in FSM state for Phase 5" but the clear happens immediately after update. |

**Severity assessment:** Warning — does not block Phase 4 goal (CV is still sent to user via `message.answer(rewritten)` at line 56), but the claim that Phase 5 can read `rewritten_cv` from state is incorrect. Phase 5 must use a different mechanism (database or re-compute).

---

### Human Verification Required

#### 1. Full end-to-end /generate pipeline

**Test:** With a real Anthropic API key, upload a PDF CV, save a job description with /job, then send /generate.
**Expected:** Bot replies with "Analysing your CV..." immediately, then after a few seconds sends a formatted keyword analysis message showing present/inferable keywords and numbered missing ones.
**Why human:** Requires live Anthropic API call to claude-haiku-4-5-20251001.

#### 2. Keyword approval with selections

**Test:** In response to keyword analysis, reply with comma-separated numbers like "1, 3".
**Expected:** Bot acknowledges, then delivers "CV Rewrite Complete" with `{score_before}% -> {score_after}%` and the full rewritten CV text.
**Why human:** Requires live LLM call; Markdown rendering in Telegram client must be verified visually.

#### 3. Keyword approval with 'none'

**Test:** Reply "none" to the keyword approval prompt.
**Expected:** Bot rewrites CV without adding any extra bullets, delivers score comparison and rewritten text.
**Why human:** Requires live LLM call.

#### 4. Missing CV or job text guard

**Test:** Send /generate with no CV uploaded, then with no job description saved.
**Expected:** First case: "Please upload your CV first with a PDF file." Second case: "Please provide a job description first with /job."
**Why human:** Bot interaction flow; straightforward but worth confirming guards fire in order.

---

### Notable Finding: rewritten_cv State Cleared Before Phase 5 Can Use It

In `bot/handlers/generate.py`, lines 49-50:

```python
await state.update_data(rewritten_cv=rewritten)
await state.clear()  # Phase 5 will use its own state
```

`state.clear()` wipes ALL FSM data, including the `rewritten_cv` just stored. The comment says "Phase 5 will use its own state" but the value will not survive the clear. The SUMMARY.md for Plan 02 states "Rewritten CV text stored in FSM state (rewritten_cv key) for Phase 5 PDF delivery" — this is incorrect. Phase 5 must store the rewritten CV in the database or another persistent mechanism, not read it from cleared FSM state. This is a cross-phase concern, not a Phase 4 goal blocker.

---

### Gaps Summary

No gaps. All Phase 4 must-haves are verified. The notable finding about `rewritten_cv` being cleared from state is a forward-compatibility concern for Phase 5, not a Phase 4 goal failure — the CV is correctly delivered to the user in Phase 4.

---

_Verified: 2026-02-26T22:15:00Z_
_Verifier: Claude (gsd-verifier)_
