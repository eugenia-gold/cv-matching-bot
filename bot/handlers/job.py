# bot/handlers/job.py
import asyncio
import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from bot.database import Database
from bot.scraper import scrape_job_url

logger = logging.getLogger(__name__)

job_router = Router()


class JobInput(StatesGroup):
    waiting_for_job = State()
    waiting_for_paste_fallback = State()


@job_router.message(Command("analyze"))
async def cmd_analyze(message: Message, state: FSMContext) -> None:
    await state.set_state(JobInput.waiting_for_job)
    await message.answer(
        "Send me the job posting URL and I'll fetch the description automatically,\n"
        "or paste the full job description as text."
    )


@job_router.message(JobInput.waiting_for_job, F.text.regexp(r'https?://\S+'))
async def handle_job_url(message: Message, state: FSMContext, db: Database) -> None:
    url = message.text.strip()
    await message.answer("Fetching job description, please wait...")
    try:
        job_text = await asyncio.wait_for(scrape_job_url(url), timeout=25.0)
        if job_text is not None:
            await db.save_job_text(message.from_user.id, job_text, job_url=url)
            await state.clear()
            await message.answer(
                f"Job description saved ({len(job_text):,} characters). "
                "Use /generate to create your tailored CV."
            )
        else:
            await state.set_state(JobInput.waiting_for_paste_fallback)
            await message.answer(
                "Could not fetch the job description automatically — the site may require login "
                "or uses anti-bot protection (e.g. LinkedIn, Glassdoor).\n\n"
                "Please paste the full job description as text instead."
            )
    except (asyncio.TimeoutError, Exception) as exc:
        logger.warning("Scrape failed for %s: %s", url, exc)
        try:
            await state.set_state(JobInput.waiting_for_paste_fallback)
            await message.answer(
                "Could not fetch the job description automatically — the site may require login "
                "or uses anti-bot protection (e.g. LinkedIn, Glassdoor).\n\n"
                "Please paste the full job description as text instead."
            )
        except Exception:
            await state.clear()


@job_router.message(JobInput.waiting_for_job, F.text)
async def handle_job_paste(message: Message, state: FSMContext, db: Database) -> None:
    text = message.text.strip()
    if len(text) < 50:
        await message.answer(
            "That looks too short. Please paste the full job description (at least 50 characters)."
        )
        return
    await db.save_job_text(message.from_user.id, text)
    await state.clear()
    await message.answer(
        f"Job description saved ({len(text):,} characters). "
        "Use /generate to create your tailored CV."
    )


@job_router.message(JobInput.waiting_for_paste_fallback, F.text)
async def handle_fallback_paste(message: Message, state: FSMContext, db: Database) -> None:
    text = message.text.strip()
    if len(text) < 50:
        await message.answer(
            "That looks too short. Please paste the full job description (at least 50 characters)."
        )
        return
    await db.save_job_text(message.from_user.id, text)
    await state.clear()
    await message.answer(
        f"Job description saved ({len(text):,} characters). "
        "Use /generate to create your tailored CV."
    )
