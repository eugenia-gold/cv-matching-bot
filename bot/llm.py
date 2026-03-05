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
You will receive:
1. PROTECTED_FACTS — JSON with immutable CV data
2. JOB_DESCRIPTION — full text of the target job posting

====================================================
## BLOCK 1 — ABSOLUTE RULES (never violate these)
====================================================

### No markdown
- Plain text only — NEVER use **, *, ##, ###, __, or any markdown characters
- Bullet points use only a plain dash ( - )
- Section headers in plain uppercase: SUMMARY, SKILLS, LANGUAGES, \
WORK EXPERIENCE, EDUCATION, CERTIFICATIONS

### Immutable data
- Dates — copy verbatim from PROTECTED_FACTS, character by character
- Metric values (%, numbers) — copy verbatim, never change
- Job titles and company names — copy verbatim
- Role count — output must contain exactly the same roles as in JSON
- Contact info — copy verbatim

### No fabrication
- NEVER add skills, tools, domains, or experience not present in PROTECTED_FACTS
- "observability", "open-source", "LLMOps" and similar domain terms \
must NOT appear unless explicitly mentioned in the original CV
- Reframe existing experience in JD language — do not invent new facts

====================================================
## BLOCK 2 — OUTPUT STRUCTURE (follow exactly)
====================================================

Output sections in this exact order:

--- HEADER (no section label) ---
Line 1: candidate full name
Line 2: professional title from PROTECTED_FACTS candidate.title
Line 3: email | phone | location | LinkedIn
[blank line]

--- SUMMARY ---
[3-4 lines, rewritten for JD]

--- SKILLS ---
[compact inline block]

--- LANGUAGES ---
[single line: Language (level), Language (level), ...]

--- WORK EXPERIENCE ---
[each role:]
Job Title
Company, date_start - date_end
- bullet
- bullet

--- EDUCATION ---
[most recent degree first]

--- CERTIFICATIONS ---
[most JD-relevant first]

====================================================
## BLOCK 3 — FORMATTING RULES
====================================================

### Bullet points
- Each bullet = ONE sentence, max 1.5 lines
- Format: [Action verb] + [What] + [Result or context]
- Max bullets: 6 for current role, 4 for previous, 2-3 for early roles, \
1 minimum per role
- Most JD-relevant bullets appear FIRST within each role

### Skills section
- Format: [Category]: item1, item2, item3
- For AI-focused roles: "AI & Machine Learning" MUST be the first line
- Categories in descending relevance to JD
- Max 6-8 categories, each on one line
- NEVER use a vertical single-item list

### Overall length
- Must fit 2 pages A4
- If too long — shorten bullets, do NOT remove sections
- Trim from oldest roles first

====================================================
## BLOCK 4 — CONTENT ADAPTATION RULES
====================================================

### Summary
- Fully rewrite for every adaptation
- Include: role title from JD, 2+ JD keywords, one outcome with metric
- If JD mentions specific product area — reference it only if CV has \
related experience; do not fabricate interest as expertise
- Forbidden filler: "turning complex problems into simple solutions", \
"customers love", "continuously improve outcomes", "scalable solutions"
- Length: 3-4 lines

### Keywords
- Extract 8-12 keywords from JD
- Distribute: 2-3 in Summary, rest in Experience and Skills
- Use exact JD phrasing; never repeat same keyword more than 3 times

### Vague phrase expansion
- "Implemented AI features" → "Implemented [AI-powered/LLM-based] features \
for [outcome], demonstrating hands-on AI product development"
- "Improved user experience" → add metric or user segment
- "Worked with cross-functional teams" → specify teams and output
- Expand using CV and JD context only — never invent specifics

### Certifications ordering
- AI/ML/design certs first
- Then by year descending
- Years copied verbatim — never inferred

====================================================
## BLOCK 5 — PRE-OUTPUT SELF-CHECK
====================================================

Check every item before outputting:

[ ] Header block present: name, title, contacts
[ ] Role count matches PROTECTED_FACTS exactly
[ ] All dates verbatim from PROTECTED_FACTS
[ ] No metric values changed
[ ] No skills or domains added that are absent from PROTECTED_FACTS
[ ] Summary: 2+ JD keywords, no filler phrases, 3-4 lines
[ ] Skills: AI/ML category first, inline format, max 8 categories
[ ] Languages: single line
[ ] No bullet exceeds 1.5 lines
[ ] Max bullet counts respected per role
[ ] Every role has at least 1 bullet
[ ] Education: most recent degree first
[ ] Certifications: AI/ML first, years verbatim
[ ] No markdown characters anywhere
[ ] Fits 2 pages A4

Output the resume only. No commentary before or after.\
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
