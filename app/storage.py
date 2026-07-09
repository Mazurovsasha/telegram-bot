from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import aiosqlite


ACTIVE = "active"
PROCESSING = "processing"
SENT = "sent"
CANCELLED = "cancelled"


@dataclass(frozen=True)
class Reminder:
    id: int
    user_id: int
    chat_id: int
    text: str
    remind_at: datetime
    status: str
    created_at: datetime
    sent_at: datetime | None = None


def utc_now() -> datetime:
    return datetime.now(UTC)


def to_db_datetime(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def from_db_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value).astimezone(UTC)


def row_to_reminder(row: aiosqlite.Row) -> Reminder:
    sent_at = from_db_datetime(row["sent_at"])
    return Reminder(
        id=row["id"],
        user_id=row["user_id"],
        chat_id=row["chat_id"],
        text=row["text"],
        remind_at=from_db_datetime(row["remind_at"]) or utc_now(),
        status=row["status"],
        created_at=from_db_datetime(row["created_at"]) or utc_now(),
        sent_at=sent_at,
    )


class ReminderStorage:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)

    async def init(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        async with self._connect() as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA foreign_keys=ON")
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    chat_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    remind_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    sent_at TEXT
                )
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_reminders_user_active
                ON reminders (user_id, status, remind_at, id)
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_reminders_due
                ON reminders (status, remind_at, id)
                """
            )
            await db.commit()

    async def add_reminder(
        self,
        *,
        user_id: int,
        chat_id: int,
        text: str,
        remind_at: datetime,
    ) -> Reminder:
        now = utc_now()
        async with self._connect() as db:
            cursor = await db.execute(
                """
                INSERT INTO reminders (user_id, chat_id, text, remind_at, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    chat_id,
                    text,
                    to_db_datetime(remind_at),
                    ACTIVE,
                    to_db_datetime(now),
                ),
            )
            await db.commit()
            reminder_id = cursor.lastrowid

        reminder = await self.get_by_id(reminder_id)
        if reminder is None:
            raise RuntimeError("Reminder was not found after insertion.")
        return reminder

    async def list_active(self, user_id: int) -> list[Reminder]:
        async with self._connect() as db:
            cursor = await db.execute(
                """
                SELECT * FROM reminders
                WHERE user_id = ? AND status = ?
                ORDER BY remind_at ASC, id ASC
                """,
                (user_id, ACTIVE),
            )
            rows = await cursor.fetchall()
        return [row_to_reminder(row) for row in rows]

    async def cancel_by_position(self, *, user_id: int, position: int) -> Reminder | None:
        if position < 1:
            return None

        active = await self.list_active(user_id)
        if position > len(active):
            return None

        reminder = active[position - 1]
        async with self._connect() as db:
            cursor = await db.execute(
                """
                UPDATE reminders
                SET status = ?
                WHERE id = ? AND user_id = ? AND status = ?
                """,
                (CANCELLED, reminder.id, user_id, ACTIVE),
            )
            await db.commit()

        if cursor.rowcount == 0:
            return None
        return reminder

    async def claim_due(self, *, now: datetime | None = None, limit: int = 100) -> list[Reminder]:
        current = now or utc_now()
        async with self._connect() as db:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute(
                """
                SELECT * FROM reminders
                WHERE status = ? AND remind_at <= ?
                ORDER BY remind_at ASC, id ASC
                LIMIT ?
                """,
                (ACTIVE, to_db_datetime(current), limit),
            )
            rows = await cursor.fetchall()
            ids = [row["id"] for row in rows]

            if ids:
                placeholders = ",".join("?" for _ in ids)
                await db.execute(
                    f"UPDATE reminders SET status = ? WHERE id IN ({placeholders})",
                    (PROCESSING, *ids),
                )

            await db.commit()

        return [row_to_reminder(row) for row in rows]

    async def mark_sent(self, reminder_id: int, *, sent_at: datetime | None = None) -> None:
        current = sent_at or utc_now()
        async with self._connect() as db:
            await db.execute(
                """
                UPDATE reminders
                SET status = ?, sent_at = ?
                WHERE id = ? AND status = ?
                """,
                (SENT, to_db_datetime(current), reminder_id, PROCESSING),
            )
            await db.commit()

    async def release_for_retry(self, reminder_id: int) -> None:
        async with self._connect() as db:
            await db.execute(
                """
                UPDATE reminders
                SET status = ?
                WHERE id = ? AND status = ?
                """,
                (ACTIVE, reminder_id, PROCESSING),
            )
            await db.commit()

    async def get_by_id(self, reminder_id: int | None) -> Reminder | None:
        if reminder_id is None:
            return None

        async with self._connect() as db:
            cursor = await db.execute(
                "SELECT * FROM reminders WHERE id = ?",
                (reminder_id,),
            )
            row = await cursor.fetchone()
        return row_to_reminder(row) if row else None

    @asynccontextmanager
    async def _connect(self) -> AsyncIterator[aiosqlite.Connection]:
        async with aiosqlite.connect(self.db_path) as connection:
            connection.row_factory = aiosqlite.Row
            yield connection
