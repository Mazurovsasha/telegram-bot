from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio

from app.storage import ACTIVE, CANCELLED, SENT, ReminderStorage


@pytest_asyncio.fixture
async def storage(tmp_path):
    storage = ReminderStorage(tmp_path / "reminders.sqlite3")
    await storage.init()
    return storage


async def test_list_active_orders_by_due_time(storage: ReminderStorage) -> None:
    now = datetime(2026, 7, 9, 20, 0, tzinfo=UTC)

    second = await storage.add_reminder(
        user_id=1,
        chat_id=10,
        text="Позже",
        remind_at=now + timedelta(minutes=10),
    )
    first = await storage.add_reminder(
        user_id=1,
        chat_id=10,
        text="Раньше",
        remind_at=now + timedelta(minutes=5),
    )

    reminders = await storage.list_active(1)

    assert [reminder.id for reminder in reminders] == [first.id, second.id]


async def test_list_active_is_scoped_to_user(storage: ReminderStorage) -> None:
    now = datetime(2026, 7, 9, 20, 0, tzinfo=UTC)

    await storage.add_reminder(user_id=1, chat_id=10, text="Моё", remind_at=now)
    await storage.add_reminder(user_id=2, chat_id=20, text="Чужое", remind_at=now)

    reminders = await storage.list_active(1)

    assert len(reminders) == 1
    assert reminders[0].text == "Моё"


async def test_cancel_by_position_cancels_user_reminder(storage: ReminderStorage) -> None:
    now = datetime(2026, 7, 9, 20, 0, tzinfo=UTC)
    first = await storage.add_reminder(user_id=1, chat_id=10, text="Первое", remind_at=now)
    second = await storage.add_reminder(
        user_id=1,
        chat_id=10,
        text="Второе",
        remind_at=now + timedelta(minutes=1),
    )

    cancelled = await storage.cancel_by_position(user_id=1, position=2)

    assert cancelled is not None
    assert cancelled.id == second.id
    assert await storage.list_active(1) == [first]
    persisted = await storage.get_by_id(second.id)
    assert persisted is not None
    assert persisted.status == CANCELLED


async def test_cancel_by_position_rejects_missing_number(storage: ReminderStorage) -> None:
    now = datetime(2026, 7, 9, 20, 0, tzinfo=UTC)
    await storage.add_reminder(user_id=1, chat_id=10, text="Первое", remind_at=now)

    assert await storage.cancel_by_position(user_id=1, position=2) is None
    assert await storage.cancel_by_position(user_id=1, position=0) is None


async def test_claim_due_marks_reminders_as_processing(storage: ReminderStorage) -> None:
    now = datetime(2026, 7, 9, 20, 0, tzinfo=UTC)
    due = await storage.add_reminder(user_id=1, chat_id=10, text="Пора", remind_at=now)
    await storage.add_reminder(
        user_id=1,
        chat_id=10,
        text="Не пора",
        remind_at=now + timedelta(minutes=1),
    )

    claimed = await storage.claim_due(now=now)

    assert [reminder.id for reminder in claimed] == [due.id]
    assert await storage.claim_due(now=now) == []


async def test_mark_sent_and_release_for_retry(storage: ReminderStorage) -> None:
    now = datetime(2026, 7, 9, 20, 0, tzinfo=UTC)
    first = await storage.add_reminder(user_id=1, chat_id=10, text="Успех", remind_at=now)
    second = await storage.add_reminder(user_id=1, chat_id=10, text="Повтор", remind_at=now)

    await storage.claim_due(now=now)
    await storage.mark_sent(first.id, sent_at=now + timedelta(seconds=1))
    await storage.release_for_retry(second.id)

    sent = await storage.get_by_id(first.id)
    retry = await storage.get_by_id(second.id)

    assert sent is not None
    assert sent.status == SENT
    assert sent.sent_at == now + timedelta(seconds=1)
    assert retry is not None
    assert retry.status == ACTIVE
