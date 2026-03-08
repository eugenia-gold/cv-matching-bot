# CV Match — AI-Powered Resume Optimizer Bot

<!-- GitHub repo description: Telegram bot that analyzes job descriptions, scores your CV match, and rewrites it for ATS — built with Claude API and Python -->

A Telegram bot that takes your master CV and a job description, identifies the keyword gaps, and rewrites your resume to maximize ATS match — with you approving every change.

---

## Why This Exists

Job applicants face a cold reality: most resumes are rejected by Applicant Tracking Systems before a human ever reads them. The fix is straightforward — align your CV's language with the job description's keywords — but doing it manually for every application is tedious and error-prone.

Existing tools (Jobscan, Resume Worded) score your match but leave the rewriting to you. And they're web apps — another tab, another login, another workflow to interrupt your job search flow. This bot lives where the job search already happens: in a messaging app, on your phone, while you're scrolling through listings. Send a job URL, get back an optimized CV as a PDF. Every change is shown to you for approval before the final document is generated — the AI rewrites, but you stay in control.

---

## How It Works

```
You                              Bot                           Claude API
 │                                │                                │
 ├── Upload master CV (PDF) ────→ │                                │
 │                                ├── Extract text (PyMuPDF) ────→ │
 │                                ├── Store per-user (SQLite)      │
 │                                │                                │
 ├── Send job URL or paste ─────→ │                                │
 │                                ├── Scrape job description ────→ │
 │                                ├── Extract ATS keywords ──────→ │
 │                                ├── Rewrite CV sections ───────→ │
 │                                │                                │
 │  ←── Full CV preview ─────────┤                                │
 │  ←── Section 1: approve/edit? ┤                                │
 ├── ✅ Approve ────────────────→ │                                │
 │  ←── Section 2: approve/edit? ┤                                │
 ├── ✏️ "Make it more concise" ──→ │                                │
 │                                ├── Revise with feedback ──────→ │
 │  ←── Section 2 (revised) ─────┤                                │
 ├── ✅ Approve ────────────────→ │                                │
 │         ...                    │                                │
 │  ←── 📄 Final ATS-safe PDF ───┤                                │
```

### The 3-Step Pipeline

1. **Extract & Analyze** — PyMuPDF parses your PDF into structured text. The job description is scraped from URL (Playwright for JS-rendered pages like LinkedIn) or accepted as pasted text. Claude extracts the ATS-relevant keywords from the job posting.

2. **Rewrite with Constraints** — Claude rewrites your CV sections to integrate missing keywords, following a strict rule: only use information already present in your master CV. No fabricated skills, no invented metrics, no hallucinated experience. The prompt enforces a closed-world assumption — the AI restructures and re-phrases, it doesn't create.

3. **Review & Approve** — You see every rewritten section side-by-side with the original via Telegram inline keyboards. Approve, request changes with free-text feedback ("make the second bullet more specific"), or reject. Only approved sections make it into the final PDF.

---

## Key Design Decisions

### Section-by-section approval, not batch output

Web-based competitors give you a rewritten CV as a single document — take it or leave it. This bot breaks the output into sections (summary, experience entries, skills, education) and lets you approve each one independently. This matters because AI rewrites are inconsistent: one section might be perfect while another introduces awkward phrasing. Granular control builds trust and produces a better result.

### Paste-first, scrape-second

LinkedIn and Glassdoor actively block scrapers. Rather than building a fragile scraping pipeline as the primary path, the bot treats pasted job text as the default and URL scraping as a convenience. When scraping fails (and it will), the bot detects the failure (short response, login page content) and immediately prompts for paste — no dead ends.

### Closed-world prompting against hallucination

The biggest risk in AI-assisted CV writing is the LLM inventing experience you don't have. Every prompt includes explicit instructions: "Only use facts, skills, and metrics from the source CV. If a required keyword cannot be matched to existing experience, skip it." The section-by-section review is the second safety net — you catch anything the prompt constraints missed.

### Fire-and-forget async architecture

LLM calls take 5-30 seconds. In a Telegram bot, blocking the event loop means every user waits. The bot acknowledges immediately ("Processing your job description..."), dispatches the LLM pipeline as an `asyncio.create_task()`, and delivers results via `bot.send_message()` when ready. The handler returns instantly; the bot stays responsive.

---

## Architecture

```
src/
├── bot/
│   ├── handlers/           # One file per conversation flow
│   │   ├── cv_upload.py    # Master CV PDF upload + extraction
│   │   ├── job_input.py    # URL scrape or paste job description
│   │   ├── review.py       # Section-by-section approval loop
│   │   └── common.py       # /start, /help, error handlers
│   ├── middleware/
│   │   └── auth.py         # Whitelist access control
│   ├── states.py           # FSM state definitions
│   └── keyboards.py        # Inline keyboard builders
├── services/
│   ├── cv_service.py       # PDF parse, store, retrieve
│   ├── llm_service.py      # Claude API: keyword extraction + CV rewrite
│   ├── pdf_service.py      # WeasyPrint: final ATS-clean PDF render
│   ├── scraper_service.py  # URL scraping with failure detection
│   └── job_service.py      # Pipeline orchestrator
├── db/
│   ├── models.py           # Table definitions
│   └── queries.py          # All DB access functions
├── config.py               # Environment-based settings
└── main.py                 # Entry point: Dispatcher + storage setup
```

### Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| Bot framework | aiogram 3 (async) | Native FSM support for multi-step conversations; built-in middleware chain |
| LLM | Claude Haiku 4.5 | Best cost-to-capability ratio for text rewriting (~$0.04/month at typical usage) |
| PDF extraction | PyMuPDF + pymupdf4llm | Fastest Python PDF parser; markdown output preserves structure for LLM input |
| PDF generation | WeasyPrint | HTML/CSS template approach makes ATS-clean single-column layouts simple |
| Job scraping | Playwright + stealth / httpx fallback | Only option for JS-rendered job boards; httpx handles static pages |
| Persistence | SQLite + Redis | SQLite for user data and CV storage; Redis for FSM state that survives restarts |

---

## Product Learnings

### The conversation UI is the product differentiator

Most CV optimization tools are web forms: upload, wait, download. The Telegram conversation format turns a batch process into an interactive dialogue. Users ask "can you make the summary shorter?" in the same way they'd ask a friend reviewing their resume. This human-in-the-loop pattern — AI drafts, human refines via natural language feedback — is more effective than either fully manual editing or fully automated output.

### Scraping is a feature, not a foundation

Early design assumed URL scraping was the primary input path. After testing against LinkedIn, Glassdoor, and Indeed — all of which block or degrade automated access — the architecture flipped. Paste is now the first-class input; scraping is a convenience that works for some job boards. Detecting scraping failure (response too short, contains "sign in", HTTP 403) and gracefully prompting for paste is more important than making scraping reliable.

### PDF quality is a two-sided problem

Extracting text from uploaded CVs and generating clean output PDFs are both harder than expected. Complex CV layouts (multi-column, tables, embedded images) produce garbled text extraction. The solution is validation: check extracted text length and structure before sending to the LLM, and offer a paste fallback for users with problematic PDFs. On the output side, ATS compatibility means deliberately simple formatting — single column, standard fonts, no graphics — which is the opposite of what most CV templates look like.

### LLM cost at personal scale is effectively zero

Claude Haiku 4.5 processes a full CV rewrite (keyword extraction + section-by-section rewriting) for under $0.01 per run. At 5 users running 2-3 optimizations per week, monthly LLM cost is ~$0.04. This changes the product calculus entirely: you can afford to run multiple revision passes per section, offer unlimited feedback loops, and never worry about usage limits.

---

## Quick Start

```bash
git clone <repo-url>
cd cv-match-bot
pip install -r requirements.txt
cp .env.example .env
# Set ANTHROPIC_API_KEY, TELEGRAM_BOT_TOKEN, ALLOWED_USER_IDS in .env
python -m src.main
```

Send `/start` to your bot on Telegram, upload a PDF CV, then send a job description URL or paste the text.

---

## Built With

- Python 3.12
- [aiogram 3](https://docs.aiogram.dev/) — async Telegram bot framework with FSM
- [Anthropic Claude API](https://docs.anthropic.com/) — Haiku 4.5 for keyword extraction and CV rewriting
- [PyMuPDF](https://pymupdf.readthedocs.io/) — PDF text extraction
- [WeasyPrint](https://weasyprint.org/) — PDF generation from HTML/CSS templates
- [Playwright](https://playwright.dev/python/) — JS-rendered page scraping
- SQLite + Redis — persistence and conversation state