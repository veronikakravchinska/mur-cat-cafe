"""Тестові дублери для сервісу доступності котів."""
from collections import defaultdict
from datetime import datetime

from mur.availability import Session


class FakeClock:
    """Stub годинника: завжди повертає заданий момент; тест може «перевести стрілки»."""

    def __init__(self, now: datetime):
        self._now = now

    def now(self) -> datetime:
        return self._now

    def move_to(self, moment: datetime) -> None:
        self._now = moment


class InMemoryInteractionLog:
    """Fake журналу спілкування: справжня, але спрощена реалізація у словнику."""

    def __init__(self):
        self._by_cat: dict[str, list[Session]] = defaultdict(list)

    def add(self, cat_name: str, session: Session) -> None:
        self._by_cat[cat_name].append(session)

    def sessions(self, cat_name: str) -> list[Session]:
        return list(self._by_cat[cat_name])
