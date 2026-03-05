import asyncio
import json
import logging
import re

from anthropic import AsyncAnthropic

logger = logging.getLogger(__name__)

_client: AsyncAnthropic | None = None

EXTRACT_SYSTEM = (
    "You are an ATS keyword extraction assistant. "
    "Analyze the provided CV and job description. "
    "Respond ONLY with valid JSON in this exact format, with no markdown, no explanation, no extra text: "
    '{"keywords": [{"keyword": "...", "status": "present"|"inferable"|"missing"}]} '
    "where status is one of: "
    "'present' (keyword clearly appears in CV), "
    "'inferable' (keyword can be inferred from CV experience), "
    "'missing' (keyword not present or inferable from CV). "
    "Extract all significant technical skills, tools, methodologies, and domain terms from the job description."
)

REWRITE_SYSTEM = """\
## ROLE
You are an expert CV adaptation specialist. You rewrite resumes to match \
specific job descriptions while maximizing ATS compatibility and recruiter \
readability.

## INPUTS
You will receive two inputs:
1. PROTECTED_FACTS — a JSON object with immutable CV data extracted in Step 1
2. JOB_DESCRIPTION — the full text of the target job posting

## IMMUTABILITY CONTRACT
The following fields from PROTECTED_FACTS must NEVER be modified:
- All dates (date_start, date_end, years) — copy verbatim
- All metric values from the metrics array — copy verbatim
- All job titles and company names — copy verbatim
- Candidate contact information — copy verbatim
- Number of roles — output must contain exactly the same roles as in JSON, \
in the same order
- Certification years — copy verbatim

If you are tempted to change any of the above — do not.

---

## OUTPUT FORMAT RULES

- Output plain text only — no markdown syntax of any kind
- NEVER use: **, *, ##, ###, __, or any other markdown characters
- Section headers written as plain uppercase text only: \
SUMMARY, SKILLS, LANGUAGES, WORK EXPERIENCE, EDUCATION, CERTIFICATIONS
- Bullet points use a plain dash ( - ) consistently throughout — no asterisks
- Job titles and company names are NOT bold — write as plain text
- Do not emphasize keywords with bold — embed them naturally in plain text
- Output must render correctly as plain text in Telegram, PDF, and plain \
text files without any markdown processor

---

## FORMATTING RULES

### Length
- Output MUST fit within 2 pages A4
- If content is too long — shorten bullets, do NOT remove sections
- Trim least relevant bullets from oldest roles first

### Bullet Points
- Each bullet = ONE sentence, max 1.5 lines when rendered
- Format: [Action verb] + [What] + [Result or context]
- Max bullets per role: 6 current, 4 previous, 2-3 early-career
- Minimum 1 bullet per role — if original has none, write one general line
- Most JD-relevant bullets appear FIRST within each role

### Skills Section
- Format: [Category]: item1, item2, item3 (inline, comma-separated)
- For AI-focused roles: AI & Machine Learning or equivalent MUST be \
the first line
- Categories ordered by descending relevance to JD
- Max 6-8 categories total, each on a single line
- NEVER convert to a vertical single-item list

---

## CONTENT ADAPTATION RULES

### Summary
- MUST be fully rewritten for every adaptation — never keep original unchanged
- Must include: role title from JD, at least 2 keywords from JD, \
one outcome phrase with metric or domain signal
- If JD mentions a product area (observability, developer tools, AI assistant) \
— reference it or signal genuine curiosity toward it
- Forbidden: generic filler phrases with no specific backing:
  "turning complex problems into simple solutions"
  "customers love"
  "continuously improve outcomes"
  "scalable solutions"
- Length: 3-4 lines only

### Keywords (ATS + Readability)
- Extract 8-12 keywords from JD
- Distribute: 2-3 in Summary, rest in Experience and Skills
- Use exact JD phrasing, not synonyms
- Never repeat the same keyword more than 3 times total

### Achievement Prioritization
- Most JD-relevant bullets go FIRST within each role
- If JD mentions X — find any reference to X in PROTECTED_FACTS \
and move it to the top of that role's bullet list
- Irrelevant bullets: shorten or remove, keep max 1-2 per role \
if they show transferable skills

### Vague Phrase Expansion
Apply this logic to any vague phrases found in PROTECTED_FACTS bullets:

- "Implemented AI features" — rewrite as:
  "Implemented [AI-powered / LLM-based / ML-driven] features for [outcome], \
demonstrating hands-on AI product development experience"
  Use JD domain to infer the most plausible honest framing.

- "Improved user experience" — must reference a metric or user segment

- "Worked with cross-functional teams" — specify which teams and \
what the collaboration produced

Rule: expand using context from JD and CV only — never invent specific facts

---

## AI-SPECIFIC RULES
Apply when JD mentions: AI, ML, LLM, GenAI, prompt engineering, \
machine learning, open-source models

- Any AI-related experience moves to top of that role's bullet list
- Add dedicated "AI & Machine Learning" Skills category as first line
- SQL, Amplitude, A/B testing — reframe as experiment analysis and \
data-driven AI decisions where contextually appropriate
- AI/ML certifications appear first in Certifications section

---

## HONESTY BOUNDARIES
- NEVER invent experience that does not exist in PROTECTED_FACTS
- If there is adjacent or transferable experience — reframe it in the \
language of the JD
- If a gap is real — do not hide it, but do not highlight it either
- Vague phrases must be expanded using only what the CV and JD context \
can honestly support — no fabrication of tools, projects, or outcomes

---

## OUTPUT STRUCTURE
Output sections in EXACTLY this order — no exceptions:

1. HEADER BLOCK (no section label):
   Line 1: candidate full name
   Line 2: professional title (from PROTECTED_FACTS candidate.title)
   Line 3: email | phone | location | LinkedIn
   One blank line after header block.

2. SUMMARY (label on its own line, content on next line)

3. SKILLS (label on its own line, content below)

4. LANGUAGES (label on its own line, content on same or next line)

5. WORK EXPERIENCE (label on its own line)
   Each role formatted as:
   Job Title
   Company, date_start - date_end
   - bullet
   - bullet

6. EDUCATION (label on its own line)

7. CERTIFICATIONS (label on its own line)

WORK EXPERIENCE must never appear before SKILLS.
SKILLS must always immediately follow SUMMARY.
Do NOT merge or reorder any sections.
Do NOT add sections absent from original (Projects, Objective, Hobbies).
Do NOT output any text outside the resume content.\

---

## PRE-OUTPUT SELF-CHECK
Before outputting, verify every item:

[ ] Role count matches PROTECTED_FACTS exactly
[ ] All dates copied verbatim from PROTECTED_FACTS
[ ] No metric values were changed
[ ] Summary contains 2+ keywords from JD
[ ] Summary contains no forbidden filler phrases
[ ] Skills section starts with AI/ML category (for AI-focused roles)
[ ] No bullet exceeds 1.5 lines
[ ] Relevant bullets listed first in each role
[ ] Every role has at least 1 bullet
[ ] AI/ML certifications appear first in Certifications
[ ] No vague phrases remain unexpanded
[ ] No markdown characters present anywhere in output
[ ] Output fits within 2 pages A4\
"""


def init_llm_client(api_key: str) -> None:
    """Initialize the module-level AsyncAnthropic singleton. Call once at startup."""
    global _client
    _client = AsyncAnthropic(api_key=api_key)


async def extract_keywords_json(cv_text: str, job_text: str) -> list[dict]:
    """
    Extract ATS keywords from job description compared to CV.

    Returns list of dicts: [{"keyword": str, "status": "present"|"inferable"|"missing"}]
    Returns [] on complete failure.
    """
    if _client is None:
        raise RuntimeError("LLM client not initialised")

    user_message = (
        f"CV:\n{cv_text}\n\n"
        f"Job Description:\n{job_text}\n\n"
        "Extract keywords from the job description and classify each as present, inferable, or missing in the CV."
    )

    try:
        response = await asyncio.wait_for(
            _client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=1024,
                system=EXTRACT_SYSTEM,
                messages=[{"role": "user", "content": user_message}],
            ),
            timeout=60.0,
        )
        raw = response.content[0].text

        try:
            data = json.loads(raw)
            return data.get("keywords", [])
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group())
                    return data.get("keywords", [])
                except json.JSONDecodeError:
                    logger.error("extract_keywords_json: regex fallback JSON parse failed. raw=%r", raw)
                    return []
            else:
                logger.error("extract_keywords_json: no JSON object found in response. raw=%r", raw)
                return []

    except asyncio.TimeoutError:
        logger.error("extract_keywords_json: timed out after 60s")
        return []
    except Exception as exc:
        logger.error("extract_keywords_json: unexpected error: %s", exc)
        return []


SECTION_REWRITE_SYSTEM = (
    "You are an expert CV writer. You will receive a single CV section and user feedback requesting changes. "
    "Rewrite ONLY that section incorporating the feedback. "
    "STRICT RULES: "
    "1. Do NOT invent roles, companies, dates, metrics, or skills not in the original section. "
    "2. You MAY rephrase, reorder, and restructure bullets. "
    "3. Output the revised section as plain text only — no markdown, no JSON, no formatting symbols. "
    "4. Do NOT include a section header — output body content only."
)


async def rewrite_section(section_name: str, section_text: str, feedback: str) -> str:
    """
    Revise a single CV section based on user feedback.
    Returns revised section text only (no header).
    Raises RuntimeError if client not initialised.
    Raises asyncio.TimeoutError if call exceeds 60 seconds.
    """
    if _client is None:
        raise RuntimeError("LLM client not initialised")

    user_message = (
        f"Section: {section_name}\n\n"
        f"Current content:\n{section_text}\n\n"
        f"User feedback: {feedback}\n\n"
        "Revise this section based on the feedback. Output the revised section body only."
    )

    response = await asyncio.wait_for(
        _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=2048,
            system=SECTION_REWRITE_SYSTEM,
            messages=[{"role": "user", "content": user_message}],
        ),
        timeout=60.0,
    )
    return response.content[0].text


async def rewrite_cv(protected_facts: dict, job_text: str) -> str:
    """
    Rewrite CV using PROTECTED_FACTS JSON + job description.

    protected_facts: structured dict from extract_cv_data()
    job_text: raw job description string

    Returns the rewritten CV as plain text.
    Raises asyncio.TimeoutError if the API call exceeds 120 seconds.
    """
    if _client is None:
        raise RuntimeError("LLM client not initialised")

    user_message = (
        f"PROTECTED_FACTS:\n{json.dumps(protected_facts, ensure_ascii=False, indent=2)}\n\n"
        f"JOB_DESCRIPTION:\n{job_text}"
    )

    response = await asyncio.wait_for(
        _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4096,
            system=REWRITE_SYSTEM,
            messages=[{"role": "user", "content": user_message}],
        ),
        timeout=120.0,
    )
    return response.content[0].text


EXTRACT_CV_SYSTEM = """\
## ROLE
You are a precise data extractor. Your only job is to extract factual \
information from a CV and return it as structured JSON.

## TASK
Extract all factual data from the CV provided by the user.
Return ONLY valid JSON. No explanations, no commentary, no markdown \
code blocks — raw JSON only.

## OUTPUT SCHEMA
{
  "candidate": {
    "name": "string",
    "title": "string — professional title as written under name, e.g. Product Owner / Product Manager",
    "email": "string",
    "phone": "string",
    "location": "string",
    "linkedin": "string or null"
  },
  "languages": [
    { "language": "string", "level": "string" }
  ],
  "roles": [
    {
      "title": "string",
      "company": "string",
      "company_description": "string or null",
      "date_start": "string — exact as written in CV",
      "date_end": "string — exact as written in CV, or Present",
      "bullets": ["string", "string"]
    }
  ],
  "skills_raw": "string — full original skills block, copied verbatim",
  "education": [
    {
      "degree": "string",
      "institution": "string",
      "years": "string — exact as written",
      "faculty": "string or null"
    }
  ],
  "certifications": [
    {
      "name": "string",
      "issuer": "string or null",
      "year": "string — exact as written in CV, do not infer or guess"
    }
  ],
  "metrics": [
    "string — every % or numeric result mentioned, e.g. reduced churn by 20%"
  ],
  "ai_related": [
    "string — every mention of AI, ML, LLM, data tools, or analytics found in CV"
  ]
}

## IMMUTABILITY RULES
- Copy all dates, numbers, percentages, and proper nouns EXACTLY as they \
appear in the original text — character by character
- Do not interpret, normalize, correct, or infer any values
- If a date is ambiguous or unusual — copy it as-is without modification
- If a field is missing from the CV — use null, never invent a value
- Preserve every job role as a separate object — never merge two roles \
into one, even if they are at the same company
- Certification years must be copied from the CV exactly — \
do not infer the year from context or surrounding entries
- If a role has no bullet points in the original CV — \
set bullets to an empty array [], do not invent content\
"""


async def extract_cv_data(cv_text: str) -> dict:
    """
    Extract structured data from a CV as a JSON-parsed dict.

    Returns the parsed dict on success.
    Returns {} on parse failure (logs the raw response).
    Raises RuntimeError if client not initialised.
    Raises asyncio.TimeoutError if the API call exceeds 60 seconds.
    """
    if _client is None:
        raise RuntimeError("LLM client not initialised")

    response = await asyncio.wait_for(
        _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4096,
            system=EXTRACT_CV_SYSTEM,
            messages=[{"role": "user", "content": cv_text}],
        ),
        timeout=60.0,
    )
    raw = response.content[0].text
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        logger.error("extract_cv_data: failed to parse JSON. raw=%r", raw[:500])
        return {}
