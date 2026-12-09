"""Додаткове завдання: розклад котів із тимчасового CSV (фікстура з yield)."""
from pathlib import Path

import pytest

from mur.availability import Reason, refusal_reason
from mur.schedule import load_schedule
from tests.conftest import SCHEDULE_ROWS, make_schedule_csv


class TestLoadSchedule:
    def test_rows_are_read_in_order(self, schedule_csv):
        schedule = load_schedule(schedule_csv)
        assert [(c.name, c.temperament, c.status, m) for c, m in schedule] == SCHEDULE_ROWS

    def test_availability_for_whole_hall(self, schedule_csv):
        # дитина 5 років; усі коти відпочили (пауза 15 хв)
        reasons = {cat.name: refusal_reason(cat, minutes, 0, 15, child_age=5)
                   for cat, minutes in load_schedule(schedule_csv)}
        assert reasons == {
            "Мурка": None,                    # спокійна, 30 хв
            "Барсик": Reason.DAILY_LIMIT,     # уже 90 хв
            "Рижик": Reason.TREATMENT,        # на лікуванні
            "Пушок": Reason.TEMPERAMENT,      # грайливий, а дитині 5
        }

    def test_wrong_columns_are_rejected(self, tmp_path):
        bad = tmp_path / "bad.csv"
        bad.write_text("name,minutes\nМурка,30\n", encoding="utf-8")
        with pytest.raises(ValueError, match=r"^Очікуються колонки name, temperament, status, "
                                             r"minutes_today, отримано: \['name', 'minutes'\]$"):
            load_schedule(bad)

    def test_bad_row_reports_line_number(self):
        gen = make_schedule_csv([("Мурка", "спокійний", "здоровий", 30),
                                 ("Шериф", "злий", "здоровий", 0)])
        path = next(gen)
        with pytest.raises(ValueError, match=r"^Рядок 3: Невідомий характер кота: «злий»$"):
            load_schedule(path)
        next(gen, None)


class TestYieldFixture:
    def test_file_exists_during_test_and_is_removed_after(self):
        gen = make_schedule_csv(SCHEDULE_ROWS)
        path = next(gen)                      # те, що pytest робить до тесту
        assert path.exists() and path.suffix == ".csv"
        next(gen, None)                       # те, що pytest робить після тесту
        assert not path.exists()

    def test_file_is_removed_even_if_test_fails(self, pytester, tmp_path):
        # вкладений сеанс pytest: тест із фікстурою schedule_csv записує шлях і падає
        seen = tmp_path / "seen.txt"
        pytester.makeconftest("from tests.conftest import schedule_csv  # noqa: F401")
        pytester.makepyfile(f"""
            def test_crashes(schedule_csv):
                open({str(seen)!r}, "w", encoding="utf-8").write(str(schedule_csv))
                assert False, "тест упав"
        """)
        # без плагіна playwright: його «м'які» перевірки не підтримують вкладений сеанс pytest
        pytester.runpytest("-p", "no:cacheprovider", "-p", "no:playwright").assert_outcomes(failed=1)
        path = seen.read_text(encoding="utf-8")
        assert path.endswith(".csv")
        assert not Path(path).exists()
