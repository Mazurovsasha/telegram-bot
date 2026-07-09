from datetime import UTC, datetime

from app.handlers import format_reminder_list, parse_cancel_args, parse_remind_args
from app.storage import ACTIVE, Reminder


def test_parse_remind_args_accepts_minutes_and_text() -> None:
    parsed = parse_remind_args("5 Встать и размяться")

    assert parsed is not None
    assert parsed.minutes == 5
    assert parsed.text == "Встать и размяться"


def test_parse_remind_args_rejects_invalid_input() -> None:
    assert parse_remind_args(None) is None
    assert parse_remind_args("") is None
    assert parse_remind_args("abc text") is None
    assert parse_remind_args("0 text") is None
    assert parse_remind_args("5") is None
    assert parse_remind_args("5   ") is None


def test_parse_cancel_args_accepts_positive_number() -> None:
    assert parse_cancel_args("1") == 1
    assert parse_cancel_args("  42 ") == 42


def test_parse_cancel_args_rejects_invalid_input() -> None:
    assert parse_cancel_args(None) is None
    assert parse_cancel_args("") is None
    assert parse_cancel_args("0") is None
    assert parse_cancel_args("-1") is None
    assert parse_cancel_args("one") is None


def test_format_reminder_list() -> None:
    reminder = Reminder(
        id=1,
        user_id=10,
        chat_id=20,
        text="Встать",
        remind_at=datetime(2026, 7, 9, 20, 15, tzinfo=UTC),
        status=ACTIVE,
        created_at=datetime(2026, 7, 9, 20, 10, tzinfo=UTC),
    )

    assert format_reminder_list([reminder]) == (
        "Активные напоминания:\n"
        "1. Встать — 2026-07-09 20:15 UTC"
    )


def test_format_empty_reminder_list() -> None:
    assert format_reminder_list([]) == "У вас нет активных напоминаний."
