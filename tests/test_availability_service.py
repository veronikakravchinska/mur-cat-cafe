"""AvailabilityService: годинник (stub), журнал (fake), сповіщувач (mock)."""
from datetime import timedelta

import pytest

from mur.availability import Reason
from tests.conftest import OPENING


def at(minutes_after_opening: int):
    return OPENING + timedelta(minutes=minutes_after_opening)


class TestCheckFromLog:
    def test_cat_without_sessions_is_available(self, service, make_cat):
        assert service.check(make_cat()) is None

    def test_short_pause_does_not_break_series(self, service, clock, make_cat):
        cat = make_cat()
        service.record_session(cat, at(0), 30)       # 10:00–10:30
        service.record_session(cat, at(40), 15)      # 10:40–10:55, пауза 10 хв < 15 (Н3)
        clock.move_to(at(60))                        # 11:00: серія 45 хв, пауза 5 хв
        assert service.check(cat) is Reason.REST

    def test_long_pause_starts_new_series(self, service, clock, make_cat):
        cat = make_cat()
        service.record_session(cat, at(0), 30)       # 10:00–10:30
        service.record_session(cat, at(45), 20)      # пауза 15 хв — нова серія з 20 хв
        clock.move_to(at(70))
        assert service.check(cat) is None

    def test_cat_is_available_again_after_rest(self, service, clock, make_cat):
        cat = make_cat()
        service.record_session(cat, at(0), 45)
        clock.move_to(at(59))                        # пауза 14 хв
        assert service.check(cat) is Reason.REST
        clock.move_to(at(60))                        # пауза 15 хв
        assert service.check(cat) is None

    def test_check_during_running_session(self, service, clock, make_cat):
        # сеанс 10:00–10:45 ще триває: пауза «від'ємна», правило отримує 0, а не помилку
        cat = make_cat()
        service.record_session(cat, at(0), 45)
        clock.move_to(at(30))
        assert service.check(cat) is Reason.REST

    def test_yesterday_sessions_do_not_count(self, service, clock, make_cat):
        cat = make_cat()
        service.record_session(cat, at(-24 * 60), 90)   # учора — 90 хв
        assert service.minutes_today(cat.name) == 0
        assert service.check(cat) is None

    def test_daily_limit_is_summed_over_sessions(self, service, clock, make_cat):
        cat = make_cat()
        for start in (0, 120, 240):                  # три сеанси по 30 хв із відпочинком
            service.record_session(cat, at(start), 30)
        clock.move_to(at(300))
        assert service.check(cat) is Reason.DAILY_LIMIT

    def test_explicit_moment_instead_of_clock(self, service, clock, make_cat):
        cat = make_cat()
        service.record_session(cat, at(0), 45)
        assert service.check(cat, at=at(50)) is Reason.REST     # годинник стоїть на 10:00
        assert service.check(cat, at=at(60)) is None

    def test_moment_on_another_day_uses_that_day(self, service, make_cat):
        cat = make_cat()
        tomorrow = at(24 * 60)                                   # годинник досі на сьогоднішніх 10:00
        service.record_session(cat, tomorrow, 45)
        assert service.check(cat, at=at(24 * 60 + 50)) is Reason.REST

    def test_closed_cafe_is_an_error(self, service, make_cat):
        with pytest.raises(ValueError, match=r"^Кафе працює з 10:00 до 22:00, перевірка на 23:15 неможлива$"):
            service.check(make_cat(), at=at(13 * 60 + 15))

    def test_child_rule_through_service(self, service, make_cat):
        assert service.check(make_cat(temperament="норовливий"), child_age=4) is Reason.TEMPERAMENT


class TestHallNotifier:
    def test_notifies_once_when_cat_reaches_90_minutes(self, service, notifier, make_cat):
        cat = make_cat(name="Барсик")
        service.record_session(cat, at(0), 45)
        service.record_session(cat, at(120), 45)
        notifier.daily_limit_reached.assert_called_once_with("Барсик", 90)

    def test_no_notification_below_limit(self, service, notifier, make_cat):
        service.record_session(make_cat(), at(0), 60)
        notifier.daily_limit_reached.assert_not_called()

    def test_no_second_notification_after_limit(self, service, notifier, make_cat):
        cat = make_cat(name="Рижик")
        service.record_session(cat, at(0), 90)
        service.record_session(cat, at(200), 10)
        notifier.daily_limit_reached.assert_called_once_with("Рижик", 90)

    def test_one_minute_session_is_valid(self, service, make_cat):
        # межа: найкоротший допустимий сеанс — 1 хв (ЛР4, вбиває мутанта minutes <= 1)
        cat = make_cat()
        service.record_session(cat, at(0), 1)
        assert service.minutes_today(cat.name) == 1

    def test_session_must_be_positive(self, service, notifier, make_cat):
        with pytest.raises(ValueError, match=r"^Тривалість сеансу має бути додатною: 0$"):
            service.record_session(make_cat(), at(0), 0)
        notifier.daily_limit_reached.assert_not_called()
