---
phase: 04-llm-pipeline
plan: 01
subsystem: llm-pipeline
tags: [llm, anthropic, ats, keyword-extraction, cv-rewriting]
dependency_graph:
  requires: []
  provides: [llm-client, ats-scorer, keyword-extraction, cv-rewriting]
  affects: [04-02-handler]
tech_stack:
  added: [anthropic>=0.40.0]
  patterns: [AsyncAnthropic singleton, closed-world prompt, JSON regex fallback]
key_files:
  created:
    - bot/llm.py
    - bot/ats_scorer.py
  modified:
    - bot/config.py
    - requirements.txt
key_decisions:
  - "[04-01] AsyncAnthropic singleton initialized once via init_llm_client(); RuntimeError raised if called before init"
  - "[04-01] extract_keywords_json uses regex fallback on JSONDecodeError before returning []"
  - "[04-01] rewrite_cv raises TimeoutError to caller rather than catching it — handler decides UX response"
  - "[04-01] anthropic>=0.40.0 added to requirements.txt (was missing)"
metrics:
  duration: 2 min
  completed: "2026-02-26"
  tasks_completed: 2
  files_changed: 4
---

# Phase 04 Plan 01: LLM Pipeline Core Summary

**One-liner:** AsyncAnthropic singleton with keyword extraction (JSON+regex fallback), pure-Python ATS scoring, and closed-world CV rewriting using claude-haiku-4-5.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Extend Config with ANTHROPIC_API_KEY | df21e65 | bot/config.py |
| 2 | Create bot/llm.py and bot/ats_scorer.py | c5395fe | bot/llm.py, bot/ats_scorer.py, requirements.txt |

## Verification Results

All success criteria met:
- Config loads ANTHROPIC_API_KEY from env (KeyError if missing)
- bot/llm.py and bot/ats_scorer.py import without error
- compute_ats_score('Python developer with Django', ['Python', 'Django', 'Rust']) == 67 (verified)
- extract_keywords_json and rewrite_cv defined as async functions
- Closed-world REWRITE_SYSTEM prompt present with all 8 STRICT RULES

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added missing anthropic package to requirements.txt**
- Found during: Task 2 verification
- Issue: `ModuleNotFoundError: No module named 'anthropic'` — anthropic was not in requirements.txt
- Fix: Added `anthropic>=0.40.0` to requirements.txt and installed package
- Files modified: requirements.txt
- Commit: c5395fe

## Self-Check: PASSED

- bot/llm.py: EXISTS
- bot/ats_scorer.py: EXISTS
- bot/config.py: MODIFIED (anthropic_api_key field added)
- Commits df21e65, c5395fe: FOUND in git log
