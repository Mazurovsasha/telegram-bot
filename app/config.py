from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    bot_token: str
    reminders_db_path: Path
    reminder_poll_interval_seconds: float = 5.0


def load_settings() -> Settings:
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is required. Set it in .env or environment variables.")

    db_path = Path(os.getenv("REMINDERS_DB_PATH", "./data/reminders.sqlite3")).expanduser()
    interval_raw = os.getenv("REMINDER_POLL_INTERVAL_SECONDS", "5")

    try:
        poll_interval = float(interval_raw)
    except ValueError as exc:
        raise RuntimeError("REMINDER_POLL_INTERVAL_SECONDS must be a number.") from exc

    if poll_interval <= 0:
        raise RuntimeError("REMINDER_POLL_INTERVAL_SECONDS must be greater than zero.")

    return Settings(
        bot_token=bot_token,
        reminders_db_path=db_path,
        reminder_poll_interval_seconds=poll_interval,
    )
