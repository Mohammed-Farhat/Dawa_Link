"""Who takes part in the real-world run, read from `backend/data/realworld/` (see its
README): the pharmacies, the clients, and each pharmacy's stock. The data stays in those
files, so a pharmacy, a client or a medicine is added there, without touching the code.

**The pharmacies are real.** Each one is the named pharmacy OpenStreetMap knows nearest to
a point (`near_lat`, `near_lon`), read from `backend/data/osm/pharmacies.json` (made by
`fetch_pharmacies`, ignored by git). Its real name and pin are used in the local run
only: every saved result calls it by its letter ("Pharmacy A"), because the run invents
its stock, its licence, its phone and how it behaves, and the repository is public.

**The clients are invented** but realistic: Lebanese names, real towns, the ways a client
can say where they live. Their accounts live in the run's own database only, and the
saved results show none of their details (the model never receives them either: the run
checks it, `leaks.py`).

The story starts on Tuesday 2026-12-01 at 09:00 in Beirut, so that every month-only
expiry date means the same number of days in every run.
"""

import csv
import re
from dataclasses import dataclass, field
from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal, cast

STORY_DAY = date(2026, 12, 1)  # a Tuesday
STORY_AT = "09:00"
EMAIL_DOMAIN = "realworld.dawalink.test"  # .test: no email can ever leave for a real inbox
DATA = Path(__file__).resolve().parents[4] / "data" / "realworld"

Lang = Literal["english", "arabizi", "arabic"]
LANGS: tuple[Lang, ...] = ("english", "arabizi", "arabic")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class DataError(ValueError):
    """A row of the data files is wrong: the message names the file, the row and why."""


@dataclass(frozen=True)
class Stock:
    """One row of a pharmacy's stock file: the Ministry's name and strength, the form when
    the name and strength alone name several medicines, the expiry month, the units."""

    name: str
    strength: str
    form: str | None
    expiry: str  # "2027-03": the last day of that month (R-D6)
    qty: int


@dataclass(frozen=True)
class PharmacyPlan:
    letter: str  # "A", "B", …: the only name the saved results use
    near: tuple[float, float]  # the nearest real pharmacy to this point is used
    district: str  # as `/districts` names it
    town: str  # for the address line the pharmacy types
    licence: str  # invented
    phone: str  # invented, Lebanese shape
    pickup_days: int
    auto_list_days: int  # N-54: when its boxes are listed by themselves
    # (weekday, open, close); Monday = 0. A weekday not listed is closed.
    hours: tuple[tuple[int, str, str], ...]
    stock: tuple[Stock, ...]
    # The admin first asks this one for more information (a wrong licence typed).
    needs_correction: bool = False


@dataclass(frozen=True)
class ClientPlan:
    key: str  # "rima": how the journeys and the saved results name this client
    first: str
    last: str
    birth: date
    phone: str | None
    lang: Lang
    # Where they live, one of the two ways (BLD-D42): a point on the map, or an area.
    home_place: tuple[float, float] | None = None
    district: str | None = None
    town: str | None = None
    # What the played client knows about themselves, for the model that plays them.
    # Never their name.
    about: tuple[str, ...] = field(default_factory=tuple)

    @property
    def email(self) -> str:
        return f"{self.first}.{self.last}@{EMAIL_DOMAIN}".lower()

    @property
    def full_name(self) -> str:
        return f"{self.first} {self.last}"


# --- reading the files -------------------------------------------------------------------


def _rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise DataError(f"{path} is missing.")
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [
            {key.strip(): (value or "").strip() for key, value in row.items() if key}
            for row in csv.DictReader(file)
        ]


def _hours(text: str, where: str) -> tuple[tuple[int, str, str], ...]:
    """ "Mon-Sat 08:00-21:00; Sun 10:00-14:00" → (weekday, open, close) for each day."""
    found: list[tuple[int, str, str]] = []
    for part in filter(None, (piece.strip() for piece in text.split(";"))):
        shape = re.fullmatch(r"(\w{3})(?:-(\w{3}))? (\d\d:\d\d)-(\d\d:\d\d)", part)
        if not shape or shape.group(1) not in WEEKDAYS or (shape.group(2) or "Mon") not in WEEKDAYS:
            raise DataError(f"{where}: hours {part!r}; write e.g. 'Mon-Sat 08:00-20:00'")
        first = WEEKDAYS.index(shape.group(1))
        last = WEEKDAYS.index(shape.group(2) or shape.group(1))
        found += [(day, shape.group(3), shape.group(4)) for day in range(first, last + 1)]
    return tuple(found)


def _stock(letter: str) -> tuple[Stock, ...]:
    path = DATA / "stock" / f"{letter}.csv"
    rows = []
    for n, row in enumerate(_rows(path), start=2):
        where = f"stock/{letter}.csv row {n}"
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", row.get("expiry", "")):
            raise DataError(f"{where}: expiry {row.get('expiry')!r}; write a month, e.g. 2027-03")
        if not row.get("quantity", "").isdigit() or int(row["quantity"]) < 1:
            raise DataError(f"{where}: quantity {row.get('quantity')!r}; write a number")
        if not row.get("product") or not row.get("strength"):
            raise DataError(f"{where}: the product and its strength are needed")
        rows.append(
            Stock(
                row["product"],
                row["strength"],
                row.get("form") or None,
                row["expiry"],
                int(row["quantity"]),
            )
        )
    return tuple(rows)


@cache
def pharmacies() -> tuple[PharmacyPlan, ...]:
    found = []
    for n, row in enumerate(_rows(DATA / "pharmacies.csv"), start=2):
        where = f"pharmacies.csv row {n}"
        try:
            found.append(
                PharmacyPlan(
                    letter=row["letter"],
                    near=(float(row["near_lat"]), float(row["near_lon"])),
                    district=row["district"],
                    town=row["town"],
                    licence=row["licence"],
                    phone=row["phone"],
                    pickup_days=int(row["pickup_days"]),
                    auto_list_days=int(row["auto_list_days"]),
                    hours=_hours(row["hours"], where),
                    stock=_stock(row["letter"]),
                    needs_correction=row.get("needs_correction", "").lower() == "yes",
                )
            )
        except (KeyError, ValueError) as error:
            if isinstance(error, DataError):
                raise
            raise DataError(f"{where}: {error}") from error
    letters = [plan.letter for plan in found]
    if len(set(letters)) != len(letters):
        raise DataError("pharmacies.csv: two pharmacies have the same letter")
    return tuple(found)


@cache
def clients() -> tuple[ClientPlan, ...]:
    found = []
    for n, row in enumerate(_rows(DATA / "clients.csv"), start=2):
        where = f"clients.csv row {n}"
        if row.get("lang") not in LANGS:
            raise DataError(f"{where}: lang must be one of {', '.join(LANGS)}")
        place = (float(row["home_lat"]), float(row["home_lon"])) if row.get("home_lat") else None
        if (place is None) == (not row.get("district")):
            raise DataError(f"{where}: give a home point (home_lat, home_lon) or a district")
        found.append(
            ClientPlan(
                key=row["key"],
                first=row["first"],
                last=row["last"],
                birth=date.fromisoformat(row["birth"]),
                phone=row.get("phone") or None,
                lang=cast(Lang, row["lang"]),
                home_place=place,
                district=row.get("district") or None,
                town=row.get("town") or None,
                about=tuple(
                    part.strip() for part in row.get("about", "").split("|") if part.strip()
                ),
            )
        )
    return tuple(found)


ADMIN_EMAIL = f"ops.team@{EMAIL_DOMAIN}"
ADMIN_NAME = "Ops Team"


def client(key: str) -> ClientPlan:
    return next(plan for plan in clients() if plan.key == key)


def pharmacy_plan(letter: str) -> PharmacyPlan:
    return next(plan for plan in pharmacies() if plan.letter == letter)
