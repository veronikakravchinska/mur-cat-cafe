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


class CachedJournal:
    """Кеш читань журналу на ttl_s секунд: повільна БД читається раз на кота за інтервал.

    Запис (add) скидає кеш цього кота, тож нова сесія видна одразу; застарілими
    можуть бути лише зміни, внесені в БД в обхід цього процесу, — не довше ttl_s.
    """

    def __init__(self, inner: MemoryJournal, ttl_s: float = 1.0, clock=time.monotonic):
        self.inner, self.ttl_s, self.clock = inner, ttl_s, clock
        self._cache: dict[str, tuple[float, list[Session]]] = {}

    def add(self, cat_name: str, session: Session) -> None:
        self.inner.add(cat_name, session)
        self._cache.pop(cat_name, None)

    def sessions(self, cat_name: str) -> list[Session]:
        hit = self._cache.get(cat_name)
        if hit and self.clock() - hit[0] < self.ttl_s:
            return list(hit[1])
        fresh = self.inner.sessions(cat_name)
        self._cache[cat_name] = (self.clock(), fresh)
        return list(fresh)


def journal_from_env() -> MemoryJournal | CachedJournal:
    """JOURNAL_DELAY_MS — затримка «БД», JOURNAL_CACHE_S — TTL кешу (0 вимикає кеш)."""
    journal = MemoryJournal(delay_ms=int(os.environ.get("JOURNAL_DELAY_MS", "0")))
    ttl = float(os.environ.get("JOURNAL_CACHE_S", "1"))
    return CachedJournal(journal, ttl_s=ttl) if ttl > 0 else journal
