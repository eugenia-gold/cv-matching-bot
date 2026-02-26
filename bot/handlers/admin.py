from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from bot.config import Config
from bot.database import Database

admin_router = Router()


@admin_router.message(Command("adduser"))
async def cmd_adduser(message: Message, config: Config, db: Database) -> None:
    if message.from_user.id != config.admin_id:
        await message.answer("Not authorized.")
        return
    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /adduser <user_id>")
        return
    user_id = int(parts[1])
    await db.add_user(user_id)
    await message.answer(f"User {user_id} added to whitelist.")


@admin_router.message(Command("stats"))
async def cmd_stats(message: Message, config: Config, db: Database) -> None:
    if message.from_user.id != config.admin_id:
        await message.answer("Not authorized.")
        return
    stats = await db.get_stats()
    if not stats:
        await message.answer("No users in whitelist.")
        return
    lines = [f"user_id={s['user_id']} | added={s['added_at']} | cvs={s['cvs_generated']}" for s in stats]
    await message.answer("Users:\n" + "\n".join(lines))
