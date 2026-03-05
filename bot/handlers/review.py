import asyncio
import logging
import re

from aiogram import Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, Message

from bot.llm import rewrite_section

logger = logging.getLogger(__name__)

review_router = Router()

SECTION_ORDER = ["summary", "experience", "skills", "education"]
SECTION_LABELS = {
    "summary": "Summary",
    "experience": "Work Experience",
    "skills": "Skills",
    "education": "Education",
}
APPROVE_WORDS = {"approve", "ok", "yes", "approved", "looks good", "good", "done"}


class ReviewFlow(StatesGroup):
    reviewing_section = State()
    confirming_discard = State()
    awaiting_new_instructions = State()
    awaiting_docx_request = State()


def split_cv_into_sections(cv_text: str) -> dict[str, str]:
    """
    Split plain-text CV into 4 sections using regex header detection.
    Returns dict with keys from SECTION_ORDER. Missing sections get "".
    Falls back to {"summary": cv_text, ...} if fewer than 2 sections found.
    """
    patterns = {
        "summary": re.compile(
            r"^(summary|profile|objective|professional summary)[^\n]*$",
            re.MULTILINE | re.IGNORECASE,
        ),
        "experience": re.compile(
            r"^(experience|work experience|professional experience|employment history|employment)[^\n]*$",
            re.MULTILINE | re.IGNORECASE,
        ),
        "skills": re.compile(
            r"^(skills|technical skills|core competencies|competencies|key skills)[^\n]*$",
            re.MULTILINE | re.IGNORECASE,
        ),
        "education": re.compile(
            r"^(education|academic background|qualifications|academic)[^\n]*$",
            re.MULTILINE | re.IGNORECASE,
        ),
    }

    # Find all header positions
    header_positions: list[tuple[int, str, int]] = []  # (start, section_key, header_end)
    for key, pattern in patterns.items():
        match = pattern.search(cv_text)
        if match:
            header_positions.append((match.start(), key, match.end()))

    if len(header_positions) < 2:
        logger.warning("split_cv_into_sections: fewer than 2 sections found — using fallback")
        return {
            "summary": cv_text,
            "experience": "",
            "skills": "",
            "education": "",
        }

    # Sort by position in document
    header_positions.sort(key=lambda x: x[0])

    result: dict[str, str] = {k: "" for k in SECTION_ORDER}

    for i, (start, key, header_end) in enumerate(header_positions):
        # Section body starts after the header line
        body_start = header_end + 1  # skip newline after header
        if i + 1 < len(header_positions):
            body_end = header_positions[i + 1][0]
        else:
            body_end = len(cv_text)
        result[key] = cv_text[body_start:body_end].strip()

    return result


async def send_long_message(message: Message, text: str, **kwargs) -> None:
    """
    Send text that may exceed Telegram's 4096-char limit.
    Splits on newline boundaries; hard-slices any single line that exceeds 4096 chars.
    """
    MAX_LEN = 4096
    lines = text.split("\n")
    chunk_lines: list[str] = []
    chunk_len = 0

    for line in lines:
        # Hard-slice single lines that are themselves too long
        while len(line) > MAX_LEN:
            await message.answer(line[:MAX_LEN], **kwargs)
            line = line[MAX_LEN:]

        # +1 for the newline separator (except for the first line in chunk)
        addition = len(line) + (1 if chunk_lines else 0)
        if chunk_len + addition > MAX_LEN and chunk_lines:
            await message.answer("\n".join(chunk_lines), **kwargs)
            chunk_lines = []
            chunk_len = 0

        chunk_lines.append(line)
        chunk_len += addition

    if chunk_lines:
        await message.answer("\n".join(chunk_lines), **kwargs)


async def _send_full_cv_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    rewritten_cv = data.get("rewritten_cv", "")
    if len(rewritten_cv) <= 4000:
        await message.answer(
            f"Here is your full rewritten CV:\n\n{rewritten_cv}\n\nNow let's review each section."
        )
    else:
        await message.answer_document(
            BufferedInputFile(rewritten_cv.encode("utf-8"), filename="cv_draft.txt"),
            caption="Full rewritten CV draft. Now let's review each section.",
        )


async def _send_section(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    sections: dict[str, str] = data.get("sections", {})
    idx: int = data.get("current_section_index", 0)
    key = SECTION_ORDER[idx]
    label = SECTION_LABELS[key]
    section_text = sections.get(key, "")
    await message.answer(f"Section {idx + 1}/{len(SECTION_ORDER)}: {label}")
    await send_long_message(message, section_text)
    await message.answer(
        "Type *approve* to accept this section, or send your feedback to revise it.",
        parse_mode="Markdown",
    )


async def _finish_review(message: Message, state: FSMContext) -> None:
    from bot.cv_utils import render_resume
    from bot.pdf_generator import extract_job_title, normalize_filename, render_cv_to_pdf

    data = await state.get_data()
    await state.clear()

    adapted_data: dict = data.get("adapted_data", {})
    sections: dict[str, str] = data.get("sections", {})
    job_text: str = data.get("job_text", "")

    # Merge any user-revised section text back into the structured dict.
    # Summary is a plain string — update directly.
    if sections.get("summary"):
        adapted_data["summary"] = sections["summary"]

    await message.answer("All sections approved! Generating your PDF, please wait...")

    try:
        pdf_bytes = await asyncio.to_thread(render_cv_to_pdf, adapted_data)
    except Exception:
        logger.exception("PDF generation failed for user %s", message.from_user.id)
        fallback = render_resume(adapted_data) if adapted_data else "\n\n".join(
            f"{SECTION_LABELS.get(k, k).upper()}\n{v}"
            for k, v in sections.items() if v
        )
        await message.answer(
            "PDF generation failed. Here is your approved CV as text:\n\n" + fallback[:3000]
        )
        return

    title = extract_job_title(job_text)
    filename = normalize_filename(title)

    doc = BufferedInputFile(file=pdf_bytes, filename=filename)
    await message.answer_document(doc, caption="Here is your ATS-optimized CV!")

    # Offer DOCX — keep adapted_data in state for /docx handler
    await state.set_state(ReviewFlow.awaiting_docx_request)
    await state.update_data(adapted_data=adapted_data, job_text=job_text)
    await message.answer(
        "Would you like this CV as an editable Word document too? Reply /docx to get it."
    )


async def _approve_current_section(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    idx: int = data.get("current_section_index", 0)
    approved_sections: list[str] = data.get("approved_sections", [])
    approved_sections.append(SECTION_ORDER[idx])
    next_idx = idx + 1
    if next_idx >= len(SECTION_ORDER):
        await _finish_review(message, state)
    else:
        await state.update_data(
            approved_sections=approved_sections,
            current_section_index=next_idx,
        )
        await _send_section(message, state)


async def _request_section_revision(message: Message, state: FSMContext) -> None:
    feedback = (message.text or "").strip()
    data = await state.get_data()
    sections: dict[str, str] = data.get("sections", {})
    idx: int = data.get("current_section_index", 0)
    key = SECTION_ORDER[idx]
    await message.answer("Revising this section, please wait...")
    revised = await rewrite_section(SECTION_LABELS[key], sections.get(key, ""), feedback)
    sections[key] = revised
    await state.update_data(sections=sections)
    await _send_section(message, state)


@review_router.message(StateFilter(ReviewFlow), Command("restart", "discard"))
async def cmd_discard(message: Message, state: FSMContext) -> None:
    await state.set_state(ReviewFlow.confirming_discard)
    await message.answer(
        "Are you sure? This will discard the current draft.\n"
        "Reply *yes* to confirm or *no* to continue reviewing.",
        parse_mode="Markdown",
    )


@review_router.message(ReviewFlow.confirming_discard)
async def handle_discard_confirmation(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip().lower()
    if text == "yes":
        await state.set_state(ReviewFlow.awaiting_new_instructions)
        await message.answer(
            "Draft discarded. Any new instructions for the rewrite? "
            "(Send them now, or type *skip* to rewrite with the same instructions.)",
            parse_mode="Markdown",
        )
    elif text == "no":
        await state.set_state(ReviewFlow.reviewing_section)
        await _send_section(message, state)
    else:
        # Re-send confirmation prompt without changing state
        await message.answer(
            "Are you sure? This will discard the current draft.\n"
            "Reply *yes* to confirm or *no* to continue reviewing.",
            parse_mode="Markdown",
        )


@review_router.message(ReviewFlow.awaiting_new_instructions)
async def handle_new_instructions(message: Message, state: FSMContext, db) -> None:
    text = (message.text or "").strip()
    new_instructions: str | None = None if text.lower() == "skip" else text

    await state.update_data(new_instructions=new_instructions)
    await state.update_data(
        sections={},
        rewritten_cv="",
        current_section_index=0,
        approved_sections=[],
    )

    # Lazy import to avoid circular dependency at module level
    from bot.handlers.generate import LLMPipeline, _dispatch, _run_pipeline  # noqa: PLC0415

    await state.set_state(LLMPipeline.generating_rewrite)
    await message.answer("Rerunning the pipeline with your new instructions...")
    _dispatch(_run_pipeline_with_instructions(message, state, db, new_instructions))


async def _run_pipeline_with_instructions(
    message: Message,
    state: FSMContext,
    db,
    new_instructions: str | None,
) -> None:
    # new_instructions is stored in state data for future Phase 4 support
    # TODO: Pass new_instructions into rewrite_cv when Phase 4 supports it
    from bot.handlers.generate import _run_pipeline  # noqa: PLC0415

    await _run_pipeline(message, state, db)


@review_router.message(StateFilter(ReviewFlow), Command("start"))
async def cmd_start_mid_review(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    approved_sections: list[str] = data.get("approved_sections", [])
    idx: int = data.get("current_section_index", 0)
    current_name = SECTION_LABELS.get(SECTION_ORDER[idx], SECTION_ORDER[idx])
    approved = len(approved_sections)
    total = len(SECTION_ORDER)
    await message.answer(
        f"You have a review in progress.\n"
        f"Approved {approved}/{total} sections. Currently at: {current_name}.\n\n"
        "Type *resume* to continue or use /discard to start over.",
        parse_mode="Markdown",
    )


@review_router.message(ReviewFlow.awaiting_docx_request, Command("docx"))
async def handle_docx_request(message: Message, state: FSMContext) -> None:
    from bot.pdf_generator import normalize_filename, extract_job_title, render_cv_to_docx
    data = await state.get_data()
    adapted_data = data.get("adapted_data", {})
    job_text = data.get("job_text", "")
    await state.clear()
    await message.answer("Generating your Word document, please wait...")
    try:
        docx_bytes = await asyncio.to_thread(render_cv_to_docx, adapted_data)
    except ImportError:
        logger.error("python-docx not installed")
        await message.answer("Word export unavailable — python-docx is not installed on the server. Ask the admin to run: pip install python-docx")
        return
    except Exception as exc:
        logger.exception("DOCX generation failed for user %s", message.from_user.id)
        await message.answer(f"Sorry, Word document generation failed: {exc}")
        return
    filename = normalize_filename(extract_job_title(job_text), ext="docx")
    await message.answer_document(
        BufferedInputFile(file=docx_bytes, filename=filename),
        caption="Here is your editable Word document!",
    )


@review_router.message(ReviewFlow.reviewing_section)
async def handle_section_review(message: Message, state: FSMContext) -> None:
    normalized = (message.text or "").strip().lower()
    if normalized == "resume":
        await _send_section(message, state)
        return
    if normalized in APPROVE_WORDS:
        await _approve_current_section(message, state)
    else:
        await _request_section_revision(message, state)
