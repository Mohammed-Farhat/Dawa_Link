"""Invented pharmacies, stock and clients for the demo: python -m dawalink.ops.seed_demo

Everything is invented, and the same seed always gives the same data (docs/05 §9). The
demo world is the whole country: pharmacies and clients in each of the 26 districts, on
real named places, with made-up names (decision log BLD-D61).

The accounts can log in only when `DEMO_ACCOUNTS_PASSWORD` is set: they all get that one
password (`set_demo_passwords`). Without it no password matches them.

`python -m dawalink.ops.seed_demo --list` prints the accounts as docs/demo_accounts.md.
"""

import argparse
import random
import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import structlog
from sqlalchemy import Connection, create_engine, func, insert, select, update

from dawalink.config import load_settings, required
from dawalink.db.models import (
    Area,
    ClientProfile,
    District,
    InventoryItem,
    Pharmacy,
    PharmacyHours,
    Product,
    User,
)
from dawalink.domain.clock import SystemClock, beirut_date
from dawalink.domain.geo import rounded
from dawalink.observability.logging import configure_logging

log = structlog.get_logger(__name__)

DEFAULT_SEED = 42
# No password hash has this shape, so these accounts can't log in until one is set.
NO_PASSWORD = "!"
DEMO_DOMAIN = "demo.dawalink.test"


@dataclass(frozen=True)
class DemoPharmacy:
    district: str
    # A town or neighbourhood of our own list of places (data/areas.csv, areas_osm.csv).
    # None: the named place nearest to the district's own centre, its main town.
    place: str | None
    # Made up. Any likeness to a real pharmacy is a coincidence.
    name: str
    # How much it stocks: "L" a big town pharmacy, "M", "S" a village one.
    size: str


# In the order of their emails: pharmacy01@..., pharmacy02@..., and so on.
DEMO_PHARMACIES: tuple[DemoPharmacy, ...] = (
    DemoPharmacy("Beirut", "Hamra", "Sanawbar Pharmacy", "L"),
    DemoPharmacy("Beirut", "Achrafieh", "Daraj Pharmacy", "L"),
    DemoPharmacy("Beirut", "Verdun", "Qamar Pharmacy", "L"),
    DemoPharmacy("Beirut", "Mar Elias", "Rayhan Pharmacy", "M"),
    DemoPharmacy("Beirut", "Tariq el Jdideh", "Bayader Pharmacy", "L"),
    DemoPharmacy("Beirut", "Badaro", "Horsh Pharmacy", "M"),
    DemoPharmacy("Matn", "Jdeideh", "Nahr Pharmacy", "L"),
    DemoPharmacy("Matn", "Antelias", "Mawj Pharmacy", "L"),
    DemoPharmacy("Matn", "Bourj Hammoud", "Araz Pharmacy", "L"),
    DemoPharmacy("Matn", "Sin el Fil", "Dawwar Pharmacy", "M"),
    DemoPharmacy("Matn", "Broummana", "Snoubar Hill Pharmacy", "M"),
    DemoPharmacy("Matn", "Bikfaya", "Karaz Pharmacy", "S"),
    DemoPharmacy("Baabda", "Hazmieh", "Tallet Al Ward Pharmacy", "L"),
    DemoPharmacy("Baabda", "Hadath", "Saha Pharmacy", "L"),
    DemoPharmacy("Baabda", "Chiyah", "Bustan Pharmacy", "M"),
    DemoPharmacy("Baabda", "Haret Hreik", "Rawda Pharmacy", "L"),
    DemoPharmacy("Baabda", "Hammana", "Wadi Al Karaz Pharmacy", "S"),
    DemoPharmacy("Aley", None, "Balakon Pharmacy", "M"),
    DemoPharmacy("Aley", "Choueifat", "Zaytoun Pharmacy", "L"),
    DemoPharmacy("Aley", "Bhamdoun", "Sahar Pharmacy", "S"),
    DemoPharmacy("Chouf", "Damour", "Mawz Pharmacy", "M"),
    DemoPharmacy("Chouf", "Baakline", "Sindyan Pharmacy", "M"),
    DemoPharmacy("Keserwan", "Jounieh", "Khalij Pharmacy", "L"),
    DemoPharmacy("Keserwan", "Zouk Mosbeh", "Nawl Pharmacy", "M"),
    DemoPharmacy("Keserwan", "Ghazir", "Qarmid Pharmacy", "S"),
    DemoPharmacy("Keserwan", "Ajaltoun", "Thalj Pharmacy", "S"),
    DemoPharmacy("Jbeil", None, "Abjad Pharmacy", "L"),
    DemoPharmacy("Jbeil", "Amchit", "Nakhil Pharmacy", "M"),
    DemoPharmacy("Tripoli", None, "Saa Pharmacy", "L"),
    DemoPharmacy("Tripoli", None, "Qalaa Pharmacy", "L"),
    DemoPharmacy("Tripoli", None, "Khan Pharmacy", "M"),
    DemoPharmacy("Tripoli", "El Mina", "Fanar Pharmacy", "M"),
    DemoPharmacy("Akkar", "Halba", "Sahl Pharmacy", "M"),
    DemoPharmacy("Akkar", "Al Qoubaiyat", "Shouh Pharmacy", "S"),
    DemoPharmacy("Miniyeh-Danniyeh", "Minieh", "Laymoun Pharmacy", "M"),
    DemoPharmacy("Zgharta", None, "Joz Pharmacy", "M"),
    DemoPharmacy("Zgharta", "Ehden", "Nabaa Pharmacy", "S"),
    DemoPharmacy("Koura", "Amioun", "Zayt Pharmacy", "M"),
    DemoPharmacy("Batroun", None, "Sour Al Bahr Pharmacy", "M"),
    DemoPharmacy("Batroun", "Chekka", "Sakhr Pharmacy", "S"),
    DemoPharmacy("Bsharri", None, "Wadi Pharmacy", "S"),
    DemoPharmacy("Zahle", None, "Karma Pharmacy", "L"),
    DemoPharmacy("Zahle", "Chtaura", "Mafraq Pharmacy", "M"),
    DemoPharmacy("Zahle", "Bar Elias", "Qamh Pharmacy", "M"),
    DemoPharmacy("West Beqaa", "Joub Jannine", "Buhaira Pharmacy", "M"),
    DemoPharmacy("Rashaya", None, "Jabal Al Sheikh Pharmacy", "S"),
    DemoPharmacy("Baalbek", None, "Aamoud Pharmacy", "L"),
    DemoPharmacy("Baalbek", "Deir El Ahmar", "Loz Pharmacy", "S"),
    DemoPharmacy("Hermel", None, "Assi Pharmacy", "S"),
    DemoPharmacy("Sidon", None, "Qalaat Al Bahr Pharmacy", "L"),
    DemoPharmacy("Sidon", "Ghazieh", "Bayyara Pharmacy", "M"),
    DemoPharmacy("Sidon", "Abra", "Zahr Al Laymoun Pharmacy", "M"),
    DemoPharmacy("Tyre", None, "Urjuwan Pharmacy", "L"),
    DemoPharmacy("Tyre", "Qana", "Jalil Pharmacy", "S"),
    DemoPharmacy("Jezzine", None, "Shallal Pharmacy", "S"),
    DemoPharmacy("Nabatieh", None, "Hakoura Pharmacy", "L"),
    DemoPharmacy("Nabatieh", "Habboush", "Zaatar Pharmacy", "S"),
    DemoPharmacy("Marjeyoun", None, "Marj Pharmacy", "M"),
    DemoPharmacy("Hasbaya", None, "Hasbani Pharmacy", "S"),
    DemoPharmacy("Bint Jbeil", None, "Rummana Pharmacy", "M"),
)


@dataclass(frozen=True)
class DemoClient:
    # Invented. Real-looking on purpose: the agent's redaction is tried against names a
    # person could have.
    name: str
    district: str
    # The home town, from our own list of places. None: only the district is given.
    town: str | None = None
    # True: the home is a place put on the map (the town's centre), with no area given.
    # A client gives a place or an area, never both (decision log BLD-D42).
    on_map: bool = False


# In the order of their emails: client01@..., client02@..., and so on. The first six are
# the demo clients there were before 2026-12-01, unchanged.
DEMO_CLIENTS: tuple[DemoClient, ...] = (
    DemoClient("Rami Haddad", "Beirut"),
    DemoClient("Maya Khoury", "Beirut"),
    DemoClient("Karim Saade", "Matn"),
    DemoClient("Lina Mansour", "Baabda"),
    DemoClient("Ziad Nassar", "Tripoli"),
    DemoClient("Hala Abboud", "Sidon"),
    DemoClient("Nour Fakhoury", "Beirut", "Achrafieh"),
    DemoClient("Omar Itani", "Beirut", "Tariq el Jdideh"),
    DemoClient("Tala Sabbagh", "Beirut", "Verdun", on_map=True),
    DemoClient("Elie Maalouf", "Matn", "Antelias"),
    DemoClient("Joelle Azar", "Matn", "Broummana", on_map=True),
    DemoClient("Hadi Zein", "Baabda", "Hadath"),
    DemoClient("Rana Darwish", "Baabda", "Haret Hreik"),
    DemoClient("Samir Kanaan", "Aley", "Choueifat"),
    DemoClient("Dima Hamdan", "Chouf", "Baakline"),
    DemoClient("Fadi Rahme", "Chouf", "Damour", on_map=True),
    DemoClient("Nadine Farah", "Keserwan", "Jounieh"),
    DemoClient("Tarek Chami", "Keserwan", "Ajaltoun"),
    DemoClient("Sara Harb", "Jbeil", "Amchit"),
    DemoClient("Georges Tannous", "Batroun", "Chekka"),
    DemoClient("Mira Awad", "Koura", "Amioun"),
    DemoClient("Tony Yammine", "Zgharta", "Ehden"),
    DemoClient("Rita Nehme", "Bsharri"),
    DemoClient("Khaled Merhi", "Tripoli", "El Mina"),
    DemoClient("Bilal Yassine", "Miniyeh-Danniyeh", "Minieh"),
    DemoClient("Mahmoud Osman", "Akkar", "Halba"),
    DemoClient("Carla Daher", "Akkar", "Al Qoubaiyat", on_map=True),
    DemoClient("Zeina Karam", "Zahle", "Chtaura"),
    DemoClient("Walid Sleiman", "West Beqaa", "Joub Jannine"),
    DemoClient("Ghada Abou Zeid", "Rashaya"),
    DemoClient("Hassan Fayad", "Baalbek"),
    DemoClient("Ali Hijazi", "Hermel"),
    DemoClient("Jana Kassem", "Sidon", "Ghazieh"),
    DemoClient("Hussein Chahine", "Tyre"),
    DemoClient("Layal Hachem", "Tyre", "Qana"),
    DemoClient("Charbel Moussa", "Jezzine"),
    DemoClient("Aya Hammoud", "Nabatieh"),
    DemoClient("Nabil Jaber", "Marjeyoun", "Khiam"),
    DemoClient("Roula Ghanem", "Hasbaya"),
    DemoClient("Ahmad Bazzi", "Bint Jbeil", "Tibnine"),
)

# Invented pharmacists, one per pharmacy: a first name and a family name by position.
_FIRST_NAMES = (
    "Antoine", "Rima", "Jad", "Hiba", "Marwan", "Souad", "Paul", "Amal", "Wissam", "Mona",
    "Ibrahim", "Lara", "Michel", "Fatima", "Ramzi", "Najwa", "Sami", "Hanan", "Youssef", "Dalal",
)  # fmt: skip
_FAMILY_NAMES = (
    "Abi Khalil", "Barakat", "Chalhoub", "Dagher", "Eid", "Frem", "Ghosn", "Hobeika", "Issa",
    "Jabbour", "Kfoury", "Lahoud", "Matar", "Najjar", "Obeid", "Rizk", "Salameh", "Tabet",
    "Wehbe", "Zogheib",
)  # fmt: skip


def pharmacist_name(number: int) -> str:
    """The invented pharmacist of demo pharmacy `number` (1 is the first). No two of the
    first 400 share a name."""
    index = number - 1
    first = _FIRST_NAMES[index % len(_FIRST_NAMES)]
    family = _FAMILY_NAMES[(index * 3 + index // len(_FIRST_NAMES)) % len(_FAMILY_NAMES)]
    return f"{first} {family}"


def invented_names() -> set[str]:
    """Every person's name the seed writes: all of them ours."""
    return {client.name for client in DEMO_CLIENTS} | {
        pharmacist_name(number) for number in range(1, len(DEMO_PHARMACIES) + 1)
    }


def pharmacy_email(number: int) -> str:
    return f"pharmacy{number:02d}@{DEMO_DOMAIN}"


def client_email(number: int) -> str:
    return f"client{number:02d}@{DEMO_DOMAIN}"


# Invented street names for the addresses.
_STREETS = (
    "Main Road", "Market Street", "Municipality Street", "School Street", "Old Souk Street",
    "Station Road", "Public Garden Street", "Bakery Street", "Fountain Square", "Upper Road",
)  # fmt: skip

ALL_WEEK = range(7)
MONDAY_TO_SATURDAY = range(6)
# Opening hours as (days, [(opens, closes)]) in minutes after midnight. Listed more than
# once: more common.
SCHEDULES: tuple[tuple[range, tuple[tuple[int, int], ...]], ...] = (
    (MONDAY_TO_SATURDAY, ((8 * 60, 21 * 60),)),
    (MONDAY_TO_SATURDAY, ((8 * 60, 21 * 60),)),
    (MONDAY_TO_SATURDAY, ((9 * 60, 19 * 60),)),
    (MONDAY_TO_SATURDAY, ((8 * 60, 13 * 60), (16 * 60, 20 * 60))),
    (ALL_WEEK, ((8 * 60, 22 * 60),)),
    (ALL_WEEK, ((8 * 60, 22 * 60),)),
    (ALL_WEEK, ((0, 24 * 60),)),
)
# Each pharmacy's own rule: its boxes are listed by themselves at this many days left or
# fewer (docs/04 N-54). Most keep 180, which lists everything inside the window.
LISTING_RULES = (180, 180, 180, 180, 180, 180, 180, 90, 90, 60, 60, 30)
# How many different medicines a pharmacy holds, by its size.
PRODUCTS_BY_SIZE = {"L": (300, 420), "M": (200, 300), "S": (120, 200)}
# The chance that a pharmacy of each size holds a well-known medicine at all.
STAPLE_CHANCE = {"L": 0.8, "M": 0.65, "S": 0.5}
# Days until expiry, as (from, to, weight): from a few days to three years. About six
# boxes in ten are inside the 180 days that can be listed, one in ten is in the
# early-release zone, three in ten are private stock.
EXPIRY_RANGES = (
    (2, 14, 5),
    (15, 30, 8),
    (31, 90, 20),
    (91, 180, 25),
    (181, 270, 12),
    (271, 540, 15),
    (541, 1095, 15),
)
# How many batches (boxes with their own expiry date) of one medicine a pharmacy holds.
BATCHES = (1, 1, 1, 1, 1, 1, 2, 2, 2, 3)
# Medicines most people know by name, which most pharmacies hold. A name here is the
# first word of the Ministry's name; one that the catalog doesn't carry is skipped.
STAPLES = frozenset((
    "panadol", "adol", "doliprane", "efferalgan", "brufen", "profinal", "advil", "voltaren",
    "cataflam", "aspicot", "aspirin", "plavix", "concor", "tenormin", "amlor", "coversyl",
    "diovan", "cozaar", "micardis", "atacand", "aprovel", "lasix", "aldactone", "crestor",
    "glucophage", "amaryl", "diamicron", "januvia", "janumet", "galvus", "euthyrox",
    "nexium", "gaviscon", "maalox", "motilium", "buscopan", "imodium", "flagyl",
    "augmentin", "ospamox", "zithromax", "klacid", "ciprobay", "tavanic", "zinnat",
    "suprax", "ventolin", "seretide", "symbicort", "singulair", "zyrtec", "claritine",
    "aerius", "xyzal", "otrivin", "daflon", "arcoxia", "celebrex", "neurobion", "xarelto",
    "eliquis", "lantus", "novorapid", "fucidin", "bepanthen", "canesten", "daktarin",
    "fervex", "ponstan", "colchicine", "zyloric", "dulcolax", "duphalac", "duspatalin",
    "spasfon", "betaserc", "tanakan", "isoptin", "cordarone", "lanoxin", "sintrom",
    "vastarel", "avodart", "omnic", "caltrate",
))  # fmt: skip


@dataclass(frozen=True)
class SeedResult:
    pharmacies: int
    clients: int
    inventory_items: int


def _uuid(numbers: random.Random) -> uuid.UUID:
    return uuid.UUID(int=numbers.getrandbits(128), version=4)


# Two demo pharmacies of a district are at least this far apart, in degrees (about 800 m):
# far enough for travel times to differ.
_APART = Decimal("0.008")
_Pin = tuple[Decimal, Decimal]


def _apart(pin: _Pin, others: Sequence[_Pin]) -> bool:
    return all(abs(pin[0] - lat) >= _APART or abs(pin[1] - lon) >= _APART for lat, lon in others)


def _places_near_the_centre(connection: Connection, district_id: int) -> list[tuple[_Pin, str]]:
    """The district's named towns and neighbourhoods, the nearest to its own centre first."""
    centre_lat, centre_lon = connection.execute(
        select(District.ref_lat, District.ref_lon).where(District.id == district_id)
    ).one()

    def far(pin: _Pin) -> Decimal:
        return (pin[0] - centre_lat) ** 2 + (pin[1] - centre_lon) ** 2

    named: dict[_Pin, str] = {}
    for name, lat, lon in connection.execute(
        select(Area.name, Area.ref_lat, Area.ref_lon)
        .where(Area.district_id == district_id, Area.whole_district.is_(False))
        .order_by(Area.name)
    ):
        named.setdefault((lat, lon), name)
    return sorted(named.items(), key=lambda place: (far(place[0]), place[0]))


def _east_of_the_centre(connection: Connection, district_id: int) -> Iterator[_Pin]:
    """Pins for a district with too few named places (the tests' short list): east of its
    centre, which in Lebanon is away from the sea."""
    centre_lat, centre_lon = connection.execute(
        select(District.ref_lat, District.ref_lon).where(District.id == district_id)
    ).one()
    step = 0
    while True:
        yield (centre_lat, centre_lon + _APART * step)
        step += 1


def land_pins(connection: Connection, district_id: int, count: int) -> list[_Pin]:
    """Where pharmacies of a district can stand: the centres of its named towns and
    neighbourhoods, the nearest to the district's own centre first, about 800 m apart.

    A random point around the centre, as at first, put pharmacies of a coastal town in the
    sea (the owner found Sidon's there on 2026-11-18, through [Directions]). A named
    place's centre is where people live. The same district always gets the same pins.
    """
    pins: list[_Pin] = []
    for pin, _ in _places_near_the_centre(connection, district_id):
        if len(pins) == count:
            break
        if _apart(pin, pins):
            pins.append(pin)
    spare = _east_of_the_centre(connection, district_id)
    while len(pins) < count:
        pin = next(spare)
        if _apart(pin, pins):
            pins.append(pin)
    return pins


def demo_pins(
    connection: Connection, district_id: int, places: Sequence[str | None]
) -> list[tuple[_Pin, str | None]]:
    """A pin and the name of its place for each demo pharmacy of one district, in order.

    A pharmacy with a named place stands on that place's centre. One without, or whose
    place isn't in this database's list, takes the named place nearest to the district's
    centre that is still free and about 800 m from the others. The name is None only for
    a pin that no named place could give.
    """
    by_name = {name: pin for pin, name in _places_near_the_centre(connection, district_id)}
    chosen: list[tuple[_Pin, str | None] | None] = [
        (by_name[place], place) if place in by_name else None for place in places
    ]
    taken = [spot[0] for spot in chosen if spot is not None]
    free = iter(_places_near_the_centre(connection, district_id))
    spare = _east_of_the_centre(connection, district_id)
    for index, spot in enumerate(chosen):
        if spot is not None:
            continue
        found: tuple[_Pin, str | None] | None = next(
            ((pin, name) for pin, name in free if _apart(pin, taken)), None
        )
        while found is None:
            pin = next(spare)
            if _apart(pin, taken):
                found = (pin, None)
        chosen[index] = found
        taken.append(found[0])
    return [spot for spot in chosen if spot is not None]


@dataclass(frozen=True)
class _Stockable:
    id: uuid.UUID
    brand: str  # the first word of its name, in small letters
    in_a_group: bool  # other products have the same ingredients, strength and form


def _stockable_products(connection: Connection) -> list[_Stockable]:
    rows = connection.execute(
        select(Product.id, Product.search_name, Product.equivalence_key, Product.form_group)
        .where(Product.controlled.is_(False))
        .order_by(Product.moph_code)
    ).all()
    group_size: dict[str, int] = {}
    for _, _, key, _ in rows:
        if key:
            group_size[key] = group_size.get(key, 0) + 1
    return [
        _Stockable(
            id=product_id,
            brand=(search_name or "").split(" ", 1)[0],
            in_a_group=bool(key and group_size[key] >= 3),
        )
        for product_id, search_name, key, form_group in rows
        # A hospital's injectables are not what a neighbourhood pharmacy keeps; a
        # well-known one (an insulin) still is.
        if not (form_group or "").startswith("injectable")
        or (search_name or "").split(" ", 1)[0] in STAPLES
    ]


def _shelf(
    numbers: random.Random,
    size: str,
    staples: dict[str, list[uuid.UUID]],
    others: list[uuid.UUID],
) -> list[uuid.UUID]:
    """The medicines one pharmacy holds: most of the well-known ones, each in about half
    to nearly all of its strengths and packs, then others up to what a pharmacy of its
    size keeps."""
    low, high = PRODUCTS_BY_SIZE[size]
    wanted = numbers.randrange(low, high + 1)
    shelf: list[uuid.UUID] = []
    for brand in sorted(staples):
        if numbers.random() < STAPLE_CHANCE[size]:
            products = staples[brand]
            # A pharmacy that sells Concor has most of its strengths, not one of ten: a
            # client who names a strength should find it near home.
            held = max(1, round(len(products) * numbers.uniform(0.4, 0.9)))
            shelf.extend(numbers.sample(products, held))
    rest = max(0, wanted - len(shelf))
    shelf.extend(numbers.sample(others, min(rest, len(others))))
    return shelf


def _expiry(numbers: random.Random, today: date) -> date:
    ranges = [(low, high) for low, high, _ in EXPIRY_RANGES]
    weights = [weight for _, _, weight in EXPIRY_RANGES]
    low, high = numbers.choices(ranges, weights)[0]
    return today + timedelta(days=numbers.randrange(low, high + 1))


def _boxes(
    numbers: random.Random, pharmacy_id: uuid.UUID, product_id: uuid.UUID, today: date
) -> list[dict[str, Any]]:
    """One medicine on one shelf: one to three batches, each with its own expiry date."""
    boxes: list[dict[str, Any]] = []
    for _ in range(numbers.choice(BATCHES)):
        batch, expiry = f"B{numbers.randrange(10_000, 100_000)}", _expiry(numbers, today)
        if any(expiry == box["expiry_date"] for box in boxes):
            continue  # two batches of one medicine never share a date: that would be one box
        few = numbers.random() < 0.8
        boxes.append(
            {
                "id": _uuid(numbers),
                "pharmacy_id": pharmacy_id,
                "product_id": product_id,
                "batch": batch,
                "expiry_date": expiry,
                "qty_on_hand": numbers.randrange(1, 13) if few else numbers.randrange(13, 41),
            }
        )
    return boxes


def seed_demo(connection: Connection, *, seed: int, now: datetime) -> SeedResult:
    """Adds the demo data inside the caller's transaction. `now` comes from the app clock."""
    today = beirut_date(now)
    numbers = random.Random(seed)
    districts = dict(connection.execute(select(District.name, District.id)).all())
    users: list[dict[str, Any]] = []
    pharmacies: list[dict[str, Any]] = []
    hours: list[dict[str, Any]] = []
    profiles: list[dict[str, Any]] = []

    pins: dict[int, tuple[_Pin, str | None]] = {}
    for district in dict.fromkeys(pharmacy.district for pharmacy in DEMO_PHARMACIES):
        its = [n for n, pharmacy in enumerate(DEMO_PHARMACIES) if pharmacy.district == district]
        places = [DEMO_PHARMACIES[n].place for n in its]
        pins.update(zip(its, demo_pins(connection, districts[district], places), strict=True))

    sizes: dict[uuid.UUID, str] = {}
    for index, demo in enumerate(DEMO_PHARMACIES):
        number = index + 1
        user_id, pharmacy_id = _uuid(numbers), _uuid(numbers)
        (lat, lon), place = pins[index]
        sizes[pharmacy_id] = demo.size
        users.append(
            {
                "id": user_id,
                "email": pharmacy_email(number),
                "password_hash": NO_PASSWORD,
                "role": "pharmacist",
                "full_name": pharmacist_name(number),
                "email_verified_at": now,
            }
        )
        street = numbers.choice(_STREETS)
        where = f"{place}, {demo.district}" if place and place != demo.district else demo.district
        pharmacies.append(
            {
                "id": pharmacy_id,
                "owner_user_id": user_id,
                "name": demo.name,
                "address": f"{street}, {where}",
                "license_number": f"DEMO-{number:04d}",
                # No Lebanese area or mobile code we know of starts with 2 (they are 1,
                # 3 to 9, 7x and 81), so these should be nobody's phone. A client sees
                # the number on an "ask the pharmacist first" card.
                "phone": f"+9612000{number:04d}",
                "district_id": districts[demo.district],
                # The centre of a named place of the district: on land.
                "lat": lat,
                "lon": lon,
                "pickup_days": numbers.choice((1, 1, 2, 3)),
                "auto_list_days": numbers.choice(LISTING_RULES),
                "status": "APPROVED",
                "approved_at": now,
            }
        )
        days, ranges = numbers.choice(SCHEDULES)
        hours.extend(
            {
                "pharmacy_id": pharmacy_id,
                "weekday": weekday,
                "seq": seq,
                "open_minute": opens,
                "close_minute": closes,
            }
            for weekday in days
            for seq, (opens, closes) in enumerate(ranges, start=1)
        )

    towns: dict[tuple[int, str], tuple[int, _Pin]] = {
        (district_id, name): (area_id, (lat, lon))
        for area_id, district_id, name, lat, lon in connection.execute(
            select(Area.id, Area.district_id, Area.name, Area.ref_lat, Area.ref_lon).where(
                Area.whole_district.is_(False)
            )
        )
    }
    for number, client in enumerate(DEMO_CLIENTS, start=1):
        user_id = _uuid(numbers)
        users.append(
            {
                "id": user_id,
                "email": client_email(number),
                "password_hash": NO_PASSWORD,
                "role": "client",
                "full_name": client.name,
                "email_verified_at": now,
            }
        )
        first_name, _, last_name = client.name.partition(" ")
        district_id = districts[client.district]
        town = towns.get((district_id, client.town)) if client.town else None
        profile: dict[str, Any] = {
            "user_id": user_id,
            "status": "ACTIVE",
            "district_id": district_id,
            "home_area_id": None,
            "home_lat": None,
            "home_lon": None,
            "first_name": first_name,
            "last_name": last_name or None,
        }
        if town is not None and client.on_map:
            # A place on the map and nothing else: no district is ever derived from it.
            point = rounded(*town[1])
            profile.update(district_id=None, home_lat=point.lat, home_lon=point.lon)
        elif town is not None:
            profile["home_area_id"] = town[0]
        profiles.append(profile)

    connection.execute(insert(User), users)
    connection.execute(insert(Pharmacy), pharmacies)
    connection.execute(insert(PharmacyHours), hours)
    connection.execute(insert(ClientProfile), profiles)

    stockable = _stockable_products(connection)
    staples: dict[str, list[uuid.UUID]] = {}
    for product in stockable:
        if product.brand in STAPLES:
            staples.setdefault(product.brand, []).append(product.id)
    in_groups = [p.id for p in stockable if p.brand not in STAPLES and p.in_a_group]
    alone = [p.id for p in stockable if p.brand not in STAPLES and not p.in_a_group]
    numbers.shuffle(in_groups)
    numbers.shuffle(alone)
    # Mostly medicines that other makers sell too: that is where another brand exists.
    others = in_groups[:1200] + alone[:400]

    items: list[dict[str, Any]] = []
    for pharmacy in pharmacies:
        for product_id in _shelf(numbers, sizes[pharmacy["id"]], staples, others):
            for box in _boxes(numbers, pharmacy["id"], product_id, today):
                items.append({**box, "last_edited_at": now})
    for start in range(0, len(items), 5_000):
        connection.execute(insert(InventoryItem), items[start : start + 5_000])
    return SeedResult(len(pharmacies), len(profiles), len(items))


DEMO_EMAILS = f"%@{DEMO_DOMAIN}"


def set_demo_passwords(connection: Connection, password: str) -> int:
    """Gives every demo account this password. Safe to run again. Returns how many."""
    # Imported here: the seed itself needs no login code.
    from dawalink.services import auth

    auth.check_strength(password)
    changed = connection.execute(
        update(User)
        .where(User.email.like(DEMO_EMAILS))
        .values(password_hash=auth.hash_password(password))
    )
    return int(changed.rowcount)


def accounts_page() -> str:
    """docs/demo_accounts.md: every demo account, so that anyone can log in as one.
    Written from the lists above; a test keeps the file and the lists the same."""
    lines = [
        "# The demo accounts",
        "",
        "**In short:** a local DawaLink starts with "
        f"{len(DEMO_PHARMACIES)} invented pharmacies and {len(DEMO_CLIENTS)} invented "
        "clients, in all 26 districts of Lebanon. Log in as any of them at "
        "http://localhost:5173 with the email below and **the demo password written in "
        "the README** (the same one for every demo account and on every clone; it is the "
        "`DEMO_ACCOUNTS_PASSWORD` line of `.env.example`, which `python setup_env.py` "
        "copies into your `.env`).",
        "",
        "- Every name is made up. A likeness to a real pharmacy or person is a coincidence.",
        "- Each pharmacy stands on the centre of a real named place (a town or a "
        "neighbourhood), taken from our own list of places. Where no place is named below, "
        "it is the named place nearest to the district's centre.",
        "- The phone numbers and licence numbers are invented. The phones start with "
        "`+961 2`, which no Lebanese area or mobile code we know of does.",
        "- The stock is drawn again whenever an empty database is prepared: the expiry "
        "dates run from a few days to three years after that day.",
        "- This page is written by `python -m dawalink.ops.seed_demo --list` "
        "(inside `backend/`). Don't edit it by hand.",
        "",
        "## Pharmacies",
        "",
        "A pharmacy's login opens the pharmacy's portal. Size is how much it stocks: "
        "L about 300 to 420 medicines, M 200 to 300, S 120 to 200.",
        "",
        "| Email | Pharmacy | District | Place | Size |",
        "|---|---|---|---|---|",
    ]
    for number, pharmacy in enumerate(DEMO_PHARMACIES, start=1):
        place = pharmacy.place or "(nearest to the centre)"
        lines.append(
            f"| `{pharmacy_email(number)}` | {pharmacy.name} | {pharmacy.district} | "
            f"{place} | {pharmacy.size} |"
        )
    lines += [
        "",
        "## Clients",
        "",
        "A client gave either an area (a district, with or without a town) or a place on "
        "the map, never both. No client has a reservation, a request or a chat yet.",
        "",
        "| Email | Name | Home |",
        "|---|---|---|",
    ]
    for number, client in enumerate(DEMO_CLIENTS, start=1):
        if client.on_map:
            home = f"A place on the map, in {client.town} ({client.district})"
        elif client.town:
            home = f"{client.town}, {client.district}"
        else:
            home = client.district
        lines.append(f"| `{client_email(number)}` | {client.name} | {home} |")
    lines += [
        "",
        "## The admin",
        "",
        "There is no demo admin. An admin is made with a command, which asks for a "
        "password and shows the authenticator key once (see the README).",
        "",
    ]
    return "\n".join(lines)


def has_pharmacies(connection: Connection) -> bool:
    return bool(connection.execute(select(func.count()).select_from(Pharmacy)).scalar_one())


class NoCatalogYet(Exception):
    """Demo pharmacies seeded before the catalog would stay without stock for good: every
    later run sees pharmacies and skips the seed (docs/12 §7)."""


def refuse_without_a_catalog(connection: Connection) -> None:
    """Called before seeding: the demo data needs products a pharmacy may hold."""
    stockable = connection.execute(
        select(func.count()).select_from(Product).where(Product.controlled.is_(False))
    ).scalar_one()
    if not stockable:
        raise NoCatalogYet(
            "Demo mode is on but the catalog is empty, so no demo pharmacy was created: "
            "they would have no stock, for good. The built catalog is in the repository "
            "(backend/data/moph/catalog.csv and catalog.json): check that both files are "
            "there, or build them again with the three commands of the README's section "
            "'The medicine catalog' (inside backend/: python -m dawalink.ops.fetch_moph "
            "--date <list date>, then fetch_otc_list, then build_catalog). Then build the "
            "images again (docker compose build: the catalog file is copied into the "
            "backend image) and start again. Or set DEMO_MODE=false in .env to start with "
            "no demo data."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--list", action="store_true", help="print docs/demo_accounts.md and change nothing"
    )
    arguments = parser.parse_args()
    if arguments.list:
        print(accounts_page(), end="")
        return
    settings = load_settings()
    configure_logging(settings.log_level)
    (migrator_url,) = required(settings, "database_migrator_url")
    engine = create_engine(migrator_url)
    try:
        with engine.begin() as connection:
            if has_pharmacies(connection):
                log.info("demo_seed_skipped", reason="pharmacies already exist")
            else:
                refuse_without_a_catalog(connection)
                result = seed_demo(connection, seed=arguments.seed, now=SystemClock().now())
                log.info(
                    "demo_seeded",
                    pharmacies=result.pharmacies,
                    clients=result.clients,
                    inventory_items=result.inventory_items,
                )
            # Only in demo mode, as prepare_db does: the settings judge the password in AWS
            # only then (config.py).
            if settings.demo_mode and settings.demo_accounts_password is not None:
                accounts = set_demo_passwords(
                    connection, settings.demo_accounts_password.get_secret_value()
                )
                log.info("demo_passwords_set", accounts=accounts)
    except NoCatalogYet as stopped:
        raise SystemExit(str(stopped)) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
