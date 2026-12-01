"""Reference data, the demo seed and the whole preparation step (docs/05 §9, docs/12 §7)."""

import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Connection, create_engine, text

from dawalink.catalog.moph import CatalogRow, write_catalog
from dawalink.config import ConfigError
from dawalink.db.reference import (
    OSM_AREAS_FILE,
    read_areas,
    read_districts,
    seed_areas,
    seed_districts,
    seed_pricing_tiers,
)
from dawalink.domain.geo import Point, straight_line_km
from dawalink.domain.numbers import DISCOUNT_TIERS, NEAR_EXPIRY_MAX_DAYS
from dawalink.domain.pharmacy_details import clean_address, clean_name, clean_phone
from dawalink.domain.places import key
from dawalink.ops.build_catalog import CATALOG_FILE, DETAILS_FILE
from dawalink.ops.prepare_db import login_passwords, prepare
from dawalink.ops.seed_demo import (
    DEMO_CLIENTS,
    DEMO_PHARMACIES,
    STAPLES,
    NoCatalogYet,
    accounts_page,
    invented_names,
    refuse_without_a_catalog,
    seed_demo,
)
from dawalink.osm_places import FIRST_ID, script
from tests.conftest import DatabaseUrls, make_settings, run_as_admin
from tests.db import factories as make
from tests.db.factories import NOW, TODAY


class TestReferenceData:
    def test_lebanon_has_26_districts_in_9_governorates(self) -> None:
        districts = read_districts()

        assert len(districts) == 26
        assert len({d["id"] for d in districts}) == len({d["name"] for d in districts}) == 26
        assert len({d["governorate"] for d in districts}) == 9

    def test_every_reference_point_is_inside_lebanon(self) -> None:
        for district in read_districts():
            assert 33.0 <= float(district["ref_lat"]) <= 34.7, district["name"]  # type: ignore[arg-type]
            assert 35.1 <= float(district["ref_lon"]) <= 36.7, district["name"]  # type: ignore[arg-type]

    def test_every_district_can_be_named_as_a_whole(self) -> None:
        """BLD-D14: "I'm in Chouf" works, from the same point as picking the district."""
        districts = {(d["id"], d["name"], d["ref_lat"], d["ref_lon"]) for d in read_districts()}
        whole = {
            (a["id"], a["name"], a["ref_lat"], a["ref_lon"])
            for a in read_areas()
            if a["whole_district"]
        }

        assert whole == districts
        assert all(a["name"] == a["district"] for a in read_areas() if a["whole_district"])

    def test_every_area_is_in_a_known_district_and_near_it(self) -> None:
        """A typing mistake in a hand-written centre would send clients across the country."""
        centre = {d["name"]: Point(d["ref_lat"], d["ref_lon"]) for d in read_districts()}  # type: ignore[arg-type]
        areas = read_areas()

        assert len({a["id"] for a in areas}) == len(areas) > 100
        for area in areas:
            here = Point(area["ref_lat"], area["ref_lon"])  # type: ignore[arg-type]
            limit_km = 6 if area["district"] == "Beirut" else 25
            assert straight_line_km(here, centre[str(area["district"])]) <= limit_km, area["name"]
            assert 33.0 <= float(here.lat) <= 34.7, area["name"]
            assert 35.1 <= float(here.lon) <= 36.7, area["name"]

    def test_a_name_means_one_area(self) -> None:
        """No two hand-written areas are written alike, so none is ambiguous by accident."""
        seen: dict[str, str] = {}
        for area in read_areas():
            for name in (area["name"], *area["other_names"]):  # type: ignore[misc]
                assert key(name), name
                assert seen.setdefault(key(name), str(area["name"])) == area["name"], name

    def test_the_maps_places_are_in_lebanon_in_a_district_we_know(self) -> None:
        """BLD-D15: the generated file, as it is committed."""
        districts = {str(d["name"]) for d in read_districts()}
        last_hand_id = max(int(str(a["id"])) for a in read_areas())
        places = read_areas(OSM_AREAS_FILE)

        assert len(places) > 1_500
        assert len({p["id"] for p in places}) == len(places)
        for place in places:
            assert int(str(place["id"])) >= FIRST_ID > last_hand_id, place["name"]
            assert place["district"] in districts, place["name"]
            assert not place["whole_district"]
            assert 33.0 <= float(place["ref_lat"]) <= 34.7, place["name"]  # type: ignore[arg-type]
            assert 35.1 <= float(place["ref_lon"]) <= 36.7, place["name"]  # type: ignore[arg-type]

    def test_the_maps_names_are_plain_letters(self) -> None:
        """TH-58: volunteers type these names, and the agent reads them."""
        for place in read_areas(OSM_AREAS_FILE):
            for name in (place["name"], *place["other_names"]):  # type: ignore[misc]
                assert script(name) in ("latin", "arabic"), name
                assert len(key(name)) >= 2, name

    def test_inside_a_district_a_name_means_one_place(self) -> None:
        """Across both files: "which one?" never shows the client the same name twice."""
        seen: dict[tuple[str, str], int] = {}
        for area in (*read_areas(), *read_areas(OSM_AREAS_FILE)):
            for name in (area["name"], *area["other_names"]):  # type: ignore[misc]
                owner = seen.setdefault((str(area["district"]), key(name)), int(area["id"]))  # type: ignore[call-overload]
                assert owner == area["id"], (name, area["district"])

    def test_the_maps_file_credits_the_map(self) -> None:
        """The Open Database License asks for the credit wherever the data goes."""
        header = OSM_AREAS_FILE.read_text(encoding="utf-8").partition("id,area,")[0]

        assert "© OpenStreetMap contributors" in header
        assert "https://www.openstreetmap.org/copyright" in header

    def test_writing_it_twice_changes_nothing(self, db: Connection) -> None:
        seed_pricing_tiers(db)
        seed_districts(db)
        seed_areas(db)
        seed_areas(db)
        both = len(read_areas()) + len(read_areas(OSM_AREAS_FILE))
        assert db.execute(text("SELECT count(*) FROM areas")).scalar() == both
        assert db.execute(text("SELECT name FROM areas WHERE id = 101")).scalar() == "Hamra"

        tiers = db.execute(text("SELECT min_days, max_days, discount_pct FROM pricing_tiers")).all()
        assert sorted(tuple(t) for t in tiers) == sorted(DISCOUNT_TIERS)
        assert db.execute(text("SELECT count(*) FROM districts")).scalar() == 26

    def test_the_tiers_cover_the_whole_published_window_without_a_gap(self) -> None:
        """Every visible box has a price: days 0 to 180 each fall in exactly one tier (N-1, N-4)."""
        for days in range(NEAR_EXPIRY_MAX_DAYS + 1):
            assert sum(low <= days <= high for low, high, _ in DISCOUNT_TIERS) == 1, days


def stock_some_products(db: Connection, count: int = 12) -> None:
    key = "paracetamol=500mg | tablet"
    for number in range(count):
        make.product(db, equivalence_key=key if number < 6 else None)
    make.product(db, controlled=True, equivalence_key=key)


def snapshot(db: Connection) -> dict[str, Sequence[Any]]:
    return {
        "pharmacies": db.execute(
            text("SELECT id, name, lat, lon, pickup_days FROM pharmacies ORDER BY license_number")
        ).all(),
        "hours": db.execute(
            text("SELECT * FROM pharmacy_hours ORDER BY pharmacy_id, weekday, seq")
        ).all(),
        "items": db.execute(
            text(
                "SELECT id, pharmacy_id, batch, expiry_date, qty_on_hand "
                "FROM inventory_items ORDER BY id"
            )
        ).all(),
        "clients": db.execute(
            text("SELECT user_id, district_id FROM client_profiles ORDER BY 1")
        ).all(),
    }


class TestDemoWorld:
    """The lists the seed is written from (decision log BLD-D61): no database needed."""

    def test_every_district_has_a_pharmacy_and_a_client(self) -> None:
        districts = {str(d["name"]) for d in read_districts()}

        assert {pharmacy.district for pharmacy in DEMO_PHARMACIES} == districts
        assert {client.district for client in DEMO_CLIENTS} == districts

    def test_every_place_it_names_is_on_our_own_list_in_that_district(self) -> None:
        """A pharmacy stands on a real named place. A name we don't have would move it,
        silently, next to the district's centre."""
        ours = {
            (str(a["district"]), str(a["name"]))
            for a in (*read_areas(), *read_areas(OSM_AREAS_FILE))
            if not a["whole_district"]
        }
        named = [(p.district, p.place) for p in DEMO_PHARMACIES if p.place]

        assert set(named) <= ours
        assert len(set(named)) == len(named), "two pharmacies on one place"
        assert {(c.district, c.town) for c in DEMO_CLIENTS if c.town} <= ours
        assert all(c.town for c in DEMO_CLIENTS if c.on_map)

    def test_every_pharmacy_name_has_the_shape_a_registration_would_accept(self) -> None:
        """The name is the one pharmacy-typed text the assistant reads (TM-D2)."""
        names = [pharmacy.name for pharmacy in DEMO_PHARMACIES]

        assert all(clean_name(name) == name for name in names)
        assert len(set(names)) == len(names)
        assert {pharmacy.size for pharmacy in DEMO_PHARMACIES} == {"L", "M", "S"}

    def test_every_person_is_invented_once(self) -> None:
        assert len(invented_names()) == len(DEMO_PHARMACIES) + len(DEMO_CLIENTS)
        # The six demo clients there were before are still the first six.
        assert [client.name for client in DEMO_CLIENTS[:3]] == [
            "Rami Haddad",
            "Maya Khoury",
            "Karim Saade",
        ]

    def test_the_page_of_accounts_is_the_one_the_lists_give(self) -> None:
        """docs/demo_accounts.md is written by `seed_demo --list`: never by hand."""
        page = Path("../docs/demo_accounts.md").read_text(encoding="utf-8")

        assert page == accounts_page()
        assert "pharmacy60@demo.dawalink.test" in page
        assert "client40@demo.dawalink.test" in page


class TestDemoSeed:
    def test_it_adds_pharmacies_with_hours_clients_and_stock(self, db: Connection) -> None:
        stock_some_products(db)

        result = seed_demo(db, seed=42, now=NOW)

        assert (result.pharmacies, result.clients) == (len(DEMO_PHARMACIES), len(DEMO_CLIENTS))
        # Each pharmacy holds each of the 12 medicines, in one to three batches.
        assert result.pharmacies * 12 <= result.inventory_items <= result.pharmacies * 36
        assert (
            db.execute(text("SELECT count(DISTINCT pharmacy_id) FROM pharmacy_hours")).scalar()
            == result.pharmacies
        )
        statuses = db.execute(text("SELECT DISTINCT status FROM pharmacies")).scalars()
        assert set(statuses) == {"APPROVED"}

    def test_the_same_seed_gives_the_same_data(self, db: Connection) -> None:
        stock_some_products(db)

        with db.begin_nested() as first:
            seed_demo(db, seed=42, now=NOW)
            one = snapshot(db)
            first.rollback()
        with db.begin_nested() as second:
            seed_demo(db, seed=42, now=NOW)
            again = snapshot(db)
            second.rollback()
        seed_demo(db, seed=7, now=NOW)

        assert one == again
        assert snapshot(db)["pharmacies"] != one["pharmacies"]

    def test_every_demo_pharmacy_stands_on_a_named_place_of_its_district(
        self, db: Connection
    ) -> None:
        """Found by the owner on 2026-11-18: [Directions] to a pharmacy of Sidon led into
        the sea. The pins were random points around the district's centre."""
        stock_some_products(db)

        seed_demo(db, seed=42, now=NOW)

        pins = db.execute(
            text(
                "SELECT p.name, p.lat, p.lon, d.ref_lon, EXISTS (SELECT 1 FROM areas a "
                "WHERE a.district_id = p.district_id AND NOT a.whole_district "
                "AND a.ref_lat = p.lat AND a.ref_lon = p.lon) FROM pharmacies p "
                "JOIN districts d ON d.id = p.district_id"
            )
        ).all()
        assert len(pins) == len(DEMO_PHARMACIES)
        # On a named place; where the tests' short list has too few, east of the centre,
        # which in Lebanon is away from the sea.
        assert all(on_a_place or lon >= centre_lon for _, _, lon, centre_lon, on_a_place in pins)
        assert sum(on_a_place for *_, on_a_place in pins) >= 30
        assert len({(lat, lon) for _, lat, lon, _, _ in pins}) == len(pins)

    def test_with_the_maps_places_every_pharmacy_is_on_the_place_it_names(
        self, db: Connection
    ) -> None:
        """As in a real database, which has the towns and villages of the map too."""
        seed_areas(db)
        stock_some_products(db)

        seed_demo(db, seed=42, now=NOW)

        rows = db.execute(
            text(
                "SELECT p.license_number, p.lat, p.lon, p.address, (SELECT a.name FROM areas a "
                "WHERE a.district_id = p.district_id AND NOT a.whole_district "
                "AND a.ref_lat = p.lat AND a.ref_lon = p.lon ORDER BY a.name LIMIT 1) "
                "FROM pharmacies p ORDER BY p.license_number"
            )
        ).all()
        assert len({(lat, lon) for _, lat, lon, _, _ in rows}) == len(DEMO_PHARMACIES)
        for demo, (_, _, _, address, on_place) in zip(DEMO_PHARMACIES, rows, strict=True):
            assert on_place is not None, demo.name
            assert clean_address(address) == address
            if demo.place:
                assert demo.place in address, demo.name
        # A client with a town has it; one with a place on the map has no area at all.
        homes = db.execute(
            text(
                "SELECT u.email, c.district_id, c.home_area_id, c.home_lat FROM client_profiles c "
                "JOIN users u ON u.id = c.user_id ORDER BY u.email"
            )
        ).all()
        for client, (_, district_id, area_id, home_lat) in zip(DEMO_CLIENTS, homes, strict=True):
            if client.on_map:
                assert (district_id, area_id) == (None, None)
                assert home_lat is not None
            else:
                assert district_id is not None
                assert home_lat is None
                assert (area_id is not None) == (client.town is not None), client.name

    def test_no_controlled_medicine_is_ever_stocked(self, db: Connection) -> None:
        stock_some_products(db)

        seed_demo(db, seed=42, now=NOW)

        stocked = db.execute(
            text(
                "SELECT count(*) FROM inventory_items ii JOIN products p ON p.id = ii.product_id "
                "WHERE p.controlled"
            )
        ).scalar()
        assert stocked == 0

    def test_the_stock_covers_visible_early_release_and_private_boxes(self, db: Connection) -> None:
        stock_some_products(db)

        seed_demo(db, seed=42, now=NOW)

        zones = db.execute(
            text("SELECT DISTINCT expiry_zone(expiry_date - :today) FROM inventory_items"),
            {"today": TODAY},
        ).scalars()
        assert set(zones) == {"NEAR_EXPIRY", "EARLY_RELEASE", "PRIVATE"}
        visible = db.execute(
            text("SELECT count(*) FROM visible_listings(:today)"), {"today": TODAY}
        ).scalar()
        assert visible is not None
        assert visible > 50
        # Nothing is expired on the day of the seed, and the dates run to three years.
        first, last = db.execute(
            text("SELECT min(expiry_date), max(expiry_date) FROM inventory_items")
        ).one()
        assert first > TODAY
        assert (last - TODAY).days > 2 * 365

    def test_one_pharmacy_holds_the_same_medicine_with_several_expiry_dates(
        self, db: Connection
    ) -> None:
        stock_some_products(db)

        seed_demo(db, seed=42, now=NOW)

        batches = db.execute(
            text(
                "SELECT count(*), count(DISTINCT expiry_date) FROM inventory_items "
                "GROUP BY pharmacy_id, product_id"
            )
        ).all()
        assert all(boxes == dates for boxes, dates in batches)
        assert {boxes for boxes, _ in batches} == {1, 2, 3}
        # A box holds what a pharmacy could: never zero, never a barcode.
        assert db.execute(
            text("SELECT min(qty_on_hand), max(qty_on_hand) FROM inventory_items")
        ).one() == (1, 40)

    def test_a_well_known_medicine_is_on_most_shelves_and_an_injectable_on_none(
        self, db: Connection
    ) -> None:
        assert "panadol" in STAPLES
        panadol = make.product(db, moph_name="PANADOL 500", search_name="panadol 500")
        hospital = make.product(db, form_group="injectable_solution")
        insulin = make.product(
            db, moph_name="LANTUS", search_name="lantus", form_group="injectable_solution"
        )
        stock_some_products(db)

        seed_demo(db, seed=42, now=NOW)

        def shelves(product_id: Any) -> int:
            return db.execute(  # type: ignore[no-any-return]
                text(
                    "SELECT count(DISTINCT pharmacy_id) FROM inventory_items WHERE product_id = :p"
                ),
                {"p": product_id},
            ).scalar_one()

        assert shelves(panadol) > len(DEMO_PHARMACIES) // 2
        assert shelves(insulin) > len(DEMO_PHARMACIES) // 3
        assert shelves(hospital) == 0

    def test_the_pharmacies_details_are_invented_and_shaped_like_real_ones(
        self, db: Connection
    ) -> None:
        seed_demo(db, seed=42, now=NOW)

        rows = db.execute(
            text("SELECT name, address, phone, license_number, auto_list_days FROM pharmacies")
        ).all()

        for name, address, phone, licence, _ in rows:
            assert clean_name(name) == name
            assert clean_address(address) == address
            # The stored shape of a Lebanese number, in a range no code we know of uses.
            assert clean_phone(phone) == phone
            assert phone.startswith("+9612000")
            assert licence.startswith("DEMO-")
        assert len({phone for _, _, phone, _, _ in rows}) == len(rows)
        # Most pharmacies list everything inside the window; some hold boxes back.
        rules = [rule for *_, rule in rows]
        assert set(rules) <= {30, 60, 90, 180}
        assert rules.count(180) > len(rules) // 3

    def test_the_demo_accounts_cannot_log_in_yet_and_hold_no_real_details(
        self, db: Connection
    ) -> None:
        seed_demo(db, seed=42, now=NOW)

        users = db.execute(text("SELECT email, password_hash, full_name FROM users")).all()

        assert {u.password_hash for u in users} == {"!"}
        assert all(u.email.endswith("@demo.dawalink.test") for u in users)
        # Invented people: every name is ours, from the seed's own lists.
        assert {u.full_name for u in users} == invented_names()

    def test_without_a_catalog_it_still_adds_the_accounts(self, db: Connection) -> None:
        db.execute(text("DELETE FROM product_ingredients"))
        assert db.execute(text("SELECT count(*) FROM products")).scalar() == 0

        result = seed_demo(db, seed=42, now=NOW)

        assert (result.pharmacies, result.inventory_items) == (len(DEMO_PHARMACIES), 0)

    def test_the_commands_refuse_to_seed_without_a_product_to_stock(self, db: Connection) -> None:
        """A#19: only controlled products is no catalog either: none of them is stocked."""
        db.execute(text("DELETE FROM product_ingredients"))
        make.product(db, controlled=True)

        with pytest.raises(NoCatalogYet):
            refuse_without_a_catalog(db)

        make.product(db)
        refuse_without_a_catalog(db)


CATALOG = [
    CatalogRow(
        701 + n,
        "1/1",
        f"TESTAMOL {n}",
        "500mg",
        "20",
        "Tablet",
        "Maker",
        500_000 + n,
        "N02BE01",
        "G",
        "Paracetamol - 500mg",
    )
    for n in range(8)
]


@pytest.fixture
def catalog_folder(tmp_path: Path) -> Path:
    write_catalog(tmp_path / CATALOG_FILE, CATALOG)
    details = {
        "file_name": "WebMarketed-test.xls",
        "source_date": "2026-11-11",
        "lbp_per_usd": "89500.00",
        "rows_total": 9,
    }
    (tmp_path / DETAILS_FILE).write_text(json.dumps(details), encoding="utf-8")
    return tmp_path


def count(url: str, table: str) -> int:
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            return connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # type: ignore[no-any-return]
    finally:
        engine.dispose()


def test_preparing_an_empty_database_twice_gives_a_working_one(
    development_urls: DatabaseUrls, tmp_path: Path, catalog_folder: Path
) -> None:
    """docs/12 §7: logins, migrations, grants, reference data, the catalog and the demo data."""
    name = "dawalink_prepare_test"
    scratch = development_urls.on(name)
    run_as_admin(
        development_urls,
        f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)',
        f'CREATE DATABASE "{name}"',
    )
    settings = make_settings(
        scratch.app,
        tmp_path,
        demo_mode=True,
        database_admin_url=scratch.admin,
        database_migrator_url=scratch.migrator,
        database_retention_url=scratch.retention,
    )
    try:
        prepare(settings, wait_seconds=5, catalog_folder=catalog_folder)
        first = {t: count(scratch.app, t) for t in ("products", "pharmacies", "inventory_items")}
        prepare(settings, wait_seconds=5, catalog_folder=catalog_folder)
        second = {t: count(scratch.app, t) for t in ("products", "pharmacies", "inventory_items")}

        assert first == second
        assert (first["products"], first["pharmacies"]) == (8, len(DEMO_PHARMACIES))
        # Every pharmacy holds each of the 8 medicines, in one to three batches.
        assert len(DEMO_PHARMACIES) * 8 <= first["inventory_items"] <= len(DEMO_PHARMACIES) * 24
        assert count(scratch.app, "districts") == 26
        assert count(scratch.app, "pricing_tiers") == len(DISCOUNT_TIERS)
        assert count(scratch.app, "catalog_imports") == 1
    finally:
        run_as_admin(development_urls, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def test_without_demo_mode_or_a_catalog_file_it_only_builds_the_schema(
    development_urls: DatabaseUrls, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    name = "dawalink_prepare_test"
    scratch = development_urls.on(name)
    run_as_admin(
        development_urls,
        f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)',
        f'CREATE DATABASE "{name}"',
    )
    settings = make_settings(
        scratch.app,
        tmp_path,
        database_admin_url=scratch.admin,
        database_migrator_url=scratch.migrator,
        database_retention_url=scratch.retention,
    )
    try:
        prepare(settings, wait_seconds=5, catalog_folder=tmp_path / "nothing-here")

        assert count(scratch.app, "products") == 0
        assert count(scratch.app, "pharmacies") == 0
        assert count(scratch.app, "districts") == 26
    finally:
        run_as_admin(development_urls, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def test_demo_mode_without_a_catalog_stops_and_seeds_nothing_until_there_is_one(
    development_urls: DatabaseUrls, tmp_path: Path, catalog_folder: Path
) -> None:
    """A#19: demo pharmacies seeded before the catalog stayed without stock for good,
    because every later run saw pharmacies and skipped the seed."""
    name = "dawalink_prepare_test"
    scratch = development_urls.on(name)
    run_as_admin(
        development_urls,
        f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)',
        f'CREATE DATABASE "{name}"',
    )
    settings = make_settings(
        scratch.app,
        tmp_path,
        demo_mode=True,
        database_admin_url=scratch.admin,
        database_migrator_url=scratch.migrator,
        database_retention_url=scratch.retention,
    )
    try:
        with pytest.raises(NoCatalogYet, match="catalog is empty"):
            prepare(settings, wait_seconds=5, catalog_folder=tmp_path / "nothing-here")
        assert count(scratch.app, "pharmacies") == 0
        assert count(scratch.app, "districts") == 26

        prepare(settings, wait_seconds=5, catalog_folder=catalog_folder)

        assert count(scratch.app, "pharmacies") == len(DEMO_PHARMACIES)
        assert count(scratch.app, "inventory_items") >= len(DEMO_PHARMACIES) * 8
    finally:
        run_as_admin(development_urls, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def test_a_database_with_its_catalog_gets_the_prescription_marks_of_a_newer_file(
    development_urls: DatabaseUrls, tmp_path: Path, catalog_folder: Path
) -> None:
    """The catalog is imported only into an empty database, so the Ministry's no-prescription
    marks reached no database that already had its products. Now they do, both ways."""
    name = "dawalink_prepare_test"
    scratch = development_urls.on(name)
    run_as_admin(
        development_urls,
        f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)',
        f'CREATE DATABASE "{name}"',
    )
    settings = make_settings(
        scratch.app,
        tmp_path,
        database_admin_url=scratch.admin,
        database_migrator_url=scratch.migrator,
        database_retention_url=scratch.retention,
    )

    def without_notice() -> set[int]:
        engine = create_engine(scratch.app)
        try:
            with engine.connect() as connection:
                found = connection.execute(
                    text("SELECT moph_code FROM products WHERE NOT prescription_required")
                )
                return set(found.scalars())
        finally:
            engine.dispose()

    try:
        prepare(settings, wait_seconds=5, catalog_folder=catalog_folder)
        assert without_notice() == set()

        marked = [replace(r, otc_listed=r.code in (701, 702)) for r in CATALOG]
        write_catalog(catalog_folder / CATALOG_FILE, marked)
        prepare(settings, wait_seconds=5, catalog_folder=catalog_folder)
        assert without_notice() == {701, 702}

        # Without the file nothing is touched; with 702 taken off the list, it gets the
        # notice back.
        prepare(settings, wait_seconds=5, catalog_folder=tmp_path / "nothing-here")
        assert without_notice() == {701, 702}
        write_catalog(
            catalog_folder / CATALOG_FILE, [replace(r, otc_listed=r.code == 701) for r in CATALOG]
        )
        prepare(settings, wait_seconds=5, catalog_folder=catalog_folder)
        assert without_notice() == {701}
        assert count(scratch.app, "catalog_imports") == 1
    finally:
        run_as_admin(development_urls, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


class TestTheLoginsSettings:
    def settings(self, tmp_path: Path, urls: DatabaseUrls, **overrides: object) -> Any:
        values: dict[str, object] = {
            "database_admin_url": urls.admin,
            "database_migrator_url": urls.migrator,
            "database_retention_url": urls.retention,
        }
        return make_settings(urls.app, tmp_path, **(values | overrides))

    def test_all_four_addresses_are_needed(self, tmp_path: Path, urls: DatabaseUrls) -> None:
        settings = self.settings(
            tmp_path, urls, database_admin_url=None, database_retention_url=None
        )

        with pytest.raises(ConfigError, match="DATABASE_ADMIN_URL, DATABASE_RETENTION_URL"):
            login_passwords(settings)

    def test_each_address_must_use_its_own_login(self, tmp_path: Path, urls: DatabaseUrls) -> None:
        """The grants and a trigger name the logins, so the names are fixed."""
        settings = self.settings(tmp_path, urls, database_migrator_url=urls.admin)

        with pytest.raises(ConfigError, match="DATABASE_MIGRATOR_URL") as error:
            login_passwords(settings)

        assert "dawalink_migrator" in str(error.value)
        assert "local-only" not in str(error.value)

    def test_the_passwords_come_from_the_addresses(
        self, tmp_path: Path, urls: DatabaseUrls
    ) -> None:
        admin, migrator, passwords = login_passwords(self.settings(tmp_path, urls))

        assert (admin, migrator) == (urls.admin, urls.migrator)
        assert set(passwords) == {"dawalink_migrator", "dawalink_app", "dawalink_retention"}
        assert all(passwords.values())
