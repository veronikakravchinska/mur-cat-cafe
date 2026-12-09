from datetime import datetime
from unittest.mock import Mock

import pytest

from mur.availability import AvailabilityService, Cat
from tests.fakes import FakeClock, InMemoryInteractionLog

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
