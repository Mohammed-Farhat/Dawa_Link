"""Sourcing requests: from [Start sourcing] to closing (docs/04 SM-8, R-RQ, ADR-002)."""

import json
import re
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import pytest

from dawalink.db.models import Claim
from dawalink.domain.orders import OrderSource
from dawalink.domain.vocabulary import ClaimSource, ProposalKind
from dawalink.services import (
    claims,
    counter,
    early_release,
    needs,
    orders,
    proposals,
    requests,
)
from dawalink.services.errors import Code, ServiceError
from dawalink.services.orders import ReserveLine
from dawalink.services.proposals import CardText
from dawalink.services.requests import RequestLine
from dawalink.services.travel import shared_location
from tests.db.factories import NOW, TODAY
from tests.services.conftest import World

HAMRA = shared_location(33.8961, 35.4832)
DAY = timedelta(days=1)


@dataclass
class Case:
    """A client asking for two medicines, with one pharmacy nearby."""

    world: World
    client: uuid.UUID
    concor: uuid.UUID
    aspirin: uuid.UUID
    pharmacy: uuid.UUID

    def start(self, *lines: RequestLine, key: str = "start-1", **values: Any) -> uuid.UUID:
        tx = self.world.tx()
        asked: dict[str, Any] = {
            "client_id": self.client,
            "lines": lines or (RequestLine(self.concor, qty=2), RequestLine(self.aspirin)),
            "location": HAMRA,
            "alternatives_ok": False,
            "idempotency_key": key,
        }
        request = requests.create_request(tx, **(asked | values))
        self.world.settle(tx)
        return request.id

    def request(self, request_id: uuid.UUID) -> Any:
        return self.world.one("SELECT * FROM sourcing_requests WHERE id = :id", id=request_id)

    def items(self, request_id: uuid.UUID) -> list[Any]:
        return self.world.all(
            "SELECT * FROM request_items WHERE request_id = :id ORDER BY position", id=request_id
        )

    def thread(self, request_id: uuid.UUID) -> list[tuple[str, Any]]:
        """The request's own conversation: `(kind, what it says)` per message."""
        rows = self.world.all(
            "SELECT m.kind, m.text_redacted, m.cards FROM chat_messages m "
            "JOIN conversations c ON c.id = m.conversation_id "
            "WHERE c.request_id = :id ORDER BY m.seq",
            id=request_id,
        )
        return [
            (
                row.kind,
                json.loads(row.text_redacted)["type"]
                if row.kind == "event"
                else row.cards[0]["template"],
            )
            for row in rows
        ]

    def stock(self, product: uuid.UUID, units: int = 5, **values: Any) -> uuid.UUID:
        defaults = {"pharmacy_id": self.pharmacy, "product_id": product, "days_left": 60}
        return self.world.make.item(**(defaults | {"qty_on_hand": units} | values))  # type: ignore[no-any-return]

    def reserve_card(
        self, request_id: uuid.UUID, *boxes: tuple[int, uuid.UUID, int], key: str = "card-1"
    ) -> list[Any]:
        """The client taps [Reserve these] on a plan card: `(position, box, units)` per line."""
        items = self.items(request_id)
        tx = self.world.tx()
        requests.items_proposed(
            tx, request_id, [items[position - 1].id for position, _, _ in boxes]
        )
        made = orders.reserve(
            tx,
            client_id=self.client,
            lines=[
                ReserveLine(
                    box, units, expected_price_lbp=600_000, request_item_id=items[position - 1].id
                )
                for position, box, units in boxes
            ],
            pickup_day=tx.today,
            source=OrderSource.REQUEST,
            idempotency_key=key,
        )
        self.world.settle(tx)
        return made

    def plan_card(self, request_id: uuid.UUID, *boxes: tuple[int, uuid.UUID, int]) -> uuid.UUID:
        """The agent shows a plan card in the request's thread: `(position, box, units)`
        per line. Stored as `propose_plan` stores it; nothing is reserved or held."""
        items = self.items(request_id)
        thread = self.world.one(
            "SELECT id FROM conversations WHERE request_id = :id", id=request_id
        )
        tx = self.world.tx()
        requests.items_proposed(
            tx, request_id, [items[position - 1].id for position, _, _ in boxes]
        )
        card = proposals.create(
            tx,
            conversation_id=thread.id,
            client_id=self.client,
            kind=ProposalKind.RESERVE_GROUP,
            payload={
                "pharmacy_id": str(self.pharmacy),
                "pickup_day": tx.today.isoformat(),
                "items": [
                    {
                        "item_key": str(box),
                        "listing_id": str(box),
                        "label": f"x {units}",
                        "qty": units,
                        "price_lbp_shown": 600_000,
                        "days_of_use": items[position - 1].days_of_use,
                        "request_item_id": str(items[position - 1].id),
                    }
                    for position, box, units in boxes
                ],
            },
            card=CardText(title="A plan", lines=[]),
            run_id=None,
        )
        self.world.settle(tx)
        return card.id

    def tap(self, card: uuid.UUID) -> list[Any]:
        tx = self.world.tx()
        done = proposals.execute(tx, client_id=self.client, proposal_id=card)
        self.world.settle(tx)
        return done.orders

    def wait_for(self, request_id: uuid.UUID, position: int = 1) -> uuid.UUID:
        """The agent's `open_claim` for an item, and the matching that follows it."""
        tx = self.world.tx()
        claim = requests.open_claim(tx, self.items(request_id)[position - 1].id)
        self.world.settle(tx)
        return claim.id

    def offers(self, claim: uuid.UUID) -> list[tuple[uuid.UUID, int]]:
        """What is held for this claim now: `(box, units)` per offer."""
        rows = self.world.all(
            "SELECT inventory_item_id, qty_locked FROM orders "
            "WHERE claim_id = :c AND state = 'OFFERED' ORDER BY created_at",
            c=claim,
        )
        return [(row.inventory_item_id, row.qty_locked) for row in rows]


@pytest.fixture
def case(world: World) -> Case:
    return Case(
        world,
        client=world.make.client(),
        concor=world.make.product(moph_name="CONCOR", public_price_lbp=1_000_000),
        aspirin=world.make.product(moph_name="ASPIRIN", public_price_lbp=1_000_000),
        pharmacy=world.make.pharmacy(lat=33.897, lon=35.484),
    )


def refusal(action: Any) -> ServiceError:
    with pytest.raises(ServiceError) as refused:
        action()
    return refused.value


def secured_matches_orders(world: World) -> None:
    """INV-18, for open requests: an item's secured units are its reserved or picked-up units."""
    broken = world.all(
        "SELECT ri.id FROM request_items ri "
        "JOIN sourcing_requests r ON r.id = ri.request_id AND r.state = 'OPEN' "
        "LEFT JOIN orders o ON o.request_item_id = ri.id AND o.state IN ('RESERVED', 'PICKED_UP') "
        "GROUP BY ri.id, ri.qty, ri.qty_secured, ri.state "
        "HAVING ri.qty_secured <> COALESCE(SUM(CASE WHEN o.state = 'RESERVED' THEN o.qty_locked "
        "                                         ELSE o.qty_picked_up END), 0) "
        "    OR (ri.state = 'SECURED') <> (ri.qty_secured >= ri.qty)"
    )
    assert broken == []


class TestStartingARequest:
    def test_a_tap_creates_the_request_its_items_and_its_thread(
        self, case: Case, world: World
    ) -> None:
        """R-RQ1, R-RQ8."""
        request_id = case.start()

        request = case.request(request_id)
        assert (request.state, request.outcome) == ("OPEN", None)
        assert re.fullmatch(r"Q-[2-9A-HJ-NP-Z]{6}", request.ref)
        assert request.ends_at == NOW + timedelta(hours=6)
        # The location is stored rounded to about 100 m (N-43).
        assert (str(request.loc_lat), str(request.loc_lon), request.loc_source) == (
            "33.896",
            "35.483",
            "shared",
        )
        assert [(i.position, i.qty, i.qty_secured, i.state) for i in case.items(request_id)] == [
            (1, 2, 0, "SEARCHING"),
            (2, 1, 0, "SEARCHING"),
        ]
        assert world.audit_actions(request_id) == ["request.create"]

    def test_the_agents_first_turn_is_asked_for_at_once(self, case: Case, world: World) -> None:
        """R-T8, R-RQ3: the first search runs within seconds."""
        request_id = case.start()

        conversation = world.one("SELECT * FROM conversations WHERE request_id = :r", r=request_id)
        assert (conversation.kind, conversation.pending_turn_at) == ("request", NOW)
        assert case.thread(request_id) == [("event", "request_submitted")]
        # The location lives beside the case state, never in it (INV-24).
        assert conversation.case_state == {}
        assert str(conversation.loc_lat) == "33.896"

    def test_the_same_tap_twice_starts_one_request(self, case: Case) -> None:
        assert case.start(key="tap") == case.start(key="tap")

    @pytest.mark.parametrize(
        ("what", "code"),
        [
            ("nothing", Code.VALIDATION_ERROR),
            ("six medicines", Code.VALIDATION_ERROR),
            ("one medicine twice", Code.VALIDATION_ERROR),
            ("four units", Code.VALIDATION_ERROR),
            ("a controlled medicine", Code.PRODUCT_NOT_ALLOWED),
        ],
    )
    def test_what_a_request_may_contain(
        self, case: Case, world: World, what: str, code: Code
    ) -> None:
        """1 to 5 medicines, each once, 1 to 3 units, never a controlled one."""
        lines: dict[str, list[RequestLine]] = {
            "nothing": [],
            "six medicines": [RequestLine(world.make.product()) for _ in range(6)],
            "one medicine twice": [RequestLine(case.concor), RequestLine(case.concor)],
            "four units": [RequestLine(case.concor, qty=4)],
            "a controlled medicine": [RequestLine(world.make.product(controlled=True))],
        }
        tx = world.tx()

        error = refusal(
            lambda: requests.create_request(
                tx,
                client_id=case.client,
                lines=lines[what],
                location=HAMRA,
                alternatives_ok=False,
                idempotency_key="k",
            )
        )

        assert error.code is code

    def test_requests_start_only_during_the_day(self, case: Case, world: World) -> None:
        """R-T3, FR-17: at 22:00, "come back tomorrow from 08:00"."""
        world.later(hours=12)

        error = refusal(case.start)

        assert error.code is Code.OUTSIDE_REQUEST_HOURS
        assert error.details["opens_at"] == NOW + timedelta(hours=22)

    def test_two_open_requests_at_most(self, case: Case, world: World) -> None:
        """R-RQ2."""
        case.start(RequestLine(case.concor), key="a")
        case.start(RequestLine(case.aspirin), key="b")

        third = refusal(lambda: case.start(RequestLine(world.make.product()), key="c"))

        assert third.code is Code.LIMIT_OPEN_REQUESTS

    def test_only_an_active_client_starts_one(self, case: Case, world: World) -> None:
        paused = world.make.client("PAUSED", paused_until=NOW + DAY)

        assert refusal(lambda: case.start(client_id=paused)).code is Code.CLIENT_PAUSED


class TestThePlanCard:
    """R-RQ6: the client taps [Reserve these]."""

    def test_reserving_every_unit_secures_the_items_and_closes_the_request(
        self, case: Case, world: World
    ) -> None:
        """R-RQ7, R-RQ9, INV-18."""
        request_id = case.start()
        concor, aspirin = case.stock(case.concor), case.stock(case.aspirin)

        made = case.reserve_card(request_id, (1, concor, 2), (2, aspirin, 1))

        assert [(i.state, i.qty_secured) for i in case.items(request_id)] == [
            ("SECURED", 2),
            ("SECURED", 1),
        ]
        request = case.request(request_id)
        assert (request.state, request.outcome, request.closed_at) == ("CLOSED", "FULFILLED", NOW)
        assert {o.source for o in made} == {"request"}
        assert len({o.group_id for o in made}) == 1
        assert world.notifications(case.client) == ["CN-15", "CN-3", "CN-3", "CN-17"]
        assert case.thread(request_id) == [
            ("event", "request_submitted"),
            ("card", "reserved"),
            ("card", "reserved"),
            ("card", "request_closed"),
        ]

    def test_a_card_with_only_some_items_leaves_the_others_being_searched(
        self, case: Case, world: World
    ) -> None:
        request_id = case.start()

        case.reserve_card(request_id, (2, case.stock(case.aspirin), 1))

        assert [i.state for i in case.items(request_id)] == ["SEARCHING", "SECURED"]
        assert case.request(request_id).state == "OPEN"
        secured_matches_orders(world)

    def test_part_of_a_quantity_keeps_the_item_searching_for_the_rest(
        self, case: Case, world: World
    ) -> None:
        """R-W4: "1 of 2 secured"."""
        request_id = case.start()

        case.reserve_card(request_id, (1, case.stock(case.concor, 1), 1))

        concor = case.items(request_id)[0]
        assert (concor.state, concor.qty_secured) == ("SEARCHING", 1)
        secured_matches_orders(world)

    def test_one_quantity_can_come_from_two_pharmacies(self, case: Case, world: World) -> None:
        """R-RQ5: Concor x2 = 1 at A + 1 at B."""
        request_id = case.start(RequestLine(case.concor, qty=2))
        other = world.make.pharmacy(lat=33.898, lon=35.485)

        case.reserve_card(request_id, (1, case.stock(case.concor, 1), 1), key="a")
        case.reserve_card(
            request_id, (1, case.stock(case.concor, 1, pharmacy_id=other), 1), key="b"
        )

        assert case.items(request_id)[0].state == "SECURED"
        assert case.request(request_id).outcome == "FULFILLED"

    def test_two_cards_of_one_plan_secure_a_split_quantity(self, case: Case, world: World) -> None:
        """R-RQ5, as the agent does it: one plan, shown once, with a card per pharmacy. The
        first tap leaves one unit to find; the second tap completes the medicine."""
        request_id = case.start(RequestLine(case.concor, qty=2))
        other = world.make.pharmacy(lat=33.898, lon=35.485)
        boxes = [case.stock(case.concor, 1), case.stock(case.concor, 1, pharmacy_id=other)]
        item = case.items(request_id)[0]
        tx = world.tx()
        requests.items_proposed(tx, request_id, [item.id])
        world.settle(tx)

        for number, box in enumerate(boxes):
            tx = world.tx()
            orders.reserve(
                tx,
                client_id=case.client,
                lines=[ReserveLine(box, 1, expected_price_lbp=600_000, request_item_id=item.id)],
                pickup_day=tx.today,
                source=OrderSource.REQUEST,
                idempotency_key=f"tap-{number}",
            )
            world.settle(tx)

        concor = case.items(request_id)[0]
        assert (concor.state, concor.qty_secured) == ("SECURED", 2)
        assert case.request(request_id).outcome == "FULFILLED"

    def test_a_box_of_another_medicine_or_too_many_units_is_refused(
        self, case: Case, world: World
    ) -> None:
        request_id = case.start()
        wrong = case.stock(world.make.product())

        assert (
            refusal(lambda: case.reserve_card(request_id, (1, wrong, 1))).code
            is Code.VALIDATION_ERROR
        )
        assert (
            refusal(lambda: case.reserve_card(request_id, (2, case.stock(case.aspirin), 2))).code
            is Code.VALIDATION_ERROR
        )

    def test_another_brand_serves_an_item_only_if_the_client_agreed_to_other_brands(
        self, case: Case, world: World
    ) -> None:
        """G4. Since BLD-D17 the agent makes this card only when the client asks for the brand."""
        key = "bisoprolol=5mg | tablet | C07AB07"
        brand = world.make.product(equivalence_key=key)
        generic = world.make.product(equivalence_key=key)
        box = case.stock(generic)
        strict = case.start(RequestLine(brand), key="strict")
        open_to_it = case.start(RequestLine(brand), key="open", alternatives_ok=True)

        assert (
            refusal(lambda: case.reserve_card(strict, (1, box, 1), key="a")).code
            is Code.VALIDATION_ERROR
        )
        case.reserve_card(open_to_it, (1, box, 1), key="b")
        assert case.items(open_to_it)[0].state == "SECURED"

    def test_unticked_items_go_back_to_the_agent(self, case: Case, world: World) -> None:
        request_id = case.start()
        items = case.items(request_id)
        tx = world.tx()
        requests.items_proposed(tx, request_id, [i.id for i in items])

        requests.items_unticked(tx, case.client, request_id, [items[1].id])

        assert [i.state for i in case.items(request_id)] == ["PROPOSED", "SEARCHING"]
        assert case.thread(request_id)[-1] == ("event", "items_unticked")

    def test_a_card_that_fails_tells_the_agent_which_item(self, case: Case, world: World) -> None:
        request_id = case.start()
        items = case.items(request_id)
        tx = world.tx()
        requests.items_proposed(tx, request_id, [i.id for i in items])

        requests.group_item_failed(
            tx,
            case.client,
            request_id,
            [{"request_item_id": items[0].id, "code": "NOT_ENOUGH_STOCK"}],
        )

        assert [i.state for i in case.items(request_id)] == ["SEARCHING", "SEARCHING"]
        assert case.thread(request_id)[-1] == ("event", "group_item_failed")


class TestWaitingForStock:
    def waiting(self, case: Case, request_id: uuid.UUID, position: int = 1) -> uuid.UUID:
        tx = case.world.tx()
        claim = requests.open_claim(tx, case.items(request_id)[position - 1].id)
        case.world.settle(tx)
        return claim.id

    def test_the_agent_opens_a_claim_and_the_item_waits(self, case: Case, world: World) -> None:
        """R-W1: the claim takes the request's location, window and constraints."""
        request_id = case.start(
            RequestLine(case.concor, qty=2, days_of_use=7, max_price_lbp=700_000)
        )

        claim_id = self.waiting(case, request_id)

        claim = world.one("SELECT * FROM claims WHERE id = :c", c=claim_id)
        assert (claim.kind, claim.source, claim.state) == ("REQUEST_ITEM", "request", "ACTIVE")
        assert (claim.qty, claim.qty_missing, claim.days_of_use, claim.max_price_lbp) == (
            2,
            2,
            7,
            700_000,
        )
        assert claim.ends_at == case.request(request_id).ends_at
        assert claim.created_at == NOW
        assert case.items(request_id)[0].state == "WAITING"
        assert self.waiting(case, request_id) == claim_id

    def test_the_agent_can_start_waiting_after_20h_while_the_request_is_open(
        self, case: Case, world: World
    ) -> None:
        """R-W1, BLD-D6: a request started at 19:00 searches until 01:00. At 21:00 the
        agent may still start waiting for one of its medicines; a new watch may not start.
        """
        world.later(hours=9)
        request_id = case.start(RequestLine(case.concor))
        world.later(hours=2)

        claim_id = self.waiting(case, request_id)

        claim = world.one("SELECT * FROM claims WHERE id = :c", c=claim_id)
        assert claim.created_at == NOW + timedelta(hours=11)
        assert claim.ends_at == case.request(request_id).ends_at == NOW + timedelta(hours=15)
        assert case.items(request_id)[0].state == "WAITING"
        watch = refusal(
            lambda: claims.create_watch(
                world.tx(),
                client_id=case.client,
                product_id=case.aspirin,
                location=HAMRA,
                source=ClaimSource.SEARCH,
            )
        )
        assert watch.code is Code.OUTSIDE_REQUEST_HOURS

    def test_a_box_that_becomes_visible_at_midnight_is_offered_to_who_waits(
        self, case: Case, world: World
    ) -> None:
        """FR-19, R-T9: nothing is stored about a box's zone. A box 181 days from its
        expiry is private this evening and listed after midnight, and the next sweep
        offers it to the request that has been waiting since 19:00."""
        world.later(hours=9)  # 19:00
        request_id = case.start(RequestLine(case.concor))
        claim = self.waiting(case, request_id)
        case.stock(case.concor, days_left=181)

        world.clock_tasks().matching_sweep()
        this_evening = world.all("SELECT 1 FROM orders WHERE claim_id = :c", c=claim)
        world.later(hours=5, minutes=1)  # 00:01 the next day: 180 days are left
        world.clock_tasks().matching_sweep()
        after_midnight = world.all("SELECT state FROM orders WHERE claim_id = :c", c=claim)

        assert this_evening == []
        assert [row.state for row in after_midnight] == ["OFFERED"]
        assert case.thread(request_id)[-1] == ("card", "offer")

    def test_new_stock_is_offered_in_the_thread_and_accepting_it_secures_the_item(
        self, case: Case, world: World
    ) -> None:
        request_id = case.start(RequestLine(case.concor))
        claim = self.waiting(case, request_id)
        case.stock(case.concor)
        world.clock_tasks().matching_sweep()
        offer = world.one("SELECT * FROM orders WHERE claim_id = :c", c=claim)

        tx = world.tx()
        orders.accept_offer(tx, case.client, offer.id, TODAY)
        world.settle(tx)

        assert offer.source == "request"
        assert case.thread(request_id)[1] == ("card", "offer")
        assert case.items(request_id)[0].state == "SECURED"
        assert world.one("SELECT state FROM claims WHERE id = :c", c=claim).state == "FULFILLED"
        assert case.request(request_id).outcome == "FULFILLED"

    def test_a_plan_card_for_a_waiting_item_covers_its_claim_and_withdraws_its_offer(
        self, case: Case, world: World
    ) -> None:
        """R-RQ7, R-W3."""
        request_id = case.start(RequestLine(case.concor))
        claim = self.waiting(case, request_id)
        case.stock(case.concor, 1)
        world.clock_tasks().matching_sweep()
        other = world.make.pharmacy(lat=33.898, lon=35.485)

        case.reserve_card(request_id, (1, case.stock(case.concor, 1, pharmacy_id=other), 1))

        states = world.all("SELECT state FROM orders WHERE claim_id = :c", c=claim)
        assert [s.state for s in states] == ["OFFER_WITHDRAWN"]
        assert world.one("SELECT state FROM claims WHERE id = :c", c=claim).state == "FULFILLED"

    def test_not_available_reopens_the_item_and_wakes_the_agent(
        self, case: Case, world: World
    ) -> None:
        """O3, R-RQ3, while another item keeps the request open."""
        request_id = case.start()
        self.waiting(case, request_id, position=2)
        (order,) = case.reserve_card(request_id, (1, case.stock(case.concor), 2))

        counter.mark_not_available(world.tx(), case.pharmacy, order.id, 1)

        concor = case.items(request_id)[0]
        assert (concor.state, concor.qty_secured) == ("SEARCHING", 1)
        assert case.thread(request_id)[-2:] == [
            ("card", "not_available"),
            ("event", "not_available"),
        ]
        secured_matches_orders(world)


class TestABoxLostAfterTheRequestClosed:
    """R-RQ12 (the owner, 2026-11-15): a request closes as soon as everything is reserved.
    If a box is then lost at the pharmacy, the request opens again while its six hours run."""

    def closed(self, case: Case, units: int = 1) -> tuple[uuid.UUID, Any]:
        request_id = case.start(RequestLine(case.concor, qty=units))
        (order,) = case.reserve_card(request_id, (1, case.stock(case.concor), units))
        assert case.request(request_id).outcome == "FULFILLED"
        return request_id, order

    def not_available(self, case: Case, order_id: uuid.UUID, units: int | None = None) -> None:
        tx = case.world.tx()
        counter.mark_not_available(tx, case.pharmacy, order_id, units)
        case.world.settle(tx)

    def test_not_available_before_the_window_ends_opens_the_request_again(
        self, case: Case, world: World
    ) -> None:
        request_id, order = self.closed(case)
        with world.as_owner():  # as the agent's turn leaves a closed request: nothing asked for
            world.connection.exec_driver_sql(
                "UPDATE conversations SET pending_turn_at = NULL WHERE request_id = %s",
                (request_id,),
            )
        world.later(hours=1)

        self.not_available(case, order.id)

        request = case.request(request_id)
        assert (request.state, request.outcome, request.closed_at) == ("OPEN", None, None)
        assert request.ends_at == NOW + timedelta(hours=6)  # its window is the one it had
        concor = case.items(request_id)[0]
        assert (concor.state, concor.qty_secured) == ("SEARCHING", 0)
        assert case.thread(request_id)[-3:] == [
            ("card", "request_reopened"),
            ("card", "not_available"),
            ("event", "not_available"),
        ]
        turn = world.one(
            "SELECT pending_turn_at FROM conversations WHERE request_id = :id", id=request_id
        )
        assert turn.pending_turn_at == NOW + timedelta(hours=1)
        secured_matches_orders(world)

    def test_it_closes_again_when_the_medicine_is_reserved_again_and_says_so_again(
        self, case: Case, world: World
    ) -> None:
        request_id, order = self.closed(case)
        self.not_available(case, order.id)
        other = world.make.pharmacy(lat=33.898, lon=35.485)

        case.reserve_card(
            request_id, (1, case.stock(case.concor, pharmacy_id=other), 1), key="card-2"
        )

        request = case.request(request_id)
        assert (request.state, request.outcome) == ("CLOSED", "FULFILLED")
        assert world.notifications(case.client).count("CN-17") == 2
        assert [what for _, what in case.thread(request_id)].count("request_closed") == 2

    def test_a_part_of_the_box_is_enough_to_open_it_again(self, case: Case, world: World) -> None:
        request_id, order = self.closed(case, units=2)

        self.not_available(case, order.id, 1)

        assert case.request(request_id).state == "OPEN"
        concor = case.items(request_id)[0]
        assert (concor.state, concor.qty_secured) == ("SEARCHING", 1)
        secured_matches_orders(world)

    def test_a_waiting_medicine_goes_back_to_its_place_in_the_queue(
        self, case: Case, world: World
    ) -> None:
        """Its claim was fulfilled by the reservation, and is active again (R-W3)."""
        request_id = case.start(RequestLine(case.concor))
        claim = TestWaitingForStock().waiting(case, request_id)
        (order,) = case.reserve_card(request_id, (1, case.stock(case.concor), 1))
        assert case.request(request_id).state == "CLOSED"

        self.not_available(case, order.id)

        waiting = world.one("SELECT * FROM claims WHERE id = :c", c=claim)
        assert (waiting.state, waiting.qty_missing, waiting.created_at) == ("ACTIVE", 1, NOW)
        assert case.items(request_id)[0].state == "WAITING"

    def test_a_system_cancel_opens_it_again_too(self, case: Case, world: World) -> None:
        request_id, order = self.closed(case)

        tx = world.tx()
        orders.cancel_by_system(tx, order.id, reason="pharmacy_suspended")
        world.settle(tx)

        assert case.request(request_id).state == "OPEN"
        assert case.items(request_id)[0].state == "SEARCHING"
        assert case.thread(request_id)[-1] == ("event", "system_cancelled")

    def test_after_its_six_hours_nothing_opens_it_again(self, case: Case, world: World) -> None:
        """R-RQ9: later events are recorded on the orders only."""
        request_id, order = self.closed(case)
        world.later(hours=6)

        self.not_available(case, order.id)

        request = case.request(request_id)
        assert (request.state, request.outcome) == ("CLOSED", "FULFILLED")
        assert case.items(request_id)[0].state == "SECURED"
        assert case.thread(request_id)[-1] == ("card", "not_available")

    def test_a_request_the_client_cancelled_stays_closed(self, case: Case, world: World) -> None:
        request_id = case.start()
        (order,) = case.reserve_card(request_id, (1, case.stock(case.concor), 2))
        tx = world.tx()
        requests.cancel_request(tx, case.client, request_id)
        world.settle(tx)

        self.not_available(case, order.id)

        request = case.request(request_id)
        assert (request.state, request.outcome) == ("CLOSED", "CANCELLED")
        assert case.thread(request_id)[-1] == ("card", "not_available")

    def test_what_the_client_gave_up_while_it_was_closed_stays_given_up(
        self, case: Case, world: World
    ) -> None:
        """R-RQ11: the client cancelled the aspirin after the request closed. When the
        concor is lost, only the concor is searched for again."""
        request_id = case.start(RequestLine(case.concor), RequestLine(case.aspirin))
        concor, aspirin = case.reserve_card(
            request_id, (1, case.stock(case.concor), 1), (2, case.stock(case.aspirin), 1)
        )
        tx = world.tx()
        orders.cancel_by_client(tx, case.client, aspirin.id)
        world.settle(tx)
        assert case.request(request_id).outcome == "FULFILLED"  # closed: nothing changed

        self.not_available(case, concor.id)

        assert case.request(request_id).state == "OPEN"
        assert [(i.state, i.qty_secured) for i in case.items(request_id)] == [
            ("SEARCHING", 0),
            ("CANCELLED", 0),
        ]
        secured_matches_orders(world)

    def test_a_medicine_the_client_gave_up_on_never_opens_it_again(
        self, case: Case, world: World
    ) -> None:
        """Two boxes of one medicine: the client cancelled one, then the other is lost."""
        request_id = case.start(RequestLine(case.concor, qty=2))
        other = world.make.pharmacy(lat=33.898, lon=35.485)
        kept, dropped = case.reserve_card(
            request_id,
            (1, case.stock(case.concor, 1), 1),
            (1, case.stock(case.concor, 1, pharmacy_id=other), 1),
        )
        tx = world.tx()
        orders.cancel_by_client(tx, case.client, dropped.id)
        world.settle(tx)

        self.not_available(case, kept.id)

        request = case.request(request_id)
        assert (request.state, request.outcome) == ("CLOSED", "FULFILLED")


class TestTheWindow:
    def test_one_hour_before_the_end_the_agent_gets_a_last_chance_once(
        self, case: Case, world: World
    ) -> None:
        """N-24, R-RQ3."""
        request_id = case.start()
        tasks = world.clock_tasks()

        world.later(hours=4, minutes=59)
        too_early = tasks.run_window_checks()
        world.later(minutes=1)
        checked, again = tasks.run_window_checks(), tasks.run_window_checks()

        assert (too_early, checked, again) == (0, 1, 0)
        assert case.thread(request_id)[-1] == ("event", "window_check")
        assert world.notifications(case.client) == ["CN-16"]
        assert case.request(request_id).window_checked_at == NOW + timedelta(hours=5)

    def test_when_the_window_ends_missing_items_become_unavailable(
        self, case: Case, world: World
    ) -> None:
        """R-RQ9: one unit secured out of three is PARTIAL."""
        request_id = case.start()
        TestWaitingForStock().waiting(case, request_id, position=2)
        case.reserve_card(request_id, (1, case.stock(case.concor, 1), 1))
        world.later(hours=6)

        assert world.clock_tasks().end_windows() == 1

        assert [i.state for i in case.items(request_id)] == ["UNAVAILABLE", "UNAVAILABLE"]
        request = case.request(request_id)
        assert (request.state, request.outcome) == ("CLOSED", "PARTIAL")
        claim = world.one("SELECT c.state FROM claims c WHERE c.client_id = :c", c=case.client)
        assert claim.state == "EXPIRED"
        assert world.notifications(case.client)[-1] == "CN-17"

    def test_nothing_found_is_unfulfilled(self, case: Case, world: World) -> None:
        request_id = case.start()
        world.later(hours=6)

        world.clock_tasks().end_windows()

        assert case.request(request_id).outcome == "UNFULFILLED"

    def test_an_offer_made_before_the_end_keeps_the_request_open_for_it(
        self, case: Case, world: World
    ) -> None:
        """FR-16."""
        request_id = case.start(RequestLine(case.concor))
        claim = TestWaitingForStock().waiting(case, request_id)
        world.later(hours=5, minutes=30)
        case.stock(case.concor)
        tasks = world.clock_tasks()
        tasks.matching_sweep()
        world.later(minutes=30)

        still_open = tasks.end_windows()
        offer = world.one("SELECT * FROM orders WHERE claim_id = :c", c=claim)
        tx = world.tx()
        orders.accept_offer(tx, case.client, offer.id, tx.today)
        world.settle(tx)

        assert still_open == 0
        assert case.request(request_id).outcome == "FULFILLED"

    def test_an_offer_nobody_takes_lets_the_request_close_when_it_expires(
        self, case: Case, world: World
    ) -> None:
        request_id = case.start(RequestLine(case.concor))
        TestWaitingForStock().waiting(case, request_id)
        world.later(hours=5, minutes=30)
        case.stock(case.concor)
        tasks = world.clock_tasks()
        tasks.matching_sweep()
        world.later(hours=2)

        tasks.expire_offers()
        tasks.end_windows()

        assert case.request(request_id).outcome == "UNFULFILLED"


class TestGivingUp:
    def test_the_client_cancels_the_request_and_keeps_what_is_reserved(
        self, case: Case, world: World
    ) -> None:
        request_id = case.start()
        claim = TestWaitingForStock().waiting(case, request_id, position=2)
        (order,) = case.reserve_card(request_id, (1, case.stock(case.concor), 2))

        tx = world.tx()
        requests.cancel_request(tx, case.client, request_id)
        world.settle(tx)

        assert [i.state for i in case.items(request_id)] == ["SECURED", "CANCELLED"]
        request = case.request(request_id)
        assert (request.state, request.outcome) == ("CLOSED", "CANCELLED")
        assert world.one("SELECT state FROM claims WHERE id = :c", c=claim).state == "CANCELLED"
        assert world.one("SELECT state FROM orders WHERE id = :o", o=order.id).state == "RESERVED"
        assert (
            refusal(lambda: requests.cancel_request(world.tx(), case.client, request_id)).code
            is Code.REQUEST_CLOSED
        )

    def test_removing_an_item_can_complete_the_request(self, case: Case, world: World) -> None:
        request_id = case.start()
        case.reserve_card(request_id, (1, case.stock(case.concor), 2))

        tx = world.tx()
        requests.remove_item(tx, case.client, case.items(request_id)[1].id)
        world.settle(tx)

        assert [i.state for i in case.items(request_id)] == ["SECURED", "CANCELLED"]
        assert case.request(request_id).outcome == "PARTIAL"

    def test_cancelling_a_reservation_ends_that_item(self, case: Case, world: World) -> None:
        """O5: the item is cancelled while the request is open."""
        request_id = case.start()
        (order,) = case.reserve_card(request_id, (1, case.stock(case.concor), 2))

        tx = world.tx()
        orders.cancel_by_client(tx, case.client, order.id)
        world.settle(tx)

        concor = case.items(request_id)[0]
        assert (concor.state, concor.qty_secured) == ("CANCELLED", 0)
        assert case.request(request_id).state == "OPEN"
        secured_matches_orders(world)

    def test_a_no_show_inside_the_window_ends_that_item_too(self, case: Case, world: World) -> None:
        """O4, as built: DawaLink doesn't search again for a medicine the client didn't collect."""
        request_id = case.start()
        with world.as_owner():
            world.connection.exec_driver_sql(
                "UPDATE pharmacy_hours SET close_minute = 780 WHERE pharmacy_id = %s",
                (case.pharmacy,),
            )  # this pharmacy closes at 13:00
        case.reserve_card(request_id, (1, case.stock(case.concor), 2))
        world.later(hours=3)

        world.clock_tasks().expire_reservations()

        concor = case.items(request_id)[0]
        assert (concor.state, concor.qty_secured) == ("CANCELLED", 0)
        assert case.request(request_id).state == "OPEN"
        assert case.thread(request_id)[-1] == ("card", "expired")
        secured_matches_orders(world)

    def test_someone_else_cannot_touch_the_request(self, case: Case, world: World) -> None:
        request_id = case.start()

        error = refusal(
            lambda: requests.cancel_request(world.tx(), world.make.client(), request_id)
        )

        assert error.code is Code.NOT_FOUND


class TestChangingConstraints:
    def test_the_budget_follows_into_the_waiting_claim_and_other_brands_never_do(
        self, case: Case, world: World
    ) -> None:
        request_id = case.start(RequestLine(case.concor, max_price_lbp=500_000))
        claim = TestWaitingForStock().waiting(case, request_id)
        item = case.items(request_id)[0]
        case.stock(case.concor)  # 600,000: above the budget
        tasks = world.clock_tasks()
        before = tasks.matching_sweep()

        tx = world.tx()
        requests.change_constraints(
            tx, case.client, request_id, alternatives_ok=True, max_prices={item.id: 700_000}
        )
        world.settle(tx)

        row = world.one("SELECT * FROM claims WHERE id = :c", c=claim)
        assert before == 0
        assert (row.max_price_lbp, row.state) == (700_000, "OFFER_PENDING")
        assert case.request(request_id).alternatives_ok is True

    def test_agreeing_to_other_brands_never_makes_a_request_wait_for_one(
        self, case: Case, world: World
    ) -> None:
        """R-C10 (BLD-D17): the request shows other brands; it holds only the medicine itself."""
        key = "bisoprolol=5mg | tablet | C07AB07"
        with world.as_owner():
            world.connection.exec_driver_sql(
                "UPDATE products SET equivalence_key = %s WHERE id = %s", (key, case.concor)
            )
        generic = world.make.product(equivalence_key=key)
        request_id = case.start(RequestLine(case.concor), alternatives_ok=True)
        claim = TestWaitingForStock().waiting(case, request_id)

        case.stock(generic)
        made = world.clock_tasks().matching_sweep()

        assert made == 0
        assert world.one("SELECT state FROM claims WHERE id = :c", c=claim).state == "ACTIVE"

    def test_a_change_the_client_accepted_asks_for_an_agent_turn(
        self, case: Case, world: World
    ) -> None:
        """A client who just tapped "yes, tell me about other brands" expects to hear about
        them now: without this event the agent would only act at the next one."""
        request_id = case.start(RequestLine(case.concor, max_price_lbp=500_000))
        item = case.items(request_id)[0]
        with world.as_owner():
            world.connection.exec_driver_sql(
                "UPDATE conversations SET pending_turn_at = NULL WHERE request_id = %s",
                (request_id,),
            )

        tx = world.tx()
        requests.change_constraints(tx, case.client, request_id, alternatives_ok=True)
        requests.change_constraints(tx, case.client, request_id, max_prices={item.id: 700_000})
        world.settle(tx)

        asked = world.one(
            "SELECT pending_turn_at FROM conversations WHERE request_id = :id", id=request_id
        )
        events = world.all(
            "SELECT m.text_redacted FROM chat_messages m JOIN conversations c "
            "ON c.id = m.conversation_id WHERE c.request_id = :id AND m.kind = 'event' "
            "ORDER BY m.seq",
            id=request_id,
        )
        assert asked.pending_turn_at == NOW
        assert [json.loads(row.text_redacted) for row in events][1:] == [
            {
                "type": "constraints_changed",
                "request_id": str(request_id),
                "other_brands": True,
                "items": [],
            },
            {
                "type": "constraints_changed",
                "request_id": str(request_id),
                "other_brands": False,
                "items": [str(item.id)],
            },
        ]

    def test_a_change_that_changes_nothing_asks_for_no_turn(self, case: Case, world: World) -> None:
        request_id = case.start(
            RequestLine(case.concor, max_price_lbp=500_000), alternatives_ok=True
        )
        item = case.items(request_id)[0]

        tx = world.tx()
        requests.change_constraints(
            tx, case.client, request_id, alternatives_ok=True, max_prices={item.id: 500_000}
        )
        world.settle(tx)

        assert case.thread(request_id) == [("event", "request_submitted")]


class TestTheSameNameInAnotherBoxSize:
    def test_the_other_box_size_serves_the_item_without_asking_about_other_brands(
        self, case: Case, world: World
    ) -> None:
        """R-C10, the owner's Q38: the request names the box of 100, a pharmacy has the
        box of 30 of the same name. The tap on the plan's card reserves it."""
        key = "aspirin=100mg | tablet | B01AC06"
        same = {"equivalence_key": key, "moph_name": "ZASPICOT", "search_name": "zaspicot"}
        box_of_100, box_of_30 = world.make.product(**same), world.make.product(**same)
        request_id = case.start(RequestLine(box_of_100))

        case.reserve_card(request_id, (1, case.stock(box_of_30), 1))

        item = case.items(request_id)[0]
        assert (item.state, item.qty_secured) == ("SECURED", 1)
        secured_matches_orders(world)

    def test_a_request_holds_a_medicine_once_whatever_its_box_size(
        self, case: Case, world: World
    ) -> None:
        key = "aspirin=100mg | tablet | B01AC06"
        same = {"equivalence_key": key, "moph_name": "ZASPICOT", "search_name": "zaspicot"}
        box_of_100, box_of_30 = world.make.product(**same), world.make.product(**same)

        twice = refusal(lambda: case.start(RequestLine(box_of_100), RequestLine(box_of_30)))

        assert twice.code is Code.VALIDATION_ERROR


class TestMoreBoxesThanOneShelfHas:
    """R-PRI7, FR-35. Seen in the scenario evaluation (2026-11-24): a client wanted 3 boxes
    and a shelf had 2. The agent showed a card for the 2 and started waiting for the item;
    the claim counted all 3 as missing, took the 2 as an offer, and the card's tap was
    refused."""

    def watch(self, world: World, product: uuid.UUID, qty: int = 2) -> uuid.UUID:
        """Another client starts watching the medicine from the search page."""
        tx = world.tx()
        claim = claims.create_watch(
            tx,
            client_id=world.make.client(),
            product_id=product,
            location=HAMRA,
            source=ClaimSource.SEARCH,
            qty=qty,
        )
        world.settle(tx)
        return claim.id

    def test_the_card_can_be_tapped_after_the_item_starts_waiting(
        self, case: Case, world: World
    ) -> None:
        """The order of the saved trace: the card for 2 of 3, then `open_claim`, then the
        matching that follows it."""
        request_id = case.start(RequestLine(case.concor, qty=3))
        shelf = case.stock(case.concor, 2)
        card = case.plan_card(request_id, (1, shelf, 2))

        claim = case.wait_for(request_id)
        held_before_the_tap = case.offers(claim)
        reserved = case.tap(card)

        assert held_before_the_tap == []
        assert [order.qty_locked for order in reserved] == [2]
        waiting = world.one("SELECT state, qty_missing FROM claims WHERE id = :c", c=claim)
        assert (waiting.state, waiting.qty_missing) == ("ACTIVE", 1)
        # Reserved in part: the rest is searched for again (R-RQ6), and its claim waits.
        item = case.items(request_id)[0]
        assert (item.state, item.qty_secured) == ("SEARCHING", 2)
        secured_matches_orders(world)

    def test_the_rest_is_offered_when_it_appears(self, case: Case, world: World) -> None:
        request_id = case.start(RequestLine(case.concor, qty=3))
        card = case.plan_card(request_id, (1, case.stock(case.concor, 2), 2))
        claim = case.wait_for(request_id)
        case.tap(card)
        other = world.make.pharmacy(lat=33.898, lon=35.485)

        later = case.stock(case.concor, 4, pharmacy_id=other)
        world.clock_tasks().matching_sweep()

        assert case.offers(claim) == [(later, 1)]

    def test_the_claim_waits_only_for_what_the_card_leaves(self, case: Case, world: World) -> None:
        """A second pharmacy has the medicine too: the claim takes there what the card
        doesn't cover, one box and not three."""
        request_id = case.start(RequestLine(case.concor, qty=3))
        other = world.make.pharmacy(lat=33.898, lon=35.485)
        elsewhere = case.stock(case.concor, 4, pharmacy_id=other)
        card = case.plan_card(request_id, (1, case.stock(case.concor, 2), 2))

        claim = case.wait_for(request_id)

        assert case.offers(claim) == [(elsewhere, 1)]
        assert [order.qty_locked for order in case.tap(card)] == [2]

    def test_who_waits_behind_is_not_offered_the_boxes_on_the_card(
        self, case: Case, world: World
    ) -> None:
        """First come, first served: the client with the card asked first. While the card
        is good its boxes are that claim's turn, as they were when held as an offer."""
        request_id = case.start(RequestLine(case.concor, qty=3))
        shelf = case.stock(case.concor, 2)
        card = case.plan_card(request_id, (1, shelf, 2))
        first = case.wait_for(request_id)
        world.later(minutes=5)

        behind = self.watch(world, case.concor)

        assert case.offers(behind) == []
        assert case.offers(first) == []
        assert [order.qty_locked for order in case.tap(card)] == [2]

    def test_who_waited_first_is_served_before_the_card_counts(
        self, case: Case, world: World
    ) -> None:
        """A card holds nothing against someone who asked earlier (R-PRI2): the earlier
        watch is offered the box, and the card then stands for nothing."""
        earlier = self.watch(world, case.concor)
        world.later(minutes=5)
        request_id = case.start(RequestLine(case.concor, qty=3))
        shelf = case.stock(case.concor, 2)
        world.clock_tasks().matching_sweep()
        card = case.plan_card(request_id, (1, shelf, 2))

        claim = case.wait_for(request_id)

        assert case.offers(earlier) == [(shelf, 2)]
        assert case.offers(claim) == []
        assert refusal(lambda: case.tap(card)).code is Code.NOT_ENOUGH_STOCK

    def test_a_card_whose_box_is_gone_stops_counting(self, case: Case, world: World) -> None:
        """A card stays open after someone else reserved its box. The claim must not
        stand aside for units that are no longer there."""
        request_id = case.start(RequestLine(case.concor, qty=3))
        shelf = case.stock(case.concor, 2)
        case.plan_card(request_id, (1, shelf, 2))
        claim = case.wait_for(request_id)
        tx = world.tx()
        orders.reserve(
            tx,
            client_id=world.make.client(),
            lines=[ReserveLine(shelf, 2, expected_price_lbp=600_000)],
            pickup_day=tx.today,
            source=OrderSource.SEARCH,
            idempotency_key="someone-else",
        )
        world.settle(tx)
        other = world.make.pharmacy(lat=33.898, lon=35.485)

        later = case.stock(case.concor, 4, pharmacy_id=other)
        world.clock_tasks().matching_sweep()

        assert case.offers(claim) == [(later, 3)]

    def test_an_expired_card_counts_no_more(self, case: Case, world: World) -> None:
        request_id = case.start(RequestLine(case.concor, qty=3))
        shelf = case.stock(case.concor, 2)
        case.plan_card(request_id, (1, shelf, 2))
        claim = case.wait_for(request_id)

        world.later(hours=2, minutes=1)
        world.clock_tasks().matching_sweep()

        assert case.offers(claim) == [(shelf, 2)]

    def test_a_card_for_everything_leaves_nothing_to_wait_for_or_to_ask(
        self, case: Case, world: World
    ) -> None:
        """The asks to pharmacies use the same number: a release for all of it beside the
        card would be more than the need."""
        request_id = case.start(RequestLine(case.concor, qty=2))
        card = case.plan_card(request_id, (1, case.stock(case.concor, 2), 2))
        claim = case.wait_for(request_id)

        asked = refusal(
            lambda: early_release.request_early_release(
                world.tx(), claim_id=claim, idempotency_key="turn-1"
            )
        )

        assert case.offers(claim) == []
        assert asked.code is Code.CLAIM_NOT_ACTIVE
        assert "card" in str(asked)
        assert [order.qty_locked for order in case.tap(card)] == [2]
        assert case.request(request_id).outcome == "FULFILLED"

    def test_a_pharmacy_is_asked_only_for_what_the_card_leaves(
        self, case: Case, world: World
    ) -> None:
        request_id = case.start(RequestLine(case.concor, qty=3))
        case.plan_card(request_id, (1, case.stock(case.concor, 2), 2))
        claim = case.wait_for(request_id)
        holding = world.make.pharmacy(
            owner_user_id=world.make.user("pharmacist"), lat=33.898, lon=35.485
        )
        case.stock(case.concor, 4, pharmacy_id=holding, days_left=200)

        tx = world.tx()
        asked = early_release.request_early_release(tx, claim_id=claim, idempotency_key="turn-1")
        world.settle(tx)

        assert asked.pharmacies_asked == 1
        ask = world.one("SELECT qty FROM early_release_requests WHERE claim_id = :c", c=claim)
        assert ask.qty == 1

    def test_in_the_other_order_no_card_is_made_and_the_offer_serves_the_client(
        self, case: Case, world: World
    ) -> None:
        """The model may call `open_claim` before it makes the card. The claim is then
        offered the boxes, the card's own check refuses them (so `propose_plan` makes no
        card that can't be tapped), and the client reserves by accepting the offer."""
        request_id = case.start(RequestLine(case.concor, qty=3))
        shelf = case.stock(case.concor, 2)

        claim = case.wait_for(request_id)
        held = case.offers(claim)
        tx = world.tx()
        no_card = refusal(
            lambda: orders.check_reservable(
                tx,
                client_id=case.client,
                lines=[
                    ReserveLine(
                        shelf,
                        2,
                        expected_price_lbp=600_000,
                        request_item_id=case.items(request_id)[0].id,
                    )
                ],
                pickup_day=tx.today,
            )
        )
        offer = world.one("SELECT id FROM orders WHERE claim_id = :c", c=claim)
        tx = world.tx()
        orders.accept_offer(tx, case.client, offer.id, TODAY)
        world.settle(tx)

        assert held == [(shelf, 2)]
        assert no_card.code is Code.NOT_ENOUGH_STOCK
        assert case.items(request_id)[0].qty_secured == 2
        secured_matches_orders(world)

    def test_a_watch_never_counts_a_card(self, case: Case, world: World) -> None:
        """Only a card made for the very item counts: a watch has no item."""
        request_id = case.start(RequestLine(case.concor, qty=2))
        case.plan_card(request_id, (1, case.stock(case.concor, 2), 2))

        watch = self.watch(world, case.aspirin)

        tx = world.tx()
        assert needs.on_own_cards(tx, tx.session.get_one(Claim, watch)) == {}
