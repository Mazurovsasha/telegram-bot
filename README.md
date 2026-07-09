# Telegram Reminder Bot

Telegram-бот ставит простые напоминания командой `/remind <минуты> <текст>`, показывает активные напоминания текущего пользователя и отменяет их по номеру из списка.

## Команды

- `/remind <минуты> <текст>` — создать напоминание, например `/remind 5 Встать и размяться`.
- `/reminders` — показать активные напоминания текущего пользователя.
- `/cancel <номер>` — отменить напоминание по номеру из `/reminders`.

## Настройка

1. Создайте бота через BotFather и получите токен.
2. Скопируйте пример переменных окружения:

```bash
cp .env.example .env
```

3. Откройте `.env` и замените `BOT_TOKEN` на реальный токен.

По умолчанию Docker Compose сохраняет SQLite в named volume `reminders-data`, а внутри контейнера файл БД лежит в `/data/reminders.sqlite3`.

## Запуск в Docker

```bash
docker compose up -d --build
```

Посмотреть логи:

```bash
docker compose logs -f reminder-bot
```

Остановить бота:

```bash
docker compose down
```

Остановить бота и удалить volume с SQLite:

```bash
docker compose down -v
```

## Локальные тесты

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Резервная копия SQLite volume

Создать архив с содержимым volume:

```bash
docker run --rm \
  -v ai-tasks_reminders-data:/data \
  -v "$PWD":/backup \
  alpine \
  tar czf /backup/reminders-data-backup.tar.gz -C /data .
```

Имя volume может отличаться, если проект запущен из каталога с другим Compose project name. Проверить точное имя можно командой:

```bash
docker volume ls
```
