"""Журнал спілкування для API і імітація повільної бази даних."""
from datetime import datetime

from mur import storage
from mur.availability import Session


def test_journal_keeps_sessions_per_cat():
    journal = storage.MemoryJournal()
    s = Session(datetime(2026, 12, 9, 10, 0), 30)
    journal.add("Мурка", s)
    assert journal.sessions("Мурка") == [s]
    assert journal.sessions("Барсик") == []


def test_delay_is_off_by_default_and_read_from_env(monkeypatch):
    waits = []
    monkeypatch.setattr(storage.time, "sleep", waits.append)
    monkeypatch.delenv("JOURNAL_DELAY_MS", raising=False)
    storage.journal_from_env().sessions("Мурка")
    assert waits == []
    monkeypatch.setenv("JOURNAL_DELAY_MS", "50")
    storage.journal_from_env().sessions("Мурка")
    assert waits == [0.05]                       # 50 мс «бази даних» на кожне читання


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def counting_journal():
    inner = storage.MemoryJournal()
    reads = []
    original = inner.sessions
    inner.sessions = lambda name: reads.append(name) or original(name)
    return inner, reads


def test_cache_reads_db_once_per_ttl():
    inner, reads = counting_journal()
    clock = FakeClock()
    journal = storage.CachedJournal(inner, ttl_s=1.0, clock=clock)
    journal.sessions("Мурка")
    clock.t = 0.99
    journal.sessions("Мурка")
    assert reads == ["Мурка"]                    # друге читання — з кешу
    clock.t = 1.0
    journal.sessions("Мурка")
    assert reads == ["Мурка", "Мурка"]           # TTL минув — знову в БД


def test_new_session_is_visible_immediately():
    inner, _ = counting_journal()
    journal = storage.CachedJournal(inner, ttl_s=60, clock=FakeClock())
    assert journal.sessions("Мурка") == []
    s = Session(datetime(2026, 12, 9, 15, 0), 20)
    journal.add("Мурка", s)
    assert journal.sessions("Мурка") == [s]


def test_cache_returns_copy():
    journal = storage.CachedJournal(storage.MemoryJournal(), clock=FakeClock())
    journal.sessions("Мурка").append("сміття")
    assert journal.sessions("Мурка") == []


def test_cache_is_on_by_default_and_can_be_disabled(monkeypatch):
    monkeypatch.delenv("JOURNAL_CACHE_S", raising=False)
    journal = storage.journal_from_env()
    assert isinstance(journal, storage.CachedJournal) and journal.ttl_s == 1.0
    monkeypatch.setenv("JOURNAL_CACHE_S", "0")
    assert isinstance(storage.journal_from_env(), storage.MemoryJournal)


def test_stale_data_while_other_thread_refreshes():
    inner, reads = counting_journal()
    clock = FakeClock()
    journal = storage.CachedJournal(inner, ttl_s=1.0, clock=clock)
    old = journal.sessions("Мурка")
    clock.t = 5.0
    journal._refreshing["Мурка"].acquire()       # інший потік саме читає БД
    assert journal.sessions("Мурка") == old      # не чекаємо, віддаємо старе
    assert reads == ["Мурка"]
    journal._refreshing["Мурка"].release()


def test_first_read_waits_and_reuses_result_of_other_thread():
    import threading
    inner, reads = counting_journal()
    journal = storage.CachedJournal(inner, ttl_s=60, clock=FakeClock())
    lock = journal._refreshing["Мурка"]
    lock.acquire()                               # перший потік читає БД
    result = []
    t = threading.Thread(target=lambda: result.append(journal.sessions("Мурка")))
    t.start()
    journal._cache["Мурка"] = (0.0, ["з БД"])    # перший потік поклав результат
    lock.release()
    t.join(timeout=2)
    assert result == [["з БД"]] and reads == []  # другий потік у БД не ходив
