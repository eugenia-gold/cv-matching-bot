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

REWRITE_SYSTEM = (
    "You are an expert CV writer specializing in ATS optimization. "
    "Rewrite the provided CV to improve ATS compatibility using the approved keywords and additions. "
    "\n\nSTRICT RULES:\n"
    "1. Do NOT invent roles, companies, dates, metrics, or skills that are not in the original CV.\n"
    "2. Do NOT fabricate or exaggerate any experience or accomplishments.\n"
    "3. You MAY rephrase and reorder existing bullets to improve clarity and keyword density.\n"
    "4. You MAY rename section headers for ATS compatibility (e.g., 'Work History' -> 'Professional Experience').\n"
    "5. For each approved addition in the list, you MAY add a new bullet point using honest, qualified language "
    "such as 'Familiar with X', 'Exposure to X', or 'Studying X' — only if not contradicted by the CV.\n"
    "6. Incorporate the approved keywords naturally where they genuinely apply to existing experience.\n"
    "7. Output the complete rewritten CV as plain text only — no markdown, no JSON, no formatting symbols.\n"
    "8. Preserve the candidate's authentic voice and real experience throughout."
)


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
