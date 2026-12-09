"""Чисте правило refusal_reason: класи еквівалентності, межі, таблиця рішень."""
from datetime import datetime

import pytest

from mur.availability import Reason, ensure_open, refusal_reason

RESTED = 15     # пауза, після якої кіт вважається відпочилим


class TestDailyLimit:
    @pytest.mark.parametrize(
        "minutes_today, expected",
        [
            (0, None),                   # клас «ліміт не вичерпано»: кіт ще не спілкувався
            (89, None),                  # межа: остання допустима хвилина
            (90, Reason.DAILY_LIMIT),    # межа: рівно 90 — ліміт вичерпано
            (91, Reason.DAILY_LIMIT),    # сусід межі згори
        ],
        ids=["0-хв", "89-хв", "90-хв-межа", "91-хв"],
    )
    def test_ninety_minutes_a_day(self, make_cat, minutes_today, expected):
        assert refusal_reason(make_cat(), minutes_today, 0, RESTED) is expected


class TestSeriesAndRest:
    @pytest.mark.parametrize(
        "series_min, pause_min, expected",
        [
            (44, 0, None),               # серія коротша за 45 — відпочинок не потрібен
            (45, 0, Reason.REST),        # межа: рівно 45 хв поспіль
            (46, 0, Reason.REST),        # сусід межі згори
            (45, 14, Reason.REST),       # межа відпочинку: 14 хв — ще замало
            (45, 15, None),              # межа відпочинку: 15 хв — відпочив
            (60, 16, None),              # довга серія, але відпочинок уже минув
        ],
        ids=["44-поспіль", "45-поспіль", "46-поспіль", "пауза-14", "пауза-15", "пауза-16"],
    )
    def test_rest_after_45_minutes_in_a_row(self, make_cat, series_min, pause_min, expected):
        assert refusal_reason(make_cat(), 50, series_min, pause_min) is expected


class TestChildren:
    @pytest.mark.parametrize(
        "temperament, child_age, expected",
        [
            ("грайливий", None, None),                  # гість без дитини (Н6)
            ("грайливий", 6, Reason.TEMPERAMENT),       # межа: 6 років — ще «до 7»
            ("норовливий", 0, Reason.TEMPERAMENT),      # немовля і норовливий кіт
            ("грайливий", 7, None),                     # межа: рівно 7 — уже можна (Н5)
            ("спокійний", 6, None),                     # маленькій дитині — спокійний кіт
        ],
        ids=["без-дитини", "6-років-грайливий", "0-років-норовливий", "7-років-грайливий",
             "6-років-спокійний"],
    )
    def test_children_under_seven_only_with_calm_cats(self, make_cat, temperament, child_age,
                                                       expected):
        cat = make_cat(temperament=temperament)
        assert refusal_reason(cat, 0, 0, RESTED, child_age=child_age) is expected


class TestDecisionTable:
    """Стовпці 1–5 таблиці рішень з docs/test-design.md і пріоритет причин (Н2)."""

    def test_col1_treatment_beats_everything(self, make_cat):
        cat = make_cat(temperament="норовливий", status="на лікуванні")
        assert refusal_reason(cat, 120, 60, 0, child_age=3) is Reason.TREATMENT

    def test_col2_daily_limit_beats_rest_and_temperament(self, make_cat):
        cat = make_cat(temperament="грайливий")
        assert refusal_reason(cat, 90, 45, 0, child_age=3) is Reason.DAILY_LIMIT

    def test_col3_rest_beats_temperament(self, make_cat):
        cat = make_cat(temperament="грайливий")
        assert refusal_reason(cat, 45, 45, 5, child_age=3) is Reason.REST

    def test_col4_only_temperament(self, make_cat):
        assert refusal_reason(make_cat(temperament="грайливий"), 30, 30, 0, child_age=5) \
            is Reason.TEMPERAMENT

    def test_col5_cat_is_available(self, make_cat):
        assert refusal_reason(make_cat(temperament="грайливий"), 30, 30, 0, child_age=9) is None


class TestInvalidInput:
    @pytest.mark.parametrize(
        "args, message",
        [
            ((-1, 0, 15, None), r"^Кількість хвилин за день не може бути від'ємною: -1$"),
            ((0, -5, 15, None), r"^Кількість хвилин поспіль не може бути від'ємною: -5$"),
            ((0, 0, -1, None), r"^Кількість хвилин паузи не може бути від'ємною: -1$"),
            ((0, 0, 15, -1), r"^Вік дитини не може бути від'ємним: -1$"),
        ],
        ids=["хвилини-за-день", "хвилини-поспіль", "пауза", "вік"],
    )
    def test_negative_numbers_are_rejected(self, make_cat, args, message):
        minutes_today, series, pause, age = args
        with pytest.raises(ValueError, match=message):
            refusal_reason(make_cat(), minutes_today, series, pause, child_age=age)

    @pytest.mark.parametrize(
        "field, value, message",
        [
            ("temperament", "злий", r"^Невідомий характер кота: «злий»$"),
            ("status", "у відпустці", r"^Невідомий статус кота: «у відпустці»$"),
        ],
        ids=["характер", "статус"],
    )
    def test_unknown_temperament_or_status(self, make_cat, field, value, message):
        with pytest.raises(ValueError, match=message):
            make_cat(**{field: value})


class TestOpeningHours:
    @pytest.mark.parametrize(
        "hour, minute, is_open",
        [
            (9, 59, False),     # межа: хвилина до відкриття
            (10, 0, True),      # межа: відкриття
            (21, 59, True),     # межа: остання хвилина роботи
            (22, 0, False),     # межа: зачинено
        ],
        ids=["09:59", "10:00", "21:59", "22:00"],
    )
    def test_check_only_during_opening_hours(self, hour, minute, is_open):
        moment = datetime(2026, 12, 9, hour, minute)
        if is_open:
            ensure_open(moment)
        else:
            with pytest.raises(ValueError, match=rf"^Кафе працює з 10:00 до 22:00, "
                                                 rf"перевірка на {hour:02d}:{minute:02d} неможлива$"):
                ensure_open(moment)
