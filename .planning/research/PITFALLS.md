# Domain Pitfalls

**Domain:** Telegram Bot + LLM Pipeline for ATS CV Optimization
**Researched:** 2026-02-26
**Confidence:** MEDIUM-HIGH (Telegram API limits HIGH, LLM/scraping MEDIUM, state management HIGH)

---

## Critical Pitfalls

Mistakes that cause rewrites or fundamental rearchitecting.

---

### Pitfall 1: Webhook Timeout on LLM Processing

**What goes wrong:** When using Telegram webhook mode, Telegram requires the webhook endpoint to respond within ~5 seconds. LLM calls to generate or rewrite a CV section take 10-60 seconds. If the handler awaits the LLM response before returning HTTP 200, Telegram retries the webhook repeatedly — the bot processes the same message multiple times and users see nothing until a timeout error appears.

**Why it happens:** Developers treat LLM calls like fast DB queries and block the webhook handler waiting for completion.

**Consequences:** Duplicate processing, user confusion from repeated outputs, bot appears frozen, Telegram blacklists the webhook after repeated failures.

**Prevention:**
- Acknowledge the webhook immediately (return HTTP 200 within 1-2 seconds)
- Dispatch LLM work to an async background task (asyncio background tasks, Celery, or a task queue)
- Send results to the user via a separate Telegram API call after completion
- Use polling mode during development to avoid webhook complexity; switch to webhooks with async background workers in production

**Detection:** User sends message → bot is silent for 30+ seconds → user resends → bot replies twice. Also look for Telegram retry logs in webhook logs.

**Phase:** Phase 1 (bot scaffolding). Establish the async dispatch pattern from day one — retrofitting it is painful.

---

### Pitfall 2: LLM Hallucination of CV Content

**What goes wrong:** The LLM invents job titles, company names, metrics ("increased revenue by 40%"), skills, or dates that were not in the user's master CV. Because the output looks polished and plausible, users miss fabrications during review. The user submits a fraudulent CV.

**Why it happens:** Generic "rewrite this CV for this job" prompts give the model latitude to invent. LLMs are optimized to produce fluent, confident text — not to stay strictly within provided source material.

**Consequences:** User sends fabricated CV to employers. Detected in interviews, background checks, or via ATS verification. Reputational damage to the user and the tool.

**Prevention:**
- Prompt explicitly: "Only use information from the master CV provided below. Do not add skills, achievements, or experiences not present in the source. Do not invent metrics."
- Use a two-step approach: (1) extract structured data from the master CV, (2) rewrite using only that structured data as a closed-world source
- Show the user the diff between original and rewritten sections — not just the rewrite — so fabrications are visible
- Add a system message that lists explicit prohibitions: no invented numbers, no new employers, no new roles
- Consider a post-generation validation pass: extract all named entities from the output and verify each is present in the source CV

**Detection:** Section contains a metric ("50% improvement") not present in any form in the master CV. Job title differs from original. Company names appear that the user never worked at.

**Phase:** Phase 2 (LLM pipeline). Bake constraints into initial prompt design. Do not iterate toward safety — start safe.

---

### Pitfall 3: Conversation State Lost on Bot Restart

**What goes wrong:** State stored only in memory (a Python dict on the bot process) is wiped when the bot restarts, deploys, or crashes. A user mid-way through section-by-section CV approval loses all progress and the bot has no idea what state they were in. The user must start over; the bot may send confused responses trying to continue from an unknown state.

**Why it happens:** In-memory state is the path of least resistance when building the first prototype.

**Consequences:** Users lose work. Multi-step approval flow breaks at the worst time (after LLM generation has already happened, wasting API credits). Difficult to debug because failures are non-deterministic.

**Prevention:**
- Persist conversation state to a database from the start (SQLite for single-server; Redis or PostgreSQL for scalability)
- Use a state machine pattern: store `(user_id, state_enum, pending_data)` as a row
- On bot startup, reload all active conversation states from the database
- `python-telegram-bot`'s `ConversationHandler` has built-in `persistence` support via `PicklePersistence` or custom backends — use it

**Detection:** Bot restarts → users in mid-flow get no response or get an "unexpected command" error.

**Phase:** Phase 1 (bot scaffolding). Choose persistence backend before writing conversation handlers.

---

### Pitfall 4: PDF Parsing Fails on Complex CV Layouts

**What goes wrong:** The user's master CV is a multi-column PDF, uses tables for layout, or contains a design-heavy template. Text extraction produces garbled output: columns are interleaved, bullet points lose their association with job entries, section headers are merged with content. The LLM receives corrupted input and rewrites a garbled CV.

**Why it happens:** PDFs are a display format, not a data format. Standard text-extraction libraries read line-by-line without understanding layout columns or table cells.

**Consequences:** LLM-generated CV contains mismatched bullets under wrong jobs. Silent failure — the pipeline continues but the output is nonsense. User may not notice until reviewing the final PDF.

**Prevention:**
- Test extraction with 5-10 real-world CV PDFs before committing to a parser
- Use `pymupdf4llm` (fastest with good markdown output) or `marker-pdf` (best structure preservation but 100x slower) — avoid `pdfminer` alone for complex layouts
- After extraction, validate structure heuristically: does the text contain recognizable section headers (Experience, Education, Skills)? Are there at least N paragraphs?
- If extraction quality is low, fall back to asking the user to paste their CV as text, or prompt them to re-export from Word as a simpler PDF
- Scanned/image-based PDFs (no selectable text) require OCR — detect this case by checking if extracted text length is near zero despite a non-trivial file size

**Detection:** Extracted text from a 2-page CV is < 200 characters, or contains obviously merged text like `"2018-2020Acme CorpSoftware Engineer"`.

**Phase:** Phase 1 or 2. Test PDF extraction as a standalone step before wiring it to the LLM.

---

### Pitfall 5: Job URL Scraping Fails Silently for LinkedIn and Glassdoor

**What goes wrong:** LinkedIn and Glassdoor employ aggressive anti-bot measures: Imperva/Incapsula, TLS fingerprinting, CAPTCHA, login walls, and behavioral analysis. A simple `requests.get()` call returns a login page or 403, not the job description. If this failure is not handled, the LLM receives the login page HTML as "job description" and generates a nonsense CV.

**Why it happens:** Developers test scraping on public job boards that lack heavy protection, then discover LinkedIn/Glassdoor are different in production.

**Consequences:** LLM receives a Cloudflare error page or login wall HTML as its job description input. Generated CV is either garbage or the LLM refuses to process it. User is confused.

**Prevention:**
- Do not make scraping LinkedIn/Glassdoor reliably work a hard requirement — it is increasingly infeasible without paid scraping infrastructure
- Design the fallback as first-class behavior: if scraping fails (non-200 status, content length < 500 chars, content contains "sign in" / "log in"), immediately ask the user to paste the job description
- Make the fallback UX clean: "I couldn't read that URL automatically. Please paste the job description text below."
- For best-effort scraping, use Playwright in headless mode with stealth plugins — but accept this will still break frequently
- Consider a simple heuristic whitelist: attempt scraping only for domains known to be accessible without login

**Detection:** Scraped content contains "Sign in", "Log in", "403 Forbidden", or is under 200 characters.

**Phase:** Phase 1 (job input handling). Implement the fallback flow before the scraping logic — not after.

---

### Pitfall 6: Telegram File Size Limits Blocking PDF Delivery

**What goes wrong:** The standard Telegram Bot API limits file uploads (sending) to 50 MB. For generated CV PDFs this is unlikely to be hit, but incoming CV uploads from users are also limited. More critically, the standard API limits file downloads (receiving files sent by the bot's server) to 20 MB. If the generated PDF exceeds this (unlikely but possible with embedded fonts), delivery fails with an opaque error.

**Why it happens:** Developers assume Telegram handles files of any size without reading the API limits.

**Consequences:** Bot fails to send the final PDF silently or throws a cryptic exception. User receives no PDF after waiting through the full pipeline.

**Prevention:**
- Keep generated PDFs lean: use standard ATS-friendly fonts (no embedded custom fonts), minimal images, no background graphics
- Validate incoming CV PDF size before processing: reject files over 10 MB with a user-facing message (standard PDFs are 100KB-2MB)
- If larger file support is needed in the future, use the local Bot API server (raises limit to 2 GB), but this adds infrastructure complexity
- Always check `sendDocument` response for errors; do not assume success

**Detection:** `sendDocument` returns a `Request Entity Too Large` error or the bot silently fails to deliver the final PDF.

**Phase:** Phase 3 (PDF generation and delivery). Test PDF delivery with the actual output before calling the feature complete.

---

## Moderate Pitfalls

---

### Pitfall 7: Telegram Rate Limits Causing 429 Errors During Section Review

**What goes wrong:** During section-by-section CV approval, the bot sends multiple messages in quick succession (one per section). At more than 1 message/second to the same chat, Telegram returns `429 Too Many Requests` with a `retry_after` field. If not handled, messages are dropped or errors are raised.

**Prevention:**
- Rate-limit outgoing messages: add a small delay (0.5-1 second) between sequential messages sent to the same chat
- Implement exponential backoff when a 429 is received: read `retry_after` from the error and wait accordingly
- Consolidate short messages: send multiple CV sections in one message if the content is small enough (Telegram message limit is 4096 characters)

**Phase:** Phase 2 (section review flow).

---

### Pitfall 8: Concurrent Updates Breaking ConversationHandler State

**What goes wrong:** `python-telegram-bot`'s `ConversationHandler` is not thread/coroutine-safe when `concurrent_updates=True`. If a user sends two messages in rapid succession, two handlers run concurrently and the state machine transitions become unpredictable.

**Prevention:**
- Set `concurrent_updates=False` when using `ConversationHandler` (this is the default but easy to accidentally override)
- If concurrency is needed for performance across multiple users, use per-user locks rather than global concurrent updates

**Phase:** Phase 1 (bot scaffolding).

---

### Pitfall 9: LLM Output Exceeds Telegram Message Character Limit

**What goes wrong:** A full CV rewrite can easily exceed Telegram's 4096 character message limit. Sending an oversized message causes an API error and the user sees nothing.

**Prevention:**
- Always chunk long text outputs into 4000-character segments (leave headroom for formatting)
- Implement a `send_long_message(chat_id, text)` utility that splits on paragraph boundaries, not mid-sentence
- For the full CV preview, send as a document (text file) instead of a message if content exceeds one page

**Phase:** Phase 2 (LLM pipeline output).

---

### Pitfall 10: No User Isolation in Data Storage

**What goes wrong:** User A's master CV is accessible by the bot handler when processing User B's request because the storage lookup uses an incorrectly scoped key or a shared file path. With a whitelist of trusted users this is a low-probability but high-embarrassment bug.

**Prevention:**
- Always key storage by `user_id` (Telegram's unique per-user integer) — never by username, which can be changed
- Use the Telegram `user_id` as the primary key in all database tables and file paths
- Never store files at a shared path (e.g., `./uploads/cv.pdf`) — always `./uploads/{user_id}/cv.pdf`
- Validate the `user_id` whitelist on every handler call, not just on `/start`

**Phase:** Phase 1 (data model). Get the isolation right before any user data is stored.

---

## Minor Pitfalls

---

### Pitfall 11: Prompting LLM with Entire CV at Once for Large CVs

**What goes wrong:** A senior professional's CV may span 3-4 pages. Sending the entire CV plus the job description plus instructions in a single prompt exceeds context windows of smaller models, increases cost, and reduces output quality.

**Prevention:**
- Chunk the CV by section and process sections independently where possible
- Use a model with at least 32K context (GPT-4o, Claude 3.5 Sonnet) — verify context window before committing to a model
- Extract keywords from the job description first as a separate, cheap call; then use those keywords as compressed context in section-level rewrites

**Phase:** Phase 2 (LLM pipeline design).

---

### Pitfall 12: ATS Keyword Stuffing in LLM Output

**What goes wrong:** The LLM is instructed to optimize for ATS keywords and over-applies them, producing unnatural text ("Leveraged synergistic cross-functional stakeholder alignment to deliver..."). Modern ATS systems and human reviewers both penalize keyword stuffing.

**Prevention:**
- Instruct the LLM to use keywords naturally, in context — not to repeat them
- Specify maximum keyword density in the prompt: "Use each keyword at most twice across the entire CV"
- Include in the prompt: "The output must read naturally to a human recruiter, not sound like it was written by an AI"

**Phase:** Phase 2 (prompt engineering).

---

### Pitfall 13: Bot Token Hardcoded in Source Code

**What goes wrong:** The Telegram bot token is committed to the git repository. Anyone with repo access can take over the bot.

**Prevention:**
- Store the token in environment variables or a `.env` file that is gitignored from the first commit
- Use `python-dotenv` or equivalent; never `os.environ['TOKEN'] = 'hardcoded_value'` in source

**Phase:** Phase 0 (project initialization). Add `.env` to `.gitignore` before the first commit.

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| Bot scaffolding | In-memory state wiped on restart | Use persistence backend from day one |
| Bot scaffolding | `concurrent_updates=True` breaks ConversationHandler | Set `concurrent_updates=False` |
| Job URL input | LinkedIn/Glassdoor scraping fails silently | Implement paste fallback as primary path |
| CV upload | Complex PDF layout destroys extraction quality | Validate extraction; provide paste fallback |
| LLM pipeline | LLM invents CV content not in source | Closed-world prompting with explicit prohibitions |
| LLM pipeline | Full CV prompt exceeds context window | Chunk by section; use high-context model |
| Section review | Multiple messages hit Telegram rate limit | Add inter-message delay + 429 backoff |
| Section review | Message exceeds 4096 char limit | Chunk long outputs before sending |
| PDF generation | Generated PDF too large to send via Bot API | Keep PDF lean; validate size before send |
| PDF delivery | Delivery failure not detected | Always check `sendDocument` response |
| Webhook deployment | LLM latency causes webhook timeout | Async dispatch pattern; acknowledge immediately |
| Data storage | User CVs not isolated by user_id | Key all storage by Telegram user_id |

---

## Sources

- [Telegram Bots FAQ — official API limits](https://core.telegram.org/bots/faq)
- [Telegram Bot API — file size limits](https://core.telegram.org/bots/api)
- [GramIO — Rate Limits Explained](https://gramio.dev/rate-limits)
- [Local Telegram Bot API advantages](https://bigmike.help/en/case/local-telegram-bot-api-advantages-limitations-of-the-standard-api-and-set-eb4a3b/)
- [Building Robust Telegram Bots](https://henrywithu.com/building-robust-telegram-bots/)
- [ConversationHandler docs — python-telegram-bot v21.8](https://docs.python-telegram-bot.org/en/v21.8/telegram.ext.conversationhandler.html)
- [Aiogram 3 FSM exploration](https://medium.com/sp-lutsk/exploring-finite-state-machine-in-aiogram-3-a-powerful-tool-for-telegram-bot-development-9cd2d19cfae9)
- [Python PDF Extractors 2025 comparison](https://onlyoneaman.medium.com/i-tested-7-python-pdf-extractors-so-you-dont-have-to-2025-edition-c88013922257)
- [PDF parsing challenges — Seattle Data Guy](https://www.theseattledataguy.com/challenges-you-will-face-when-parsing-pdfs-with-python-how-to-parse-pdfs-with-python/)
- [How to Scrape LinkedIn in 2026](https://scrapfly.io/blog/posts/how-to-scrape-linkedin)
- [How to Scrape Glassdoor in 2026](https://scrapfly.io/blog/posts/how-to-scrape-glassdoor)
- [Telegram webhook timeout with LLM — GitHub issue](https://github.com/openclaw/openclaw/issues/8907)
- [LLM Hallucination mitigation — DeepChecks](https://www.deepchecks.com/llm-hallucination-detection-and-mitigation-best-techniques/)
- [Telegram bot security best practices — AlexHost](https://alexhost.com/faq/what-are-the-best-practices-for-building-secure-telegram-bots/)
- [ATS Optimization Mistakes 2026 — EDLIGO](https://www.edligo.net/job-search-tips/future-proof-your-cv-top-5-ats-optimization-mistakes-to-avoid-in-2026/)
