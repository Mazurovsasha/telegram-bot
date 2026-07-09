FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    REMINDERS_DB_PATH=/data/reminders.sqlite3

WORKDIR /app

COPY pyproject.toml README.md* ./
COPY app ./app

RUN pip install --no-cache-dir . && mkdir -p /data

CMD ["python", "-m", "app.main"]
