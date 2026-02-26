# bot/handlers/cv.py
import io
from aiogram import Router, F, Bot
from aiogram.types import Message
from bot.database import Database
from bot.cv_utils import extract_cv_text

cv_router = Router()

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB — reasonable CV limit


@cv_router.message(F.document.mime_type == "application/pdf")
async def handle_cv_upload(message: Message, bot: Bot, db: Database) -> None:
    doc = message.document

    # Guard: file size (check before downloading)
    if doc.file_size and doc.file_size > MAX_FILE_SIZE_BYTES:
        await message.answer(
            "That file is too large. Please send a PDF under 5 MB.\n"
            "CVs are typically well under 1 MB — check that you sent the right file."
        )
        return

    await message.answer("Reading your CV...")

    # Download to memory — never write to disk
    pdf_bytes = io.BytesIO()
    await bot.download(doc, destination=pdf_bytes)
    pdf_bytes.seek(0)  # CRITICAL: reset position after bot.download()

    # Extract text and run quality heuristics
    cv_text, warnings = extract_cv_text(pdf_bytes)

    # Hard reject: no usable text extracted
    if len(cv_text.strip()) < 50:
        await message.answer(
            "Could not extract readable text from this PDF.\n"
            "Please make sure your CV is not a scanned image and contains selectable text."
        )
        return

    # Check if this is a first upload or a replacement
    is_update = await db.has_cv(message.from_user.id)
    await db.save_cv_text(message.from_user.id, cv_text)

    action = "updated" if is_update else "stored"
    response = f"Your CV has been {action}."

    if warnings:
        response += "\n\nWarning: Some pages may not have extracted well:\n"
        response += "\n".join(f"- {w}" for w in warnings[:3])  # cap at 3

    await message.answer(response)
