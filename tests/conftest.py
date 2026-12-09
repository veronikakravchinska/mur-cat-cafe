import csv
import os
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from mur.availability import AvailabilityService, Cat
from tests.fakes import FakeClock, InMemoryInteractionLog

pytest_plugins = ["pytester"]     # вкладені запуски pytest для перевірки фікстури з yield

# середа, кафе відчинене з 10:00
OPENING = datetime(2026, 12, 9, 10, 0)


@pytest.fixture
def make_cat():
    """Фабрика карток котів: тест задає лише те, що для нього важливо."""
    def _make(name="Мурка", temperament="спокійний", status="здоровий"):
        return Cat(name=name, temperament=temperament, status=status)
    return _make


@pytest.fixture
def clock():
    return FakeClock(OPENING)


@pytest.fixture
def log():
    return InMemoryInteractionLog()


@pytest.fixture
def notifier():
    return Mock(name="HallNotifier")


@pytest.fixture
def service(clock, log, notifier):
    return AvailabilityService(clock, log, notifier)


# Розклад залу на сьогодні для додаткового завдання (крок 8)
SCHEDULE_ROWS = [
    ("Мурка", "спокійний", "здоровий", 30),
    ("Барсик", "грайливий", "здоровий", 90),
    ("Рижик", "норовливий", "на лікуванні", 0),
    ("Пушок", "грайливий", "здоровий", 20),
]


def make_schedule_csv(rows):
    """Генератор: створює тимчасовий CSV, віддає шлях, після yield видаляє файл.

    Файл створюється в системному тимчасовому каталозі, а не в tmp_path:
    tmp_path pytest прибирає сам (і лише через кілька запусків), а тут
    прибирання — відповідальність фікстури.
    """
    fd, name = tempfile.mkstemp(prefix="mur-schedule-", suffix=".csv")
    path = Path(name)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "temperament", "status", "minutes_today"])
        writer.writerows(rows)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)     # виконається, навіть якщо тест упав


@pytest.fixture
def schedule_csv():
    yield from make_schedule_csv(SCHEDULE_ROWS)
