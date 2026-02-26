import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram_fsm_sqlitestorage import SQLiteStorage
from bot.config import load_config
from bot.database import init_db, Database
from bot.middlewares.auth import WhitelistMiddleware
from bot.handlers.cv import cv_router
from bot.handlers.admin import admin_router
from bot.handlers.job import job_router
from bot.handlers.generate import generate_router
from bot.handlers.review import review_router
from bot.handlers.common import common_router
from bot.llm import init_llm_client

logging.basicConfig(level=logging.INFO)


async def main() -> None:
    config = load_config()
    init_llm_client(config.anthropic_api_key)
    await init_db(config.db_path)
    db = Database(config.db_path)
    await db.connect()

    bot = Bot(token=config.bot_token)
    storage = SQLiteStorage(config.fsm_db_path)
    dp = Dispatcher(storage=storage)

    dp.update.outer_middleware(WhitelistMiddleware(db, config.admin_id))
    dp.include_router(admin_router)
    dp.include_router(cv_router)
    dp.include_router(job_router)
    dp.include_router(generate_router)
    dp.include_router(review_router)   # must precede common_router
    dp.include_router(common_router)

    try:
        await dp.start_polling(bot, config=config, db=db)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
