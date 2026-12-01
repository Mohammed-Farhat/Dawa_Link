"""Checks the real-world run's data files after an edit, before a paid run:
python -m dawalink.evals.realworld.check_data   (inside `backend/`, with `--env-file ../.env`)

- every file reads (columns, dates, numbers, hours);
- every medicine of every stock file is one medicine of the catalog: its name and strength
  name exactly one product, or the `form` column chooses one; never a controlled one;
- every district is one the website lists;
- every pharmacy's point has a real pharmacy near it (OpenStreetMap), not taken twice.

It prints what each pharmacy holds: with and without a prescription, listed or private.
The local database must hold the catalog (`python -m dawalink.ops.prepare_db`).
"""

import math
import sys
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from dawalink.config import load_settings
from dawalink.db.models import District, Product
from dawalink.db.session import make_engine
from dawalink.domain.numbers import AUTO_LIST_CHOICES
from dawalink.evals.realworld.cast import STORY_DAY, DataError, clients, pharmacies
from dawalink.evals.realworld.onboard import real_pharmacies

# A real pharmacy farther than this from its point is probably not where it was meant.
FAR_KM = 3.0
LISTED_DAYS = 180  # N-1


def _last_day(month: str) -> date:
    year, number = (int(part) for part in month.split("-"))
    following = date(year + number // 12, number % 12 + 1, 1)
    return date.fromordinal(following.toordinal() - 1)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    problems: list[str] = []
    try:
        plans = pharmacies()
        people = clients()
    except DataError as error:
        print(f"WRONG: {error}")
        return 1
    settings = load_settings()
    sessions = sessionmaker(make_engine(settings.database_url))
    with sessions() as session:
        districts = set(session.execute(select(District.name)).scalars())
        for plan in plans:
            if plan.district not in districts:
                problems.append(f"Pharmacy {plan.letter}: no district {plan.district!r}")
            if plan.auto_list_days not in AUTO_LIST_CHOICES:
                problems.append(
                    f"Pharmacy {plan.letter}: auto_list_days must be one of {AUTO_LIST_CHOICES}"
                )
            if not 1 <= plan.pickup_days <= 3:
                problems.append(f"Pharmacy {plan.letter}: pickup_days must be 1 to 3")
        for field in ("licence", "phone"):
            values = [getattr(plan, field) for plan in plans]
            if len(set(values)) != len(values):
                problems.append(f"pharmacies.csv: two pharmacies have the same {field}")
        for person in people:
            if person.district and person.district not in districts:
                problems.append(f"client {person.key}: no district {person.district!r}")
        places = real_pharmacies()
        print(f"{len(plans)} pharmacies, {len(people)} clients\n")
        for plan in plans:
            place = places[plan.letter]
            km = 111 * math.hypot(
                place.lat - plan.near[0],
                (place.lon - plan.near[1]) * math.cos(math.radians(place.lat)),
            )
            if km > FAR_KM:
                problems.append(f"Pharmacy {plan.letter}: the nearest real one is {km:.1f} km away")
            counts = {"prescription": 0, "no prescription": 0, "listed": 0, "private": 0}
            for n, row in enumerate(plan.stock, start=2):
                found = session.execute(
                    select(Product.form_text, Product.prescription_required).where(
                        Product.moph_name == row.name,
                        Product.dosage_text == row.strength,
                        Product.controlled.is_(False),
                    )
                ).all()
                chosen = [f for f in found if row.form is None or f.form_text == row.form]
                where = f"stock/{plan.letter}.csv row {n} ({row.name} {row.strength})"
                if not found:
                    problems.append(f"{where}: not in the catalog (or controlled)")
                    continue
                if not chosen:
                    forms = sorted({f.form_text or "" for f in found})
                    problems.append(f"{where}: no form {row.form!r}; the catalog has {forms}")
                    continue
                if len({f.form_text for f in chosen}) > 1:
                    forms = sorted({f.form_text or "" for f in chosen})
                    problems.append(f"{where}: several forms, write one in `form`: {forms}")
                    continue
                counts[
                    "prescription" if chosen[0].prescription_required else "no prescription"
                ] += 1
                days = (_last_day(row.expiry) - STORY_DAY).days
                if days < 0:
                    problems.append(f"{where}: already expired on the story's day")
                counts["listed" if 0 <= days <= LISTED_DAYS else "private"] += 1
            print(
                f"Pharmacy {plan.letter} ({plan.district}, "
                f"{km:.1f} km from its point: {place.name}): "
                f"{len(plan.stock)} rows; "
                + ", ".join(f"{count} {what}" for what, count in counts.items())
            )
    print()
    for problem in problems:
        print("WRONG:", problem)
    print("All good." if not problems else f"{len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
