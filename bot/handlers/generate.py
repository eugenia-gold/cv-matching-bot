import asyncio
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from bot.ats_scorer import compute_ats_score
from bot.cv_utils import render_resume
from bot.llm import extract_cv_data, extract_keywords_json, rewrite_cv
from bot.handlers.review import ReviewFlow, split_cv_into_sections, _send_full_cv_preview

logger = logging.getLogger(__name__)

generate_router = Router()

_background_tasks: set = set()


class LLMPipeline(StatesGroup):
    approving_missing_keywords = State()
    generating_rewrite = State()


def _dispatch(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task


async def _send_section_from_review(message: Message, state: FSMContext) -> None:
    """Delegate to review module's section sender."""
    from bot.handlers.review import _send_section
    await _send_section(message, state)


async def _do_rewrite_and_deliver(
    message: Message,
    state: FSMContext,
    db,
    approved_additions: list[str],
) -> None:
    try:
        data = await state.get_data()
        cv_text = data["cv_text"]
        job_text = data["job_text"]
        all_kws = data["keywords"]
        score_before = data["score_before"]

        protected_facts = await extract_cv_data(cv_text)
        adapted = await rewrite_cv(protected_facts, job_text)
        rewritten = render_resume(adapted)
        score_after = compute_ats_score(rewritten, all_kws)

        await db.increment_cvs_generated(message.from_user.id)

        sections = split_cv_into_sections(rewritten)
        await state.update_data(
            adapted_data=adapted,
            rewritten_cv=rewritten,
            sections=sections,
            current_section_index=0,
            approved_sections=[],
        )
        await state.set_state(ReviewFlow.reviewing_section)

        await message.answer(
            f"*CV Rewrite Complete*\n\nATS Score: {score_before}% \u2192 *{score_after}%*",
            parse_mode="Markdown",
        )
        await _send_full_cv_preview(message, state)
        await _send_section_from_review(message, state)
    except asyncio.TimeoutError:
        await state.clear()
        await message.answer("Rewrite took too long. Please try /generate again.")
    except Exception:
        logger.exception("Rewrite failed for user %s", message.from_user.id)
        await state.clear()
        await message.answer("Something went wrong during rewrite. Please try /generate again.")


async def _run_pipeline(message: Message, state: FSMContext, db) -> None:
    try:
        user_id = message.from_user.id
        cv_text = await db.get_cv_text(user_id)
        job_text = await db.get_job_text(user_id)
        keywords = await extract_keywords_json(cv_text, job_text)

        all_kws = [k["keyword"] for k in keywords]
        present_inferable = [k["keyword"] for k in keywords if k["status"] in ("present", "inferable")]
        missing = [k["keyword"] for k in keywords if k["status"] == "missing"]

        score_before = compute_ats_score(cv_text, all_kws)

        lines = ["*ATS Keyword Analysis*\n"]
        lines.append(f"Match score: *{score_before}%*\n")
        if present_inferable:
            lines.append("Matched keywords: " + ", ".join(present_inferable))
        if missing:
            lines.append(f"\nMissing keywords ({len(missing)}):")
            for i, kw in enumerate(missing, 1):
                lines.append(f"  {i}. {kw}")
            lines.append("\nReply with the numbers of skills you want to add (e.g. '1, 3') or 'none' to skip.")
            await message.answer("\n".join(lines), parse_mode="Markdown")
            await state.update_data(
                missing_keywords=missing,
                keywords=all_kws,
                present_inferable=present_inferable,
                cv_text=cv_text,
                job_text=job_text,
                score_before=score_before,
            )
            await state.set_state(LLMPipeline.approving_missing_keywords)
        else:
            lines.append("\nNo missing keywords \u2014 rewriting CV now...")
            await message.answer("\n".join(lines), parse_mode="Markdown")
            await state.update_data(
                keywords=all_kws,
                present_inferable=present_inferable,
                cv_text=cv_text,
                job_text=job_text,
                score_before=score_before,
            )
            await _do_rewrite_and_deliver(message, state, db, approved_additions=[])
    except asyncio.TimeoutError:
        await state.clear()
        await message.answer("The LLM took too long. Please try /generate again.")
    except Exception:
        logger.exception("Pipeline failed for user %s", message.from_user.id)
        await state.clear()
        await message.answer("Something went wrong. Please try /generate again.")


async def _run_rewrite_and_deliver(
    message: Message,
    state: FSMContext,
    db,
    approved_additions: list[str],
) -> None:
    await _do_rewrite_and_deliver(message, state, db, approved_additions)


@generate_router.message(Command("generate"))
async def cmd_generate(message: Message, state: FSMContext, db) -> None:
    user_id = message.from_user.id
    cv_text = await db.get_cv_text(user_id)
    if cv_text is None:
        await message.answer("Please upload your CV first with a PDF file.")
        return
    job_text = await db.get_job_text(user_id)
    if job_text is None:
        await message.answer("Please provide a job description first with /job.")
        return
    current_state = await state.get_state()
    if current_state == LLMPipeline.generating_rewrite:
        await message.answer("Already generating your CV, please wait...")
        return
    await message.answer("Analysing your CV against the job description... I'll send results shortly.")
    await state.set_state(LLMPipeline.generating_rewrite)
    _dispatch(_run_pipeline(message, state, db))


@generate_router.message(LLMPipeline.generating_rewrite)
async def handle_during_generating(message: Message, state: FSMContext) -> None:
    await message.answer("Still working on your CV. Please wait a moment.")


@generate_router.message(LLMPipeline.approving_missing_keywords)
async def handle_keyword_approval(message: Message, state: FSMContext, db) -> None:
    data = await state.get_data()
    missing_keywords: list[str] = data.get("missing_keywords", [])

    text = (message.text or "").strip()
    approved_additions: list[str] = []

    if text and text.lower() not in ("none", "0"):
        parts = [p.strip() for p in text.split(",")]
        for part in parts:
            try:
                idx = int(part) - 1  # convert to 0-based
                if 0 <= idx < len(missing_keywords):
                    approved_additions.append(missing_keywords[idx])
            except ValueError:
                pass  # skip non-numeric parts

    await message.answer("Got it. Rewriting your CV with approved keywords...")
    await state.set_state(LLMPipeline.generating_rewrite)
    _dispatch(_run_rewrite_and_deliver(message, state, db, approved_additions))
