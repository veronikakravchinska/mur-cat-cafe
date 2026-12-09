"""Розклад котів на день із CSV: ім'я, характер, статус, хвилини спілкування сьогодні."""
import csv
from pathlib import Path

from mur.availability import Cat

COLUMNS = ["name", "temperament", "status", "minutes_today"]


def load_schedule(path: str | Path) -> list[tuple[Cat, int]]:
    """Повертає пари (картка кота, хвилин сьогодні); помилка — з номером рядка файлу."""
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"Очікуються колонки {', '.join(COLUMNS)}, отримано: {reader.fieldnames}")
        schedule = []
        for line_no, row in enumerate(reader, start=2):
            try:
                cat = Cat(row["name"], row["temperament"], row["status"])
                minutes = int(row["minutes_today"])
            except ValueError as err:
                raise ValueError(f"Рядок {line_no}: {err}") from err
            schedule.append((cat, minutes))
    return schedule
