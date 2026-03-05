# Roadmap: CV ATS Optimizer Bot

## Overview

Build a private Telegram bot that takes a job vacancy and produces an ATS-optimized PDF CV. The work proceeds in strict dependency order: secure the bot first, then store the master CV, then ingest job descriptions, then run the LLM pipeline, then walk the user through section-by-section approval, and finally deliver the finished PDF.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation** - Bot skeleton with whitelist access control, environment security, and database setup (completed 2026-02-26)
- [x] **Phase 2: CV Management** - Master CV upload, PDF text extraction, and per-user storage (completed 2026-02-26)
- [x] **Phase 3: Job Input** - Job description ingestion via paste or URL scraping with graceful fallback (completed 2026-02-26)
- [x] **Phase 4: LLM Pipeline** - Keyword extraction and ATS-optimized CV rewriting via Claude (completed 2026-02-26)
- [x] **Phase 5: Review Flow** - Section-by-section approval conversation with free-text revision (gap closure in progress) (completed 2026-02-27)
- [x] **Phase 6: PDF Delivery** - ATS-clean PDF generation and delivery to the user in Telegram (completed 2026-03-05)

## Phase Details

### Phase 1: Foundation
**Goal**: A secure, running bot that only admits whitelisted users and persists conversation state across restarts
**Depends on**: Nothing (first phase)
**Requirements**: ACC-01, ACC-02, ACC-03
**Success Criteria** (what must be TRUE):
  1. A non-whitelisted user who messages the bot receives a rejection response and cannot proceed
  2. An admin can add a new user to the whitelist via `/adduser` command without redeploying the bot
  3. The bot starts up, responds to `/start`, and remains responsive after being restarted (conversation state survives)
  4. Usage stats per user (CVs generated count) are accessible to the admin
**Plans**: 2 plans

Plans:
- [x] 01-01-PLAN.md — Project scaffold (requirements, config, database layer)
- [ ] 01-02-PLAN.md — Bot core (middleware, handlers, main.py wiring)

### Phase 2: CV Management
**Goal**: Users can upload their master CV and the bot reliably stores and retrieves its text content per user
**Depends on**: Phase 1
**Requirements**: CVM-01, CVM-02
**Success Criteria** (what must be TRUE):
  1. A user can send a PDF to the bot and receive confirmation that their CV has been stored
  2. A user who uploads a second PDF has their stored CV replaced by the new one
  3. The bot warns the user if PDF text extraction quality is poor (e.g., image-based or table-heavy PDF)
**Plans**: TBD

### Phase 3: Job Input
**Goal**: Users can provide a job description either by pasting text or sending a URL, with automatic scraping and a reliable fallback
**Depends on**: Phase 2
**Requirements**: JOB-01, JOB-02, JOB-03
**Success Criteria** (what must be TRUE):
  1. A user can paste raw job description text and the bot accepts and acknowledges it
  2. A user can send a job posting URL and the bot auto-scrapes the description without the user doing anything extra
  3. When scraping fails (anti-bot block, sign-in wall, empty result), the bot detects this and asks the user to paste the description manually
**Plans**: 2 plans

Plans:
- [ ] 03-01-PLAN.md — Scraper module and database extension (user_jobs table, save/get methods, bot/scraper.py)
- [ ] 03-02-PLAN.md — Job input handlers and main.py wiring (FSM paste/URL/fallback handlers)

### Phase 4: LLM Pipeline
**Goal**: Given a master CV and job description, the bot produces a rewritten CV draft that incorporates ATS keywords with no hallucinated content
**Depends on**: Phase 3
**Requirements**: ATS-01, ATS-02, ATS-03, ATS-04, REW-01, REW-02, REW-03, REW-04
**Success Criteria** (what must be TRUE):
  1. The bot shows extracted ATS keywords from the job description before presenting the rewritten CV
  2. The bot shows keyword match score before and after rewriting so the user can see the improvement
  3. The bot warns the user about keywords it cannot infer from their CV background and asks whether to add them anyway
  4. The rewritten CV contains no invented roles, metrics, or skills not present in the master CV (closed-world constraint holds)
  5. The bot remains responsive during LLM processing (fire-and-forget: it acknowledges immediately and delivers results when ready)
**Plans**: 2 plans

Plans:
- [ ] 04-01-PLAN.md — LLM layer (bot/llm.py, bot/ats_scorer.py, config.py ANTHROPIC_API_KEY)
- [ ] 04-02-PLAN.md — Generate handler and main.py wiring (/generate command, FSM approval flow)

### Phase 5: Review Flow
**Goal**: Users can review the full CV draft and approve or revise each section before finalizing, with state surviving bot restarts
**Depends on**: Phase 4
**Requirements**: REV-01, REV-02, REV-03, REV-04
**Success Criteria** (what must be TRUE):
  1. The bot sends the complete modified CV as text before starting section review
  2. The bot presents each changed section one at a time and waits for explicit approval or feedback
  3. A user who types a free-text comment on a section receives a revised version of only that section and can re-approve
  4. A user can discard the entire draft and restart the rewrite, optionally with new instructions
**Plans**: 3 plans

Plans:
- [ ] 05-01-PLAN.md — LLM rewrite_section helper + complete review handler (ReviewFlow states, section splitting, all handlers)
- [ ] 05-02-PLAN.md — Handoff wiring: generate.py transition + main.py router registration
- [ ] 05-03-PLAN.md — Gap closure: long-message chunking in _send_section (fix TelegramBadRequest crash)

### Phase 6: PDF Delivery
**Goal**: Approved CV content is rendered as an ATS-clean PDF and delivered to the user as a file in Telegram
**Depends on**: Phase 5
**Requirements**: PDF-01, PDF-02, PDF-03
**Success Criteria** (what must be TRUE):
  1. The delivered PDF contains selectable text, uses a single-column layout, and passes basic ATS parsing (no images, no tables for content)
  2. The user receives the PDF as a file attachment directly in the Telegram chat
  3. The PDF filename reflects the job title (e.g., `CV_SeniorEngineer_Google.pdf`)
**Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation | 2/2 | Complete   | 2026-02-26 |
| 2. CV Management | 1/1 | Complete   | 2026-02-26 |
| 3. Job Input | 2/2 | Complete   | 2026-02-26 |
| 4. LLM Pipeline | 4/4 | Complete   | 2026-02-26 |
| 5. Review Flow | 3/3 | Complete   | 2026-02-27 |
| 6. PDF Delivery | 2/2 | Complete   | 2026-03-05 |
