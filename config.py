from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    db_path: str
    tz: str


def load_config() -> Config:
    # Всегда пытаемся загрузить .env из папки проекта (рядом с этим файлом),
    # чтобы запуск из другой директории не ломал конфигурацию.
    env_path = Path(__file__).with_name(".env")
    load_dotenv(dotenv_path=env_path, override=False)
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("Не задан BOT_TOKEN в .env")

    db_path = os.getenv("DB_PATH", "streakbot.sqlite3").strip() or "streakbot.sqlite3"
    tz = os.getenv("TZ", "Europe/Moscow").strip() or "Europe/Moscow"
    return Config(bot_token=bot_token, db_path=db_path, tz=tz)

