from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.storage import Reminder, ReminderStorage, utc_now


@dataclass(frozen=True)
class ReminderCommand:
    minutes: int
    text: str


def parse_remind_args(args: str | None) -> ReminderCommand | None:
    if not args:
        return None

    minutes_raw, separator, text = args.strip().partition(" ")
    if not separator:
        return None

    try:
        minutes = int(minutes_raw)
    except ValueError:
        return None

    text = text.strip()
    if minutes <= 0 or not text:
        return None

    return ReminderCommand(minutes=minutes, text=text)


def parse_cancel_args(args: str | None) -> int | None:
    if not args:
        return None

    args = args.strip()
    if not args:
        return None

    try:
        number = int(args)
    except ValueError:
        return None

    return number if number > 0 else None


def format_reminder_list(reminders: list[Reminder]) -> str:
    if not reminders:
        return "У вас нет активных напоминаний."

    lines = ["Активные напоминания:"]
    for index, reminder in enumerate(reminders, start=1):
        remind_at = reminder.remind_at.strftime("%Y-%m-%d %H:%M UTC")
        lines.append(f"{index}. {reminder.text} — {remind_at}")
    return "\n".join(lines)


def create_router(storage: ReminderStorage) -> Router:
    router = Router(name="reminders")

    @router.message(Command("start", "help"))
    async def handle_help(message: Message) -> None:
        await message.answer(
            "Я ставлю простые напоминания.\n\n"
            "Команды:\n"
            "/remind <минуты> <текст> — создать напоминание\n"
            "/reminders — показать активные напоминания\n"
            "/cancel <номер> — отменить напоминание из списка"
        )

    @router.message(Command("remind"))
    async def handle_remind(message: Message, command: CommandObject) -> None:
        parsed = parse_remind_args(command.args)
        if parsed is None:
            await message.answer("Использование: /remind <минуты> <текст>")
            return

        if message.from_user is None:
            await message.answer("Не удалось определить пользователя.")
            return

        remind_at = utc_now() + timedelta(minutes=parsed.minutes)
        reminder = await storage.add_reminder(
            user_id=message.from_user.id,
            chat_id=message.chat.id,
            text=parsed.text,
            remind_at=remind_at,
        )

        await message.answer(
            "Напоминание создано.\n"
            f"Текст: {reminder.text}\n"
            f"Когда: {reminder.remind_at.strftime('%Y-%m-%d %H:%M UTC')}"
        )

    @router.message(Command("reminders"))
    async def handle_reminders(message: Message) -> None:
        if message.from_user is None:
            await message.answer("Не удалось определить пользователя.")
            return

        reminders = await storage.list_active(message.from_user.id)
        await message.answer(format_reminder_list(reminders))

    @router.message(Command("cancel"))
    async def handle_cancel(message: Message, command: CommandObject) -> None:
        number = parse_cancel_args(command.args)
        if number is None:
            await message.answer("Использование: /cancel <номер>")
            return

        if message.from_user is None:
            await message.answer("Не удалось определить пользователя.")
            return

        reminder = await storage.cancel_by_position(user_id=message.from_user.id, position=number)
        if reminder is None:
            await message.answer("Напоминание с таким номером не найдено.")
            return

        await message.answer(f"Напоминание отменено: {reminder.text}")

    return router
