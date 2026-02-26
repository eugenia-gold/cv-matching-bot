# Feature Research

**Domain:** ATS CV Optimization Tool (Telegram Bot)
**Researched:** 2026-02-26
**Confidence:** MEDIUM-HIGH (ecosystem well-documented; specific Telegram bot UX patterns from training data)

## Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist. Missing these = product feels incomplete.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Job description ingestion (URL or paste) | Entry point for every optimization run | MEDIUM | URL scraping is best-effort; LinkedIn actively blocks bots — paste fallback is essential. Glassdoor also has restrictions. |
| Keyword extraction from JD | Core purpose of the tool — users expect to know what ATS looks for | MEDIUM | Extract hard skills, soft skills, and repeated phrases. Modern ATS uses NLP not exact match, but exact terminology from JD still matters most. Target 15-25 keywords. |
| Master CV storage per user | Users need their base CV persisted; re-uploading every time is friction | LOW | PDF-only. Store extracted text + original file. One CV per user per project spec. |
| ATS-optimized CV draft generation | The primary output — rewritten bullets, reordered content, added keywords | HIGH | LLM rewriting must stay close to original to avoid "over-optimization" flags. Strategy: rephrase bullets, inject keywords naturally, adjust summary section (most ATS-weighted). |
| Full CV preview before final output | Users must see the whole result before committing to it | LOW | Send as Telegram message(s) — plain text or formatted markdown. Long CVs may need chunking due to Telegram 4096-char message limit. |
| Section-by-section approval | Fine-grained control; users don't want to accept/reject entire CV at once | MEDIUM | Bot sends one section at a time with inline keyboard (Approve / Edit / Regenerate). Requires conversation state management. |
| User comment + bot revision | Users need to correct specific bullets or rewordings | MEDIUM | Accept free-text feedback per section. Re-call LLM with diff context. |
| Final PDF generation | Deliverable format for job applications | MEDIUM | Must produce selectable text (not image-based) for ATS to parse. Clean single-column layout. WeasyPrint (HTML+CSS→PDF) or ReportLab. |
| Whitelist-based access control | Security gate — prevents unauthorized use | LOW | Check Telegram user ID against hardcoded or config-driven list at message handler level. |

### Differentiators (Competitive Advantage)

Features that set the product apart. Not required, but valuable.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| "Minimal change" rewriting strategy | Unlike generic AI rewriters, preserves the user's voice and real experiences — reduces AI-detection risk and sounds authentic | HIGH | LLM prompt engineering: instruct model to keep as much original phrasing as possible, only inject/adjust keywords where natural. Diff original vs rewritten to show what changed. |
| Keyword coverage report alongside draft | Users understand exactly which JD keywords are present and which are missing before approving | MEDIUM | Post-generation: run keyword matching, show a summary ("8/12 key terms found"). Helps user decide whether to approve or request changes. |
| Inline diff view of what changed | Users can see exactly what the bot modified vs their original text | MEDIUM | Show original bullet vs rewritten bullet side-by-side in Telegram. Requires storing original extracted text per section. |
| Scrape fallback with smart detection | Gracefully detect when scraping fails and ask for paste — rather than crashing or returning empty results | LOW | Detect HTTP errors, empty content, or login-walls. Return helpful Telegram message explaining why paste is needed. |
| Per-run CV versioning (audit trail) | User can retrieve previous optimized CVs for jobs they applied to | MEDIUM | Store each final approved CV (as PDF or JSON) keyed by timestamp + job title snippet. Out of scope for v1 but natural v1.x addition. |
| ATS score estimate before and after | Shows measurable improvement — motivates users and validates the tool works | HIGH | Requires implementing a local keyword-match scoring heuristic (simulate simple ATS behavior). Avoid over-promising — frame as estimate, not ground truth. |

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem good but create problems.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Pixel-perfect PDF replica of original CV | Users want their design preserved | ATS systems penalize complex layouts (columns, tables, graphics). The whole point is an ATS-friendly output. Preserving design fights the core goal. | Use a clean single-column ATS-safe template. Tell users upfront the output template is intentional. |
| Aggressive keyword stuffing | Higher keyword density = better ATS score naively | Modern ATS systems (Workday, Greenhouse, Lever) use NLP and penalize unnatural repetition. Recruiters also spot stuffed resumes and reject them. Score ceiling at ~75% before stuffing triggers. | Natural keyword integration: inject once per section where contextually appropriate. |
| Multiple CV versions per user | Users with different career tracks want separate masters | Adds state complexity, confusing UX ("which CV is being used?"), and out-of-scope for personal tool | One master CV. User re-uploads when they want to update their master. |
| Cover letter generation | Natural companion feature | Scope creep. Different NLP task, different template, different approval flow. Dilutes focus for v1. | Explicit out-of-scope. Add in v2 once CV flow is stable. |
| Real-time ATS simulation against specific systems (Workday, Taleo) | Users want certainty | Requires reverse-engineering proprietary ATS internals — impossible accurately. Creates false confidence. | Provide keyword match score as estimate only. Frame as "increases chances," not "guarantees pass." |
| Public signup / user auth system | Scale the tool | Complete architectural shift. Personal tool premise is lightweight whitelist. Auth adds sessions, DB schema changes, email flows. | Keep whitelist. If scaling needed, that's a v3 rebuild decision. |
| Word/docx CV input | Some users have docx | PDF is the universal standard for submitted CVs. Adding docx requires another parsing library (python-docx) and increases format edge cases. | PDF only. Users can convert docx→PDF before uploading (free tools exist). |

## Feature Dependencies

```
[Master CV Upload + Storage]
    └──requires──> [PDF Text Extraction]
                       └──enables──> [LLM CV Draft Generation]

[Job Description Ingestion]
    ├──URL path──> [Web Scraping] ──fallback──> [Paste Input]
    └──enables──> [Keyword Extraction]
                       └──enhances──> [LLM CV Draft Generation]

[LLM CV Draft Generation]
    └──enables──> [Full CV Preview]
                       └──enables──> [Section-by-Section Approval]
                                          └──enables──> [User Comment + Revision]
                                                             └──enables──> [Final PDF Generation]

[Keyword Coverage Report] ──enhances──> [Section-by-Section Approval]
[Inline Diff View] ──enhances──> [Section-by-Section Approval]

[Whitelist Access Control] ──gates──> [all features]
```

### Dependency Notes

- **PDF Text Extraction requires Master CV Upload:** No extraction without a file — bot must prompt for upload if no CV stored.
- **Keyword Extraction requires JD Ingestion:** Must have JD text before extracting keywords. Scraping failure must be handled before extraction can proceed.
- **Section-by-Section Approval requires Full CV Preview:** User should see the whole CV first to set context, then go section by section.
- **Final PDF Generation requires completed Approval:** Must not generate PDF until all sections are approved (or user explicitly skips remaining sections).
- **Keyword Coverage Report enhances Approval:** Best shown after draft generation, before section approval starts — gives user an overall picture.

## MVP Definition

### Launch With (v1)

Minimum viable product — what's needed to validate the concept.

- [ ] Whitelist access control — security gate, must be first
- [ ] Master CV upload (PDF) + storage per user — without this nothing works
- [ ] Job description ingestion: URL scrape with paste fallback — core input
- [ ] Keyword extraction from JD — informs the rewrite
- [ ] LLM CV draft generation (minimal-change strategy) — primary output
- [ ] Full CV preview as Telegram message — user sees the result
- [ ] Section-by-section approval with comment-driven revision — control flow
- [ ] Final PDF generation (clean ATS-safe single-column template) — deliverable
- [ ] Scrape failure detection + graceful fallback message — reliability

### Add After Validation (v1.x)

Features to add once core is working.

- [ ] Keyword coverage report (X/Y keywords matched) — add when users ask "did it work?"
- [ ] Inline diff view (original bullet vs rewritten) — add when users complain about not knowing what changed
- [ ] Per-run CV archive (retrieve previous outputs) — add when users re-apply to same company

### Future Consideration (v2+)

Features to defer until product-market fit is established.

- [ ] ATS score estimate (before/after) — complex to implement accurately; needs calibration against real ATS behavior
- [ ] Cover letter generation — different scope, different flow
- [ ] Multiple CV versions per user — only if users have genuinely different career tracks
- [ ] Support for additional job boards beyond LinkedIn/Glassdoor scraping — driven by user demand

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Whitelist access control | HIGH | LOW | P1 |
| Master CV upload + storage | HIGH | LOW | P1 |
| JD ingestion (URL + paste fallback) | HIGH | MEDIUM | P1 |
| Keyword extraction | HIGH | MEDIUM | P1 |
| LLM CV draft generation | HIGH | HIGH | P1 |
| Full CV preview | HIGH | LOW | P1 |
| Section-by-section approval + revision | HIGH | MEDIUM | P1 |
| Final PDF generation | HIGH | MEDIUM | P1 |
| Keyword coverage report | MEDIUM | MEDIUM | P2 |
| Inline diff view | MEDIUM | MEDIUM | P2 |
| Per-run CV archive | MEDIUM | LOW | P2 |
| ATS score estimate | MEDIUM | HIGH | P3 |
| Cover letter generation | LOW | HIGH | P3 |

**Priority key:**
- P1: Must have for launch
- P2: Should have, add when possible
- P3: Nice to have, future consideration

## Competitor Feature Analysis

| Feature | Jobscan | Resume Worded | Teal / Kickresume | Our Bot Approach |
|---------|---------|---------------|-------------------|-----------------|
| Keyword matching | Hard skills + soft skills match against JD | Yes, with ATS parsing analysis | Yes | Extract from JD, integrate into rewrite |
| ATS score | 1-100% match score | Relevancy score (aim 85%+) | Yes | Keyword coverage % as proxy (v1.x) |
| Section analysis | Yes, ATS-specific tips | 30+ recruiter criteria | Yes | Section-by-section approval in Telegram |
| User approval flow | No (automated output) | No (automated output) | Limited drag-and-drop | Full conversational approval — key differentiator |
| Platform | Web app | Web app | Web app | Telegram (zero install, mobile-first) |
| PDF output | Download from web | Download from web | Download from web | Delivered directly in Telegram chat |
| Access model | Freemium SaaS | Freemium SaaS | Freemium SaaS | Private whitelist (no cost, no signup) |

**Key insight:** No major competitor offers a conversational approval flow inside a chat interface. Most are web apps that produce automated output with no section-level human-in-the-loop control. The Telegram + section-by-section revision model is the genuine differentiator.

## Technical Notes on Key Features

### PDF Text Extraction
- **Recommended:** `pdfplumber` (best layout-aware extraction) or `pymupdf` (fast, high quality)
- **Avoid:** `pdfminer` directly (not actively maintained; use `pdfminer.six` if needed)
- **Risk:** Multi-column CV layouts, tables in PDFs, image-based PDFs (scanned) — these produce garbled or empty text. Must detect and warn user.

### Keyword Extraction Strategy
- Extract noun phrases and technical terms from JD (spaCy or LLM-based)
- Identify terms appearing 2+ times in JD — highest weight
- Categorize: hard skills (technologies, tools, certifications), soft skills, action verbs, domain terms
- Target 15-25 keywords for integration — within ATS safe range

### LLM Rewriting Strategy
- Prompt must emphasize: preserve factual content, preserve user's voice, minimal rewording, add missing keywords only where contextually natural
- Inject keywords into: professional summary (most ATS-weighted), skills section, bullet points where relevant
- Do NOT add experience or achievements that are not in the original CV — fabrication risk
- Post-generation validation: check that no new factual claims were introduced

### ATS-Safe PDF Generation
- Single-column layout only — columns cause left-to-right ATS parsing failures
- No tables for main content (ATS often skips table content)
- Selectable text (not image-based) — critical for ATS to read
- Standard fonts: Arial, Calibri, or Times New Roman
- Section headers must be standard: "Experience," "Education," "Skills" — not creative alternatives
- **Recommended library:** WeasyPrint (HTML+CSS template → PDF) — easier template iteration than ReportLab

### Conversation State (Telegram)
- Must track per-user state: which section is pending approval, accumulated approved sections, original vs rewritten per section
- State can be in-memory for MVP (single process), but needs persistence (Redis or SQLite) for reliability across restarts

## Sources

- [Jobscan — ATS scoring and keyword matching features](https://www.jobscan.co/)
- [Resume Worded — 30+ criteria scoring methodology](https://resumeworded.com/resume-scanner)
- [Best ATS Optimization Tools 2026 review](https://bestjobsearchapps.com/articles/en/best-ats-optimization-tools-2026-top-picks-reviews-guides-to-beat-ats-filters)
- [ATS Resume Optimization Ultimate 2025 Guide — keyword density, placement strategy](https://blog.theinterviewguys.com/ats-resume-optimization/)
- [ATS Resume Keywords — what actually works 2026](https://uppl.ai/ats-resume-keywords/)
- [Jobscan — keyword stuffing penalties and detection](https://www.jobscan.co/blog/resume-keyword-stuffing/)
- [Rewrite AI Resume to Pass ATS — LLM rewriting risks](https://hastewire.com/blog/rewrite-ai-resume-to-pass-ats-and-ai-checks-expert-guide)
- [LinkedIn anti-scraping restrictions 2025](https://scrapeops.io/websites/linkedin/how-to-scrape-linkedin/)
- [Python PDF extractors comparison 2025](https://onlyoneaman.medium.com/i-tested-7-python-pdf-extractors-so-you-dont-have-to-2025-edition-c88013922257)
- [WeasyPrint vs ReportLab for PDF generation](https://dev.to/claudeprime/generate-pdfs-in-python-weasyprint-vs-reportlab-ifi)
- [Teal AI resume builder — section-based rewriting approach](https://www.tealhq.com/tools/resume-builder)
- [Kickresume AI Resume Rewriter](https://www.kickresume.com/en/ai-resume-rewrite/)

---
*Feature research for: ATS CV Optimization Telegram Bot*
*Researched: 2026-02-26*
