from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher

from app.config import load_settings
from app.handlers import create_router
from app.storage import ReminderStorage
from app.worker import reminder_worker


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    settings = load_settings()
    storage = ReminderStorage(settings.reminders_db_path)
    await storage.init()

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher()
    dispatcher.include_router(create_router(storage))

    stop_event = asyncio.Event()
    worker_task = asyncio.create_task(
        reminder_worker(
            bot=bot,
            storage=storage,
            poll_interval_seconds=settings.reminder_poll_interval_seconds,
            stop_event=stop_event,
        )
    )

    try:
        await dispatcher.start_polling(bot, close_bot_session=False)
    finally:
        stop_event.set()
        await worker_task
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
