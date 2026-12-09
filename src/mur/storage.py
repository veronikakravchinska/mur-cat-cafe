"""Журнал спілкування котів для HTTP API: у пам'яті, з імітацією віддаленої БД і кешем."""
import os
import time
from collections import defaultdict

from mur.availability import Session


class MemoryJournal:
    """Журнал у пам'яті процесу. delay_ms імітує запит до віддаленої БД (ЛР4, крок 9)."""

    def __init__(self, delay_ms: int = 0):
        self.delay_ms = delay_ms
        self._by_cat: dict[str, list[Session]] = defaultdict(list)

    def add(self, cat_name: str, session: Session) -> None:
        self._by_cat[cat_name].append(session)

    def sessions(self, cat_name: str) -> list[Session]:
        if self.delay_ms:
            time.sleep(self.delay_ms / 1000)     # синхронне очікування «бази даних»
        return list(self._by_cat[cat_name])


def journal_from_env() -> MemoryJournal:
    return MemoryJournal(delay_ms=int(os.environ.get("JOURNAL_DELAY_MS", "0")))
