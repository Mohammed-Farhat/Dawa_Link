"""The final evaluation's world: the demo world, frozen (decision log BLD-D62).

    python -m dawalink.evals.final.world --build          the frozen database, and its numbers
    python -m dawalink.evals.final.world --fetch-travel   its road times, once (free)

The demo world is what a local DawaLink starts with: 60 invented pharmacies and 40
invented clients in all 26 districts (`ops/seed_demo.py`, `docs/demo_accounts.md`). For the
evaluation it is seeded once, with the demo's own seed, on the stage's Monday, into a
database of its own that every play copies. So every play of every run sees exactly the
same shelves, whatever day it is run on and whatever anyone clicked in a local database.

The road times between the clients' homes, the districts' centres and the pharmacies are
asked once from the routing service and kept in `eval/final/world/travel.json`, as for the
simulated world (`sim/travel_table.py`): a play makes no routing call.
"""

import argparse
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Connection, create_engine, insert, text

from dawalink.config import Settings, load_settings
from dawalink.db.models import TravelTimeCache
from dawalink.evals.scenarios.stage import start_of
from dawalink.ops.import_catalog import refresh_marks_from_folder
from dawalink.ops.seed_demo import DEFAULT_SEED, DEMO_CLIENTS, DEMO_PHARMACIES, seed_demo
from dawalink.routing import OpenRouteService
from dawalink.sim import database, travel_table
from dawalink.sim.world import SimClient, SimPharmacy, World

TEMPLATE = f"{database.PREFIX}_final_template"
# The moment the demo world is seeded for the evaluation: the stage's Monday morning. The
# stock's expiry dates are counted from this day.
SEEDED_AT = start_of(0, "10:00")
TRAVEL_FILE = Path("../eval/final/world/travel.json")
_NO_ID = uuid.UUID(int=0)


@dataclass(frozen=True)
class StagePharmacy(SimPharmacy):
    """A demo pharmacy as the stage sees one: `n` is its number (pharmacy07 is 7)."""

    row_id: uuid.UUID = _NO_ID
    owner_row_id: uuid.UUID = _NO_ID
    shown_name: str = ""

    @property
    def id(self) -> uuid.UUID:
        return self.row_id

    @property
    def owner_id(self) -> uuid.UUID:
        return self.owner_row_id

    @property
    def name(self) -> str:
        return self.shown_name


@dataclass(frozen=True)
class StageClient(SimClient):
    """A demo client as the stage sees one: `n` is its number (client12 is 12). `lat` and
    `lon` are where the client is: the place saved on the map, else the home town's
    centre, else the district's. `district` is the district the demo list gives, also for a
    client whose profile holds a place and no area."""

    row_id: uuid.UUID = _NO_ID
    name: str = ""

    @property
    def id(self) -> uuid.UUID:
        return self.row_id


_PHARMACIES = text(
    "SELECT p.id, p.owner_user_id, p.name, d.name, p.lat, p.lon, p.pickup_days "
    "FROM pharmacies p JOIN districts d ON d.id = p.district_id ORDER BY p.license_number"
)
_CLIENTS = text(
    "SELECT u.id, u.full_name, "
    "coalesce(c.home_lat, a.ref_lat, d.ref_lat), coalesce(c.home_lon, a.ref_lon, d.ref_lon) "
    "FROM users u JOIN client_profiles c ON c.user_id = u.id "
    "LEFT JOIN areas a ON a.id = c.home_area_id LEFT JOIN districts d ON d.id = c.district_id "
    "WHERE u.role = 'client' ORDER BY u.email"
)
_CENTRES = text("SELECT name, ref_lat, ref_lon FROM districts ORDER BY id")


def _lands(connection: Connection) -> World:
    pharmacies = tuple(
        StagePharmacy(
            n=n,
            district=district,
            lat=float(lat),
            lon=float(lon),
            schedule=0,
            pickup_days=pickup_days,
            row_id=row_id,
            owner_row_id=owner_id,
            shown_name=name,
        )
        for n, (row_id, owner_id, name, district, lat, lon, pickup_days) in enumerate(
            connection.execute(_PHARMACIES), start=1
        )
    )
    rows = connection.execute(_CLIENTS).all()
    if len(rows) != len(DEMO_CLIENTS) or len(pharmacies) != len(DEMO_PHARMACIES):
        raise RuntimeError("The frozen database does not hold the demo world: build it again.")
    clients = []
    for n, ((row_id, name, lat, lon), demo) in enumerate(zip(rows, DEMO_CLIENTS, strict=True), 1):
        if lat is None or lon is None:
            # A place on the map whose town this database doesn't list: never in the real one.
            raise RuntimeError(f"Demo client {n} has no place in this database.")
        clients.append(
            StageClient(
                n=n,
                district=demo.district,
                lat=float(lat),
                lon=float(lon),
                has_car=True,
                free="any",
                language="english",
                preference=None,
                row_id=row_id,
                name=name,
            )
        )
    return World(pharmacies, tuple(clients))


def build(settings: Settings) -> World:
    """Makes the frozen database again from nothing, and returns who is in it. Called at
    the start of every run: a database left by an older seed can't be played on."""
    where = database.fresh(settings, TEMPLATE)
    engine = create_engine(where.migrator)
    try:
        with engine.begin() as connection:
            seed_demo(connection, seed=DEFAULT_SEED, now=SEEDED_AT)
            refresh_marks_from_folder(connection)
            return _lands(connection)
    finally:
        engine.dispose()


def lands(settings: Settings) -> World:
    """Who is in the frozen database, as it stands."""
    engine = create_engine(database.addresses(settings).on(TEMPLATE).migrator)
    try:
        with engine.connect() as connection:
            return _lands(connection)
    finally:
        engine.dispose()


def _starting_points(settings: Settings, world: World) -> World:
    """The world with every district's centre added as a place a trip can start from: a
    client who says "I'm in Zahle" is searched for from there."""
    engine = create_engine(database.addresses(settings).on(TEMPLATE).migrator)
    try:
        with engine.connect() as connection:
            centres = connection.execute(_CENTRES).all()
    finally:
        engine.dispose()
    extra = tuple(
        StageClient(
            n=1000 + n,
            district=name,
            lat=float(lat),
            lon=float(lon),
            has_car=True,
            free="any",
            language="english",
            preference=None,
        )
        for n, (name, lat, lon) in enumerate(centres)
    )
    return World(world.pharmacies, (*world.clients, *extra))


def road_times() -> travel_table.Table | None:
    """The saved road times, or None before they were fetched: estimates are used then."""
    return travel_table.read(TRAVEL_FILE)


def prepare(
    world: World, table: travel_table.Table | None
) -> Callable[[Connection, datetime], None]:
    """What is left to do in each copy of the frozen database once a story's start is
    known: the road times, dated then (the app keeps one for 24 hours of its clock)."""

    def into(connection: Connection, now: datetime) -> None:
        if table is None:
            return
        rows = travel_table.cache_rows(table, world, now=now)
        for start in range(0, len(rows), 4_000):
            connection.execute(insert(TravelTimeCache), rows[start : start + 4_000])

    return into


_NUMBERS = text(
    "SELECT (SELECT count(*) FROM pharmacies), (SELECT count(*) FROM client_profiles), "
    "(SELECT count(*) FROM inventory_items), (SELECT count(DISTINCT product_id) FROM "
    "inventory_items), (SELECT count(*) FROM visible_listings(:today)), "
    "(SELECT min(expiry_date) FROM inventory_items), (SELECT max(expiry_date) FROM inventory_items)"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--fetch-travel", action="store_true")
    arguments = parser.parse_args()
    settings = load_settings()
    world = build(settings) if arguments.build or arguments.fetch_travel else lands(settings)
    engine = create_engine(database.addresses(settings).on(TEMPLATE).migrator)
    try:
        with engine.connect() as connection:
            numbers = connection.execute(_NUMBERS, {"today": SEEDED_AT.date()}).one()
    finally:
        engine.dispose()
    print(
        f"The frozen demo world, seeded for {SEEDED_AT.date()}: {numbers[0]} pharmacies, "
        f"{numbers[1]} clients, {numbers[2]} boxes of {numbers[3]} medicines, {numbers[4]} "
        f"listed that day, expiry dates from {numbers[5]} to {numbers[6]}."
    )
    if arguments.fetch_travel:
        if settings.ors_api_key is None:
            raise SystemExit("ORS_API_KEY is not set: the routing service can't be asked.")
        routing = OpenRouteService(
            api_key=settings.ors_api_key.get_secret_value(),
            base_url=settings.ors_url,
            timeout_s=travel_table.TIMEOUT_S,
        )
        table, requests = travel_table.fetch(routing, _starting_points(settings, world))
        TRAVEL_FILE.parent.mkdir(parents=True, exist_ok=True)
        travel_table.write(TRAVEL_FILE, table, fetched=date.today())
        missing = sum(
            trip is None for modes in table.values() for trips in modes.values() for trip in trips
        )
        print(f"{requests} requests, {len(table)} starting points, {missing} trips with no road")


if __name__ == "__main__":
    main()
