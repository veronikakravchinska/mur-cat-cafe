"""Тести HTTP API: GET /cats/{id}/availability і GET /health."""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from mur.api import app, seed
from mur.availability import Session
from mur.storage import MemoryJournal


def today(hour: int, minute: int = 0) -> str:
    # демо-розклад API заповнюється на сьогодні, тож і момент перевірки — сьогодні
    return datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0).isoformat()


@pytest.fixture
def client():
    return TestClient(app)


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_calm_cat_is_available(client):
    resp = client.get("/cats/1/availability", params={"at": today(15), "child_age": 4})
    assert resp.status_code == 200
    assert resp.json() == {"cat_id": 1, "name": "Мурка", "available": True, "reason": None}


@pytest.mark.parametrize(
    "cat_id, child_age, reason",
    [
        (2, None, "денний ліміт 90 хв вичерпано"),              # Барсик: 2 × 45 хв зранку
        (3, None, "кіт на лікуванні"),                           # Рижик
        (4, None, "кіт відпочиває після 45 хв поспіль"),         # Пушок: 14:15–15:00
        (8, 5, "дітям до 7 років — лише спокійні коти"),         # Бублик грайливий, дитині 5
    ],
    ids=["ліміт-дня", "лікування", "відпочинок", "характер"],
)
def test_refusal_reason_in_response(client, cat_id, child_age, reason):
    params = {"at": today(15)} | ({"child_age": child_age} if child_age is not None else {})
    resp = client.get(f"/cats/{cat_id}/availability", params=params)
    assert resp.status_code == 200
    assert resp.json()["available"] is False
    assert resp.json()["reason"] == reason


def test_closed_cafe_is_bad_request(client):
    resp = client.get("/cats/1/availability", params={"at": today(23, 15)})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "Кафе працює з 10:00 до 22:00, перевірка на 23:15 неможлива"}
    assert "Traceback" not in resp.text


def test_unknown_cat_is_not_found(client):
    resp = client.get("/cats/99/availability", params={"at": today(15)})
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Кота з id 99 немає"}


@pytest.mark.parametrize(
    "path, params",
    [
        ("/cats/0/availability", {}),                                   # id ≥ 1
        ("/cats/мурка/availability", {}),                               # id — не число
        ("/cats/1/availability", {"child_age": -1}),                    # вік не від'ємний
        ("/cats/1/availability", {"child_age": 18}),                    # «дитина» до 17 років
        ("/cats/1/availability", {"at": "вчора"}),                      # не дата
        ("/cats/1/availability", {"at": "'; DROP TABLE cats;--"}),      # ін'єкція в момент
        ("/cats/1/availability", {"child_age": "1 OR 1=1"}),            # ін'єкція у вік
        ("/cats/1%20OR%201=1/availability", {}),                        # ін'єкція в шлях
    ],
    ids=["id-0", "id-текст", "вік-від-ємний", "вік-18", "момент-текст", "sql-у-моменті",
         "sql-у-віці", "sql-у-шляху"],
)
def test_invalid_request_is_rejected_by_schema(client, path, params):
    resp = client.get(path, params=params)
    assert resp.status_code == 422
    assert "Traceback" not in resp.text


def test_demo_schedule():
    journal = MemoryJournal()
    seed(journal, datetime(2026, 12, 9, 8, 30, 17, 250_000))   # «зараз» із секундами
    day = lambda h, m=0: datetime(2026, 12, 9, h, m)  # noqa: E731
    assert journal.sessions("Барсик") == [Session(day(10), 45), Session(day(12), 45)]
    assert journal.sessions("Пушок") == [Session(day(14, 15), 45)]
    assert journal.sessions("Сажа") == [Session(day(11), 30)]
    assert journal.sessions("Мурка") == []
