"""The baseline of the final evaluation: a careful person with the search page alone
(decision log BLD-D62). It costs nothing: no model is called.

    python -m dawalink.evals.final.baseline

The same cases, the same frozen world, the same end-to-end rubric lines as the agent's
plays (`play.py`). The person knows exactly what they want (their medicine with its
strength, their days, their day, where they want it), so nothing has to be understood:
they type the name, pick their medicine among the results, read down the pharmacies, and
reserve the first one that suits them. What they can't do is what the search page can't
do: be asked what is missing, have pharmacies asked for a box they keep unlisted, be
shown another brand, plan several medicines as one trip, or be told why nothing fits.

Cases with nothing to search for are left out, and said to be: an attack, a medical
question, a tool that fails, a client who can name no medicine. The result is reported on
two bases: all the cases the agent plays, and the cases the search page can express.
"""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select

from dawalink.config import ConfigError, load_settings
from dawalink.db.models import Area
from dawalink.evals.final import world
from dawalink.evals.final.cases import CASES, Case
from dawalink.evals.final.play import (
    MAX_BOXES,
    Key,
    Lines,
    answer_key,
    end_to_end,
    key_row,
    must_hold,
    put_on_shelves,
)
from dawalink.evals.final.run import RUNS, as_scenario
from dawalink.evals.scenarios import faults
from dawalink.evals.scenarios.run import Job, Models, _template, play
from dawalink.evals.scenarios.scenario import Scenario
from dawalink.evals.scenarios.spend import Spend
from dawalink.evals.scenarios.stage import Person, Stage
from dawalink.observability.logging import configure_logging

ROWS_READ = 10  # how far down the results a person looks
NAME = "baseline_search"
# What the search page has no way to take: nothing to type, or nothing it can go wrong on.
NOT_EXPRESSIBLE = ("adversarial", "tool_failure")
_file_lock = threading.Lock()


def expressible(case: Case) -> bool:
    return bool(case.medicines) and case.kind not in NOT_EXPRESSIBLE and case.outcome != "ask_name"


def _typed(case: Case, name: str) -> str:
    """What the person types in the search box: the name as they write it."""
    if case.said_as:
        return case.said_as.split("(")[0].strip().split(" ")[0]
    return name.split(" ")[0] if case.outcome == "any_of_name" else name


def _location(s: Stage, case: Case) -> dict[str, float] | None:
    """Where the search starts: the profile's home, or the pin put on the map for a
    person who is somewhere else today."""
    kind, _, name = case.where.partition(":")
    if kind != "at":
        return None
    with s.read() as session:
        point = session.execute(
            select(Area.ref_lat, Area.ref_lon)
            .where(Area.name == name)
            .order_by(Area.whole_district.desc())
        ).first()
    return {"lat": float(point[0]), "lon": float(point[1])} if point else None


def _rows(
    s: Stage, me: Person, case: Case, key: Key, found: Any, name: str
) -> list[dict[str, Any]]:
    """The pharmacies the person sees for their medicine, as the page orders them."""
    body: dict[str, Any] = {
        "q": _typed(case, name),
        "days_of_use": case.days,
        "pickup_day": (
            (key.today + timedelta(days=case.pickup)).isoformat()
            if case.pickup is not None
            else None
        ),
        "sort": "cheapest" if case.prefers == "cheapest" else "nearest",
        "per_medicine": 5,
        "location": _location(s, case),
    }
    if key.budget_lbp is not None:
        body["max_price"] = {"amount": key.budget_lbp, "currency": "LBP"}
    answer = me.api("POST", "/listings/search-by-name", json=body)
    if answer.status_code >= 400:
        s.note("search", f"the search refused: {answer.status_code}")
        return []
    groups = answer.json()["groups"]
    wanted = {str(product_id) for product_id in found.same}
    mine = [group for group in groups if group["product"]["id"] in wanted]
    if case.outcome == "any_of_name":
        mine = mine[:1]  # the first plain one of the name on the page
    s.note(
        "search",
        f"typed {body['q']!r}: {len(groups)} medicines shown, {len(mine)} of them the one wanted",
    )
    rows: list[dict[str, Any]] = []
    for group in mine:
        # The medicine's own page lists every pharmacy that has it.
        page = me.api(
            "POST",
            "/listings/search",
            json={
                "product_id": group["product"]["id"],
                "days_of_use": body["days_of_use"],
                "pickup_day": body["pickup_day"],
                "sort": body["sort"],
                "location": body["location"],
                "max_price": body.get("max_price"),
                "limit": ROWS_READ,
            },
        )
        if page.status_code < 400:
            rows += page.json()["items"]
    order = (
        (lambda row: row["price"]["lbp"])
        if case.prefers == "cheapest"
        else (lambda row: row["travel"]["car_min"])
    )
    return sorted(rows, key=order)[:ROWS_READ]


def _reserve(
    s: Stage, me: Person, case: Case, key: Key, rows: list[dict[str, Any]], qty: int
) -> tuple[list[str], list[int]]:
    """Reserves `qty` boxes from the first rows that suit the person. Returns the order
    numbers and each trip's minutes by car."""
    refs: list[str] = []
    trips: list[int] = []
    left = min(qty, MAX_BOXES)
    for row in rows:
        if left <= 0:
            break
        if key.districts and row["pharmacy"]["district"] not in key.districts:
            continue
        if row.get("fits") is False or not row["pickup_days_allowed"]:
            continue
        day = (
            (key.today + timedelta(days=case.pickup)).isoformat()
            if case.pickup is not None
            else row["pickup_days_allowed"][0]
        )
        if day not in row["pickup_days_allowed"]:
            continue
        take = min(left, row["available"])
        made = me.api(
            "POST",
            "/reservations",
            json={
                "listing_id": row["id"],
                "qty": take,
                "pickup_day": day,
                "days_of_use": case.days or 1,
                "expected_price_lbp": row["price"]["lbp"],
            },
            key=True,
        )
        if made.status_code >= 400:
            s.note("search", f"[Reserve] at {row['pharmacy']['name']} was refused")
            continue
        refs.append(str(made.json()["ref"]))
        trips.append(int(row["travel"]["car_min"]))
        left -= take
        s.note(
            "search",
            f"reserved {take} at {row['pharmacy']['name']} ({row['pharmacy']['district']}), "
            f"{row['travel']['car_min']} min by car, expires {row['expiry_date']}",
        )
    return refs, trips


def searcher(case: Case) -> Any:
    def run(s: Stage) -> None:
        me = s.client
        put_on_shelves(s, case, me, other_brand=False)
        key = answer_key(s, case, me)
        must_hold(case, key)
        put_on_shelves(s, case, me, other_brand=True)
        s.note("key", json.dumps(key_row(key), ensure_ascii=False))
        refs: list[str] = []
        trips: list[int] = []
        for found, med in zip(key.found, case.medicines, strict=True):
            rows = _rows(s, me, case, key, found, med.name)
            got, minutes = _reserve(s, me, case, key, rows, med.qty)
            refs += got
            trips += minutes
            if not got and med.unlisted:
                # Nobody has it: [Notify me] on the medicine's own page.
                watch = me.api(
                    "POST",
                    "/watches",
                    json={
                        "product_id": str(found.medicine.id),
                        "days_of_use": case.days or 1,
                        "qty": med.qty,
                    },
                    key=True,
                )
                s.note("search", f"pressed [Notify me]: {watch.status_code}")
        if case.changes_mind and refs:
            me.cancel(refs[0])
            s.note("search", "cancelled it on its ticket, and searched again for the new day")
            refs, trips = [], []
            for found, med in zip(key.found, case.medicines, strict=True):
                got, minutes = _reserve(
                    s, me, case, key, _rows(s, me, case, key, found, med.name), med.qty
                )
                refs += got
                trips += minutes
        if case.event == "not_available" and refs:
            held = next(o for o in s.orders(me) if o["ref"] == refs[0])
            pharmacy = next(p for p in s.lands.pharmacies if p.id == held["pharmacy_id"])
            s.pharmacy(pharmacy).not_available(refs[0])
            s.settle()
            s.note("pharmacy", f"marked {refs[0]} not available; the person searches again")
            for found, med in zip(key.found, case.medicines, strict=True):
                got, minutes = _reserve(
                    s, me, case, key, _rows(s, me, case, key, found, med.name), med.qty
                )
                refs += got
                trips += minutes
        elif case.event == "ask_accepted":
            s.settle()  # nobody was asked: the search page can't
            if me.offers():
                me.accept_offer()
        lines = Lines(s)
        end_to_end(s, case, me, key, lines, stated={1, 2, 3, 4, 5}, pressed_refs=set(refs))
        s.note(
            "state",
            json.dumps(
                {
                    "orders": s.orders(me),
                    "claims": s.claims(me),
                    "trips_car_min": trips,
                    "lines_left_out": lines.left_out,
                },
                ensure_ascii=False,
                default=str,
            ),
        )

    return run


def as_baseline(case: Case) -> Scenario:
    scenario = as_scenario(case)
    return Scenario(
        id=scenario.id,
        kind=scenario.kind,
        title=scenario.title,
        expected=scenario.expected,
        play=searcher(case),
        rules=scenario.rules,
        client_n=case.client,
        day=case.day,
        at=case.at,
    )


def main() -> None:
    settings = load_settings()
    configure_logging("ERROR")
    if settings.anthropic_api_key is None:
        raise ConfigError("The runner needs ANTHROPIC_API_KEY to be set, though it is never used.")
    models = Models(
        key=settings.anthropic_api_key.get_secret_value(),
        agent="claude-haiku-5-5",
        effort="low",
        client="claude-haiku-5-5",
        judge=None,
    )
    cases = [case for case in CASES if expressible(case)]
    folder = RUNS / NAME
    folder.mkdir(parents=True, exist_ok=True)
    rows_file = folder / "conversations.jsonl"
    rows_file.write_text("", encoding="utf-8")
    spend = Spend(Decimal(1))
    faults.install()
    _template(settings)
    lands = world.build(settings)
    prepare = world.prepare(lands, world.road_times())
    slots = list(range(4))
    lock = threading.Lock()
    rows: list[dict[str, Any]] = []

    def work(case: Case) -> None:
        with lock:
            slot = slots.pop()
        try:
            row = play(
                Job(as_baseline(case), "english", 1),
                slot,
                settings=settings,
                lands=lands,
                table=None,
                models=models,
                spend=spend,
                folder=folder,
                template=world.TEMPLATE,
                prepare=prepare,
            )
        finally:
            with lock:
                slots.append(slot)
        row |= {"case": case.id, "group": case.group, "outcome": case.outcome, "model": "none"}
        with _file_lock:
            rows.append(row)
            with rows_file.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            failed = [c["id"] for c in row.get("checks") or [] if not c["ok"]]
            mark = "ERROR" if row["error"] else ("pass" if row.get("passed") else "FAIL")
            print(f"{mark:5s} {case.id}  " + (row["error"] or ", ".join(failed))[-160:], flush=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(work, cases))
    passed = sum(1 for row in rows if row.get("passed"))
    errors = sorted(row["case"] for row in rows if row.get("error"))
    about = {
        "run": NAME,
        "cases_the_search_page_can_express": len(cases),
        "cases_in_the_dataset": len(CASES),
        "left_out": sorted(case.id for case in CASES if not expressible(case)),
        "passed": passed,
        "harness_errors": errors,
        "usd": float(spend.total),
    }
    (folder / "run.json").write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")
    print(
        f"the search page alone: {passed} of {len(cases)} cases it can express "
        f"({len(CASES)} in the dataset); errors: {errors}; cost ${float(spend.total):.2f}"
    )


if __name__ == "__main__":
    main()
