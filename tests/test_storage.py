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
