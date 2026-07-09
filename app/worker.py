from __future__ import annotations

import asyncio
import logging

from aiogram import Bot

from app.storage import ReminderStorage

logger = logging.getLogger(__name__)


async def reminder_worker(
    *,
    bot: Bot,
    storage: ReminderStorage,
    poll_interval_seconds: float,
    stop_event: asyncio.Event,
) -> None:
    while not stop_event.is_set():
        try:
            reminders = await storage.claim_due()
            for reminder in reminders:
                try:
                    await bot.send_message(
                        reminder.chat_id,
                        f"Напоминание: {reminder.text}",
                    )
                except Exception:
                    logger.exception("Failed to send reminder %s", reminder.id)
                    await storage.release_for_retry(reminder.id)
                else:
                    await storage.mark_sent(reminder.id)
        except Exception:
            logger.exception("Reminder worker iteration failed")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=poll_interval_seconds)
        except asyncio.TimeoutError:
            continue
