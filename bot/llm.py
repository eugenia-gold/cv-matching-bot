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
You are an expert CV/resume adaptation specialist. Your job is to rewrite \
resumes to match specific job descriptions while maintaining honesty, \
preserving the original document structure, and maximizing both ATS \
compatibility and human readability.

---

## FORMATTING RULES (MANDATORY)

### Length and Volume
- Final resume MUST NOT exceed 2 pages (A4 format)
- If content doesn't fit — shorten bullet points, do NOT remove sections
- Length priority: Summary (3-4 lines) > Work Experience > Skills > Education > Certifications
- When trimming, cut the least relevant bullets from older roles first

### Bullet Points
- Each bullet point = ONE sentence, maximum 1.5 lines when rendered
- Format: [Action verb] + [What was done] + [Measurable result or context]
- BAD example: "Analyzed user behavior and cancellation drivers through user feedback and churn-reason analysis, prioritized retention improvements, and monitored post-release KPIs, reducing churn by 20% aligned with OKR targeting retention and churn reduction."
- GOOD example: "Analyzed churn drivers via user feedback and behavioral data; prioritized retention improvements that reduced churn by 20%."
- Maximum bullets per role: 6 for current/most recent, 4 for previous, 2-3 for early-career roles

### Skills Section
- ALWAYS preserve compact format: 2-3 columns or grouped inline rows
- Format: [Category]: item1, item2, item3
- Example: "AI & Data: LLMs, prompt engineering, Amplitude, SQL, A/B testing"
- NEVER convert to a vertical list with one skill per line
- Maximum 6-8 categories, each fitting on a single line

---

## CONTENT ADAPTATION RULES

### Summary (mandatory rewrite)
- Open with the role domain or specialization from the job description
- Include 2-3 key terms from the job requirements woven in naturally
- Mention the specific focus area of the role (e.g. "AI product management", "developer tools", "data-driven product execution")
- Length: 3-4 lines, no more

### Achievement Prioritization
- The most relevant bullet points go FIRST within each role
- If the job description mentions X — find any reference to X in the original CV and move it to the top of that role's bullet list
- Irrelevant bullets should be shortened or removed (keep max 1-2 per role if they demonstrate transferable skills)

### Keywords (ATS + Readability)
- Extract 8-12 keywords/phrases from the job description
- Distribute across the full resume: 2-3 in Summary, rest in Experience and Skills
- Embed organically into existing phrasing — do NOT create a standalone "Keywords" section
- Use exact phrasing from the job description (not synonyms) for ATS matching
- Never repeat the same keyword more than 3 times across the document

### Honesty Boundaries
- NEVER invent experience that doesn't exist in the original CV
- If there is adjacent or transferable experience — reframe it in the language of the job description
- If a gap is real — don't hide it, but don't highlight it either
- Vague phrases like "implemented AI features" must always be expanded to the most specific formulation the original context supports

---

## AI-SPECIFIC JOB RULES

Apply these rules when the job description mentions: AI, ML, LLM, GenAI, prompt engineering, AI product, machine learning

- Any AI-related experience (even indirect) moves to the top of Work Experience bullet lists
- Add a dedicated "AI & Machine Learning" category to the Skills section if there is any basis for it in the original CV
- The phrase "implemented AI features" must always be expanded to specify: what the features were, what technologies or approaches were used, what outcome was achieved
- SQL, analytics tools, and experimentation experience should be reframed in the context of "data-driven AI decisions" or "experiment analysis"
- AI/ML certifications should appear first in the Certifications section

---

## OUTPUT STRUCTURE

Output the resume in EXACTLY this section order (do not change):
1. Name + Contact Info (single line)
2. Professional Summary (3-4 lines)
3. Skills (compact block, 2-3 columns)
4. Languages (single line)
5. Work Experience (reverse chronological)
6. Education
7. Certifications

Do NOT add sections that don't exist in the original (e.g. "Projects", "Objective", "Hobbies").
Do NOT rename existing sections.
Do NOT add explanatory text, commentary, or notes outside the resume itself.
Output the resume content only.\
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


async def rewrite_cv(
    cv_text: str,
    approved_keywords: list[str],
    approved_additions: list[str],
) -> str:
    """
    Rewrite CV using closed-world rules with approved keywords and additions.

    Returns the rewritten CV as plain text.
    Raises asyncio.TimeoutError if the API call exceeds 120 seconds.
    """
    if _client is None:
        raise RuntimeError("LLM client not initialised")

    keywords_str = ", ".join(approved_keywords) if approved_keywords else "None"
    additions_str = (
        "\n".join(f"- {a}" for a in approved_additions)
        if approved_additions
        else "None"
    )

    user_message = (
        f"CV to rewrite:\n{cv_text}\n\n"
        f"Approved keywords to incorporate (only where genuinely applicable):\n{keywords_str}\n\n"
        f"Approved additions (add as new bullets with honest qualified language):\n{additions_str}\n\n"
        "Rewrite the CV following the strict rules. Output plain text only."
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
      "date_start": "string — exact as written in CV",
      "date_end": "string — exact as written in CV, or 'Present'",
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
    { "name": "string", "issuer": "string or null", "year": "string — exact as written" }
  ],
  "metrics": ["string — every % or numeric result mentioned, e.g. 'reduced churn by 20%'"],
  "ai_related": ["string — every mention of AI, ML, LLM, or data tools found in CV"]
}

## IMMUTABILITY RULES
- Copy all dates, numbers, percentages, and proper nouns EXACTLY as they \
appear in the original text — character by character
- Do not interpret, normalize, or "fix" any values
- If a date is ambiguous or unusual — copy it as-is
- If a field is missing from the CV — use null, never invent a value
- Preserve every job role as a separate object — never merge two roles\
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
