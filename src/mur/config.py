"""Конфігурація котокафе «Мур»: усі секрети читаються із середовища."""

import os
import sys

from dotenv import find_dotenv, load_dotenv

REQUIRED = ["TELEGRAM_BOT_TOKEN", "DATABASE_URL"]
DEFAULTS = {"APP_ENV": "development"}


def load_config() -> dict:
    # локальний .env для розробки; змінні середовища мають пріоритет
    load_dotenv(find_dotenv(usecwd=True), override=False)
    missing = [name for name in REQUIRED if not os.environ.get(name)]
    if missing:
        # називаємо лише змінні, значення ніколи не друкуємо
        sys.exit(
            f"Не задано змінні середовища: {', '.join(missing)}. "
            "Скопіюйте .env.example у .env і заповніть значення."
        )
    config = {name: os.environ[name] for name in REQUIRED}
    for name, default in DEFAULTS.items():
        config[name] = os.environ.get(name, default)
    return config
