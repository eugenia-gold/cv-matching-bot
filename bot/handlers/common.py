from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

common_router = Router()


@common_router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Hello! I'm your CV ATS Optimizer. Send me your master CV as a PDF to get started."
    )
