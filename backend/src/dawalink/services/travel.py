"""Travel times from a client's location to pharmacies (docs/rules.md R-RT, docs/api.md §8
"Routing").

Two halves, kept apart on purpose:
- `travel_to` and `legs` run inside a transaction and never touch the network. They read
  the 24-hour cache and fall back to the straight-line estimate.
- asking the routing service happens outside any transaction: `missing` says what to
  ask for, `fetch` asks, `store` keeps the answer. So a slow network never holds a
  database connection, let alone a lock.
"""

import threading
import time
import uuid
import weakref
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as upsert

from dawalink.db.models import Area, Conversation, District, Pharmacy, TravelTimeCache
from dawalink.domain.geo import Point, Travel, cell, estimate, rounded
from dawalink.domain.numbers import (
    AUTOMATIC_REACH_CAR_MIN,
    ROUTING_PAUSE_AFTER_FAILURE_S,
    TRAVEL_CACHE_TTL,
)
from dawalink.domain.planning import CLIENT, Leg
from dawalink.domain.vocabulary import LocationSource
from dawalink.services.context import Tx
from dawalink.services.errors import Code, ServiceError

log = structlog.get_logger(__name__)

Mode = Literal["car", "walk"]
MODES: tuple[Mode, Mode] = ("car", "walk")


@dataclass(frozen=True)
class Location:
    """Where a client is, for one search, chat or request. Rounded; never sent to the LLM."""

    point: Point
    source: Literal["shared", "district", "area"]
    district_id: int | None = None
    # The area the client named in chat, when the point is that area's centre.
    area_id: int | None = None


class RoutingService(Protocol):
    """A road-time provider (OpenRouteService in production)."""

    def road_times(
        self, origins: Mapping[str, Point], destinations: Mapping[uuid.UUID, Point], mode: Mode
    ) -> Mapping[tuple[str, uuid.UUID], tuple[int, float]]:
        """`{(origin key, pharmacy): (minutes, km)}` for every pair it could route.

        One call for all the pairs. Raises on any failure or timeout (N-41).
        """
        ...


@dataclass(frozen=True)
class Wanted:
    """The road times that aren't cached yet: what to ask the routing service for."""

    origins: Mapping[str, Point]  # by cache cell
    destinations: Mapping[uuid.UUID, Point]

    def __bool__(self) -> bool:
        return bool(self.origins and self.destinations)


def shared_location(lat: float | str, lon: float | str) -> Location:
    """The location a client shared from their phone, rounded to about 100 m (N-43)."""
    try:
        return Location(rounded(lat, lon), "shared")
    except (ValueError, ArithmeticError):
        raise ServiceError(Code.VALIDATION_ERROR, "That isn't a valid location.") from None


def district_location(tx: Tx, district_id: int) -> Location:
    """A district's reference point, for a client who picked a district (R-S2)."""
    district = tx.session.get(District, district_id)
    if district is None:
        raise ServiceError(Code.VALIDATION_ERROR, "Unknown district.")
    return Location(Point(district.ref_lat, district.ref_lon), "district", district_id)


def area_location(tx: Tx, area_id: int) -> Location:
    """The centre of an area the client named in chat, rounded like any location (R-S2)."""
    area = tx.session.get(Area, area_id)
    if area is None:
        raise ServiceError(Code.VALIDATION_ERROR, "Unknown area.")
    return Location(rounded(area.ref_lat, area.ref_lon), "area", area.district_id, area.id)


def conversation_location(tx: Tx, conversation: Conversation) -> Location | None:
    """The location kept on a chat or a request thread, or None when it has none."""
    if conversation.loc_lat is None or conversation.loc_lon is None:
        return None
    point = Point(conversation.loc_lat, conversation.loc_lon)
    if conversation.loc_area_id is not None:
        area = tx.session.get_one(Area, conversation.loc_area_id)
        return Location(point, "area", area.district_id, area.id)
    if conversation.loc_source == LocationSource.DISTRICT:
        return Location(point, "district")
    return Location(point, "shared")


def _pins(tx: Tx, pharmacy_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, Point]:
    rows = tx.session.execute(
        select(Pharmacy.id, Pharmacy.lat, Pharmacy.lon).where(Pharmacy.id.in_(pharmacy_ids))
    )
    return {pharmacy_id: Point(lat, lon) for pharmacy_id, lat, lon in rows}


def _cached(
    tx: Tx, cells: Sequence[str], pharmacy_ids: Sequence[uuid.UUID]
) -> dict[tuple[str, uuid.UUID], dict[str, tuple[int, float]]]:
    """Fresh road times, by (origin cell, pharmacy), then by mode."""
    rows = tx.session.execute(
        select(
            TravelTimeCache.origin_cell,
            TravelTimeCache.pharmacy_id,
            TravelTimeCache.mode,
            TravelTimeCache.minutes,
            TravelTimeCache.km,
        ).where(
            TravelTimeCache.origin_cell.in_(cells),
            TravelTimeCache.pharmacy_id.in_(pharmacy_ids),
            TravelTimeCache.source == "road",
            TravelTimeCache.computed_at > tx.now - TRAVEL_CACHE_TTL,
        )
    ).all()
    found: dict[tuple[str, uuid.UUID], dict[str, tuple[int, float]]] = {}
    for origin_cell, pharmacy_id, mode, minutes, km in rows:
        found.setdefault((origin_cell, pharmacy_id), {})[mode] = (minutes, float(km))
    return found


def _between(origin: Point, pin: Point, modes: Mapping[str, tuple[int, float]] | None) -> Travel:
    """The road time when both modes are cached; otherwise the straight-line estimate."""
    if modes and "car" in modes and "walk" in modes:
        return Travel(
            car_min=modes["car"][0], walk_min=modes["walk"][0], km=modes["car"][1], source="road"
        )
    return estimate(origin, pin)


def travel_to(
    tx: Tx, origin: Location, pharmacy_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Travel]:
    """The travel time to each pharmacy: from the cache, or the straight-line estimate."""
    if not pharmacy_ids:
        return {}
    here = cell(origin.point)
    cached = _cached(tx, [here], pharmacy_ids)
    return {
        pharmacy_id: _between(origin.point, pin, cached.get((here, pharmacy_id)))
        for pharmacy_id, pin in _pins(tx, pharmacy_ids).items()
    }


def legs(tx: Tx, origin: Location, pharmacy_ids: Sequence[uuid.UUID]) -> dict[tuple[str, str], Leg]:
    """Every leg a multi-pharmacy plan can use: client to pharmacy, and pharmacy to pharmacy.

    The keys are what the planner expects: `CLIENT` and the pharmacies' IDs as text (R-RT2).
    """
    pins = _pins(tx, pharmacy_ids)
    # Every start keeps its own legs. Two starts can share a map square (a client next to
    # a pharmacy, two pharmacies side by side): they share the cached road time, not the leg.
    starts = [(CLIENT, origin.point)] + [(str(pid), pin) for pid, pin in pins.items()]
    cached = _cached(tx, sorted({cell(point) for _, point in starts}), list(pins))
    result: dict[tuple[str, str], Leg] = {}
    for start, point in starts:
        for pharmacy_id, pin in pins.items():
            if start == str(pharmacy_id):
                continue
            way = _between(point, pin, cached.get((cell(point), pharmacy_id)))
            result[(start, str(pharmacy_id))] = Leg(way.car_min, way.walk_min, way.source)
    return result


def within_reach(travel: Travel) -> bool:
    """Close enough for automatic offers and early-release asks (R-RT3, N-23)."""
    return travel.car_min <= AUTOMATIC_REACH_CAR_MIN


# --- Asking the routing service -------------------------------------------------------


def missing(
    tx: Tx, origin: Location, pharmacy_ids: Sequence[uuid.UUID], *, between: bool = False
) -> Wanted:
    """What isn't cached: from the client to these pharmacies and, with `between`, from
    each of them to the others (a plan with several stops needs those)."""
    pins = _pins(tx, pharmacy_ids)
    origins = {cell(origin.point): origin.point}
    if between and len(pins) > 1:
        origins |= {cell(pin): pin for pin in pins.values()}
    cached = _cached(tx, list(origins), list(pins))
    needed_origins: dict[str, Point] = {}
    needed_pins: dict[uuid.UUID, Point] = {}
    for origin_cell, point in origins.items():
        for pharmacy_id, pin in pins.items():
            if cell(pin) == origin_cell:
                continue  # a pharmacy to itself
            modes = cached.get((origin_cell, pharmacy_id), {})
            if "car" not in modes or "walk" not in modes:
                needed_origins[origin_cell] = point
                needed_pins[pharmacy_id] = pin
    return Wanted(needed_origins, needed_pins)


class _Pauses:
    """When each routing service may be asked again, after it failed.

    A service that is down or slow costs every caller its whole timeout: without a pause,
    an agent turn would wait for it on each tool call and run out of time. So after one
    failure nobody asks that service for a while, the search page and the agent alike, and
    the straight-line estimate is used. Kept per service object, in real time (the demo
    clock must not end a pause), and safe to read from several threads.
    """

    def __init__(self) -> None:
        self._until: weakref.WeakKeyDictionary[RoutingService, float] = weakref.WeakKeyDictionary()
        self._lock = threading.Lock()

    def paused(self, routing: RoutingService, now: float) -> bool:
        with self._lock:
            return now < self._until.get(routing, 0.0)

    def failed(self, routing: RoutingService, now: float) -> None:
        with self._lock:
            self._until[routing] = now + ROUTING_PAUSE_AFTER_FAILURE_S


_PAUSES = _Pauses()


def fetch(
    routing: RoutingService, wanted: Wanted, *, monotonic: Callable[[], float] = time.monotonic
) -> list[dict[str, Any]]:
    """Asks the routing service, outside any transaction. A failure gives nothing back:
    the estimate is used, and a failure never reaches the client (FX-18). After a failure
    the service isn't asked again for a minute (`_Pauses`)."""
    if not wanted:
        return []
    if _PAUSES.paused(routing, monotonic()):
        return []
    rows: list[dict[str, Any]] = []
    try:
        for mode in MODES:
            for (origin_cell, pharmacy_id), (minutes, km) in routing.road_times(
                wanted.origins, wanted.destinations, mode
            ).items():
                rows.append(
                    {
                        "pharmacy_id": pharmacy_id,
                        "origin_cell": origin_cell,
                        "mode": mode,
                        "minutes": minutes,
                        "km": km,
                        "source": "road",
                    }
                )
    except Exception as error:
        # The message may quote the request, which holds a location: only its type is logged.
        log.warning("routing_failed", error=type(error).__name__)
        _PAUSES.failed(routing, monotonic())
        return []
    return rows


def store(tx: Tx, rows: Sequence[Mapping[str, Any]]) -> int:
    """Keeps road times for a day (N-43). Returns how many pharmacies got some."""
    if not rows:
        return 0
    stamped = [{**row, "computed_at": tx.now} for row in rows]
    statement = upsert(TravelTimeCache).values(stamped)
    tx.session.execute(
        statement.on_conflict_do_update(
            index_elements=["pharmacy_id", "origin_cell", "mode"],
            set_={
                column: statement.excluded[column]
                for column in ("minutes", "km", "source", "computed_at")
            },
        )
    )
    return len({row["pharmacy_id"] for row in rows})


def refresh(
    tx: Tx, routing: RoutingService, origin: Location, pharmacy_ids: Sequence[uuid.UUID]
) -> int:
    """`missing`, `fetch` and `store` in one go, for callers that hold no locks.

    A turn of the agent uses the three steps apart, so that no transaction is open while
    the routing service answers.
    """
    return store(tx, fetch(routing, missing(tx, origin, pharmacy_ids)))
