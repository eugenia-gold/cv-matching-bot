from typing import Callable, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from bot.database import Database


class WhitelistMiddleware(BaseMiddleware):
    def __init__(self, db: Database) -> None:
        self.db = db

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            # Non-user events (channel posts, etc): drop silently
            return

        if await self.db.is_whitelisted(user.id):
            return await handler(event, data)

        # Not whitelisted: send rejection and stop the pipeline
        bot = data["bot"]
        chat = data.get("event_chat")
        if chat:
            await bot.send_message(chat.id, "Access denied.")
        return  # Do NOT call handler
