"""HTTP API котокафе «Мур»: доступність кота для спілкування."""
from datetime import datetime
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query
from pydantic import BaseModel

from mur.availability import AvailabilityService, Cat, Session
from mur.storage import journal_from_env

app = FastAPI(title="Котокафе «Мур»")

CATS = {
    1: Cat("Мурка", "спокійний"),
    2: Cat("Барсик", "грайливий"),
    3: Cat("Рижик", "норовливий", "на лікуванні"),
    4: Cat("Пушок", "грайливий"),
    5: Cat("Сажа", "спокійний"),
    6: Cat("Тигра", "норовливий"),
    7: Cat("Зефірка", "спокійний"),
    8: Cat("Бублик", "грайливий"),
}


class SystemClock:
    def now(self) -> datetime:
        return datetime.now()


class SilentNotifier:
    def daily_limit_reached(self, cat_name: str, minutes_today: int) -> None:
        pass


def seed(journal, day: datetime) -> None:
    """Демо-розклад на день: Барсик вичерпав ліміт, Пушок щойно відспілкувався 45 хв."""
    at = lambda h, m=0: day.replace(hour=h, minute=m, second=0, microsecond=0)  # noqa: E731
    journal.add("Барсик", Session(at(10), 45))
    journal.add("Барсик", Session(at(12), 45))
    journal.add("Пушок", Session(at(14, 15), 45))
    journal.add("Сажа", Session(at(11), 30))


JOURNAL = journal_from_env()
seed(JOURNAL, datetime.now())
SERVICE = AvailabilityService(SystemClock(), JOURNAL, SilentNotifier())


class AvailabilityOut(BaseModel):
    cat_id: int
    name: str
    available: bool
    reason: str | None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/cats/{cat_id}/availability", response_model=AvailabilityOut)
def cat_availability(
    cat_id: Annotated[int, Path(ge=1, le=10_000, description="id кота")],
    child_age: Annotated[int | None, Query(ge=0, le=17, description="вік дитини, якщо гість з дитиною")] = None,
    at: Annotated[datetime | None, Query(description="момент перевірки; за замовчуванням — зараз")] = None,
) -> AvailabilityOut:
    cat = CATS.get(cat_id)
    if cat is None:
        raise HTTPException(status_code=404, detail=f"Кота з id {cat_id} немає")
    try:
        reason = SERVICE.check(cat, child_age=child_age, at=at)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    return AvailabilityOut(cat_id=cat_id, name=cat.name, available=reason is None,
                           reason=reason.value if reason else None)
