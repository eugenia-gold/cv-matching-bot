# CV ATS Optimizer Bot

## What This Is

A personal Telegram bot that takes a job vacancy (URL or pasted description) and produces a tailored, ATS-optimized version of a user's master CV. The bot extracts keywords from the job description, rewrites the CV to incorporate them while staying as close to the original as possible, walks the user through section-by-section approval, and delivers a final clean PDF.

Designed for a small whitelist of users (each with their own uploaded master CV).

## Core Value

A job applicant sends a vacancy link and gets back an ATS-optimized PDF CV — without manually editing their CV for every application.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] User can send a job URL (LinkedIn, Glassdoor, others) or paste job description text
- [ ] Bot scrapes job URL automatically, falls back to asking user to paste if scraping fails
- [ ] Bot extracts ATS keywords from the job description
- [ ] User can upload their master CV (PDF); bot stores it per user
- [ ] Bot generates an ATS-optimized CV draft by: rephrasing bullets, reordering bullets, adding new bullets, and tweaking section titles
- [ ] Bot sends full CV preview as text for review
- [ ] Bot walks user through section-by-section approval
- [ ] User can comment and bot updates accordingly
- [ ] After full approval, bot generates final PDF using a clean ATS-friendly template
- [ ] Bot sends final PDF back to the user in Telegram
- [ ] Whitelist of allowed Telegram users (small group, each with own stored CV)

### Out of Scope

- Public multi-user access / signup flow — keeping it private/whitelist for now
- Preserving original PDF visual layout — using a clean standard template instead
- Multiple CV versions per user — one master CV per user
- Cover letter generation — focused on CV only for v1

## Context

- Target users: the owner + a few friends, all job-seeking
- Input sources: LinkedIn, Glassdoor, and other job boards (scrape attempted, paste as fallback)
- CV format: user uploads PDF; bot extracts text, modifies it, regenerates as clean PDF
- Review flow: full CV preview first → section-by-section approval → final PDF
- Hosting: undecided; design should support both VPS and serverless deployment

## Constraints

- **Platform**: Telegram Bot API — all interaction happens in Telegram chat
- **CV input**: PDF upload only (no Word/docx)
- **Output**: Clean ATS-friendly PDF template (not pixel-perfect replica of original)
- **Access**: Whitelist-based, small group — no public auth system needed
- **Scraping**: Best-effort URL scraping; graceful fallback to manual paste

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| PDF-only CV input | User's master CV is PDF; simplifies ingestion | — Pending |
| Clean template for output | ATS-friendly, consistent look; not replicating original layout | — Pending |
| Section-by-section approval | Gives user fine-grained control without overwhelming them | — Pending |
| Whitelist access | Personal tool for small group; avoids auth complexity | — Pending |
| URL scrape + paste fallback | Best UX while handling anti-scraping restrictions | — Pending |

---
*Last updated: 2026-02-26 after initialization*
