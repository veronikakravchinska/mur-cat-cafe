"""Доступність кота для спілкування з гостями котокафе «Мур».

Правило: не більше 90 хв на день; після 45 хв поспіль — 15 хв відпочинку;
діти до 7 років — лише з «спокійними» котами; кіт на лікуванні недоступний.
Рішення щодо неоднозначностей (Н1–Н7) — у docs/test-design.md.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Protocol

DAILY_LIMIT_MIN = 90       # хвилин спілкування на день
SERIES_LIMIT_MIN = 45      # хвилин поспіль до обов'язкового відпочинку
REST_MIN = 15              # тривалість відпочинку; коротша пауза не розриває серію (Н3)
CALM_AGE = 7               # діти, молодші за 7 років, — лише до спокійних котів (Н5)
OPEN_HOUR, CLOSE_HOUR = 10, 22   # кафе працює 10:00–22:00 (Н4)

TEMPERAMENTS = ("спокійний", "грайливий", "норовливий")
STATUSES = ("здоровий", "на лікуванні")
CALM = "спокійний"
TREATMENT = "на лікуванні"


class Reason(Enum):
    """Чому кота зараз не можна взяти (Н1); порядок оголошення = пріоритет (Н2)."""
    TREATMENT = "кіт на лікуванні"
    DAILY_LIMIT = "денний ліміт 90 хв вичерпано"
    REST = "кіт відпочиває після 45 хв поспіль"
    TEMPERAMENT = "дітям до 7 років — лише спокійні коти"


@dataclass(frozen=True)
class Cat:
    name: str
    temperament: str
    status: str = "здоровий"

    def __post_init__(self):
        # невідомий характер чи статус ловимо ще при створенні картки (Н7)
        if self.temperament not in TEMPERAMENTS:
            raise ValueError(f"Невідомий характер кота: «{self.temperament}»")
        if self.status not in STATUSES:
            raise ValueError(f"Невідомий статус кота: «{self.status}»")


def refusal_reason(cat: Cat, minutes_today: int, series_min: int, pause_min: int,
                   child_age: int | None = None) -> Reason | None:
    """Причина, чому кіт зараз недоступний, або None, якщо його можна взяти.

    minutes_today — хвилин спілкування сьогодні; series_min — тривалість останньої серії
    сеансів; pause_min — скільки хвилин минуло після останнього сеансу.
    """
    for label, value in (("хвилин за день", minutes_today), ("хвилин поспіль", series_min),
                         ("хвилин паузи", pause_min)):
        if value < 0:
            raise ValueError(f"Кількість {label} не може бути від'ємною: {value}")
    if child_age is not None and child_age < 0:
        raise ValueError(f"Вік дитини не може бути від'ємним: {child_age}")

    if cat.status == TREATMENT:
        return Reason.TREATMENT
    if minutes_today >= DAILY_LIMIT_MIN:
        return Reason.DAILY_LIMIT
    if series_min >= SERIES_LIMIT_MIN and pause_min < REST_MIN:
        return Reason.REST
    if child_age is not None and child_age < CALM_AGE and cat.temperament != CALM:
        return Reason.TEMPERAMENT
    return None


def ensure_open(moment: datetime) -> None:
    """Перевіряти доступність можна лише в години роботи кафе (ЛР4: помилка правила → 400 в API)."""
    if not OPEN_HOUR <= moment.hour < CLOSE_HOUR:
        raise ValueError(f"Кафе працює з {OPEN_HOUR}:00 до {CLOSE_HOUR}:00, "
                         f"перевірка на {moment:%H:%M} неможлива")


@dataclass(frozen=True)
class Session:
    start: datetime
    minutes: int

    @property
    def end(self) -> datetime:
        return self.start + timedelta(minutes=self.minutes)


class Clock(Protocol):
    def now(self) -> datetime: ...


class InteractionLog(Protocol):
    def add(self, cat_name: str, session: Session) -> None: ...
    def sessions(self, cat_name: str) -> list[Session]: ...


class HallNotifier(Protocol):
    def daily_limit_reached(self, cat_name: str, minutes_today: int) -> None: ...


class AvailabilityService:
    """Рахує хвилини з журналу спілкування і застосовує правило до поточного моменту."""

    def __init__(self, clock: Clock, log: InteractionLog, notifier: HallNotifier):
        self.clock = clock
        self.log = log
        self.notifier = notifier

    def _today(self, cat_name: str, moment: datetime | None = None) -> list[Session]:
        today = (moment or self.clock.now()).date()
        # сеанс належить дню, коли почався (Н4)
        return sorted((s for s in self.log.sessions(cat_name) if s.start.date() == today),
                      key=lambda s: s.start)

    def minutes_today(self, cat_name: str) -> int:
        return sum(s.minutes for s in self._today(cat_name))

    def check(self, cat: Cat, child_age: int | None = None, at: datetime | None = None) -> Reason | None:
        moment = at or self.clock.now()
        ensure_open(moment)
        sessions = self._today(cat.name, moment)
        series, pause = 0, REST_MIN          # без сеансів сьогодні кіт відпочив
        previous = None
        for s in sessions:
            gap = (s.start - previous.end).total_seconds() / 60 if previous else REST_MIN
            series = series + s.minutes if gap < REST_MIN else s.minutes
            previous = s
        if previous is not None:
            pause = int((moment - previous.end).total_seconds() // 60)
        minutes_today = sum(s.minutes for s in sessions)
        return refusal_reason(cat, minutes_today, series, max(pause, 0), child_age)

    def record_session(self, cat: Cat, start: datetime, minutes: int) -> None:
        if minutes <= 0:
            raise ValueError(f"Тривалість сеансу має бути додатною: {minutes}")
        before = self.minutes_today(cat.name)
        self.log.add(cat.name, Session(start, minutes))
        after = self.minutes_today(cat.name)
        # сповіщаємо один раз — у момент, коли кіт уперше за день досяг ліміту
        if before < DAILY_LIMIT_MIN <= after:
            self.notifier.daily_limit_reached(cat.name, after)
