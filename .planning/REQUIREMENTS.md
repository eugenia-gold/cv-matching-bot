# Requirements: CV ATS Optimizer Bot

**Defined:** 2026-02-26
**Core Value:** A job applicant sends a vacancy link and gets back an ATS-optimized PDF CV — without manually editing their CV for every application.

## v1 Requirements

### Access Control

- [x] **ACC-01**: Only whitelisted Telegram user IDs can interact with the bot
- [x] **ACC-02**: Admin can add users to whitelist via `/adduser` command without redeploying
- [x] **ACC-03**: Bot tracks and reports usage stats per user (CVs generated)

### CV Management

- [x] **CVM-01**: User can upload a master CV as PDF; bot stores it per user
- [x] **CVM-02**: User can replace their stored CV by uploading a new PDF

### Job Input

- [x] **JOB-01**: User can paste job description text directly into chat
- [x] **JOB-02**: User can send a job URL; bot attempts to auto-scrape the job description
- [x] **JOB-03**: If scraping fails, bot asks user to paste the job description manually

### ATS Analysis

- [x] **ATS-01**: Bot extracts ATS keywords from the job description
- [x] **ATS-02**: Bot shows ATS keyword match score before and after rewriting
- [x] **ATS-03**: Bot warns user about keywords that cannot be inferred from their CV background
- [x] **ATS-04**: For each missing skill, bot asks user whether to add it anyway (enabling future skill expansion beyond master CV)

### CV Rewriting

- [x] **REW-01**: Bot rephrases and reorders existing CV bullets to incorporate keywords naturally
- [x] **REW-02**: Bot adds new bullets for user-approved missing skills
- [x] **REW-03**: Bot tweaks section titles for ATS compatibility where appropriate
- [x] **REW-04**: LLM uses closed-world prompting — no invented metrics, experiences, or skills

### Review Flow

- [x] **REV-01**: Bot sends full modified CV as text preview before section-by-section approval begins
- [x] **REV-02**: Bot walks user through each changed section for explicit sign-off
- [x] **REV-03**: User can type free-text comments on a section; bot revises and re-presents that section
- [x] **REV-04**: User can discard the draft and restart the rewrite with new instructions

### PDF Delivery

- [x] **PDF-01**: Bot generates ATS-clean PDF (single-column, selectable text, standard template)
- [x] **PDF-02**: Bot sends the final PDF as a file attachment in Telegram
- [x] **PDF-03**: PDF filename includes job title (e.g. `CV_SeniorEngineer_Google.pdf`)

## v2 Requirements

### Enhanced Review

- **V2-REV-01**: Diff view showing exactly what changed (old text → new text) per section
- **V2-REV-02**: "Show keywords highlighted" mode in preview

### Scraping

- **V2-JOB-01**: Detection and messaging for which job sites support auto-scrape vs require paste

### Output

- **V2-PDF-01**: Multiple template options for PDF output
- **V2-PDF-02**: Cover letter generation for the same job posting

### Analytics

- **V2-ACC-01**: Per-user history of generated CVs with job titles and dates

## Out of Scope

| Feature | Reason |
|---------|--------|
| Public / open signup | Personal tool for small group; auth complexity not worth it for v1 |
| Preserving original PDF layout | Using clean ATS template is better for ATS systems and simpler to implement |
| Multiple CV versions per user | One master CV per user keeps UX simple; v2 if needed |
| Cover letter generation | Focused on CV only for v1 |
| Mobile app / web UI | Telegram is the interface; no separate frontend |
| Real-time ATS scoring API | Proprietary ATS systems are black boxes; keyword matching is sufficient |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| ACC-01 | Phase 1 | Complete |
| ACC-02 | Phase 1 | Complete |
| ACC-03 | Phase 1 | Complete |
| CVM-01 | Phase 2 | Complete |
| CVM-02 | Phase 2 | Complete |
| JOB-01 | Phase 3 | Complete |
| JOB-02 | Phase 3 | Complete |
| JOB-03 | Phase 3 | Complete |
| ATS-01 | Phase 4 | Complete |
| ATS-02 | Phase 4 | Complete |
| ATS-03 | Phase 4 | Complete |
| ATS-04 | Phase 4 | Complete |
| REW-01 | Phase 4 | Complete |
| REW-02 | Phase 4 | Complete |
| REW-03 | Phase 4 | Complete |
| REW-04 | Phase 4 | Complete |
| REV-01 | Phase 5 | Complete |
| REV-02 | Phase 5 | Complete |
| REV-03 | Phase 5 | Complete |
| REV-04 | Phase 5 | Complete |
| PDF-01 | Phase 6 | Complete |
| PDF-02 | Phase 6 | Complete |
| PDF-03 | Phase 6 | Complete |

**Coverage:**
- v1 requirements: 23 total
- Mapped to phases: 23
- Unmapped: 0 ✓

---
*Requirements defined: 2026-02-26*
*Last updated: 2026-02-26 after initial definition*
