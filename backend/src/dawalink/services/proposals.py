"""Proposals: the agent's cards, and what a tap on one does (docs/04 R-AG7, docs/06 §6.7).

A card exists only as a stored row created by a tool. The model chooses which rows to
show; it can't write what is on them. A tap sends the row's ID and nothing else, and
everything is checked again as if the action were new: what a client sees on a card is
exactly what its button does (INV-21).
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from dawalink.db.models import Conversation, Order, Pharmacy, Proposal, SourcingRequest
from dawalink.domain.geo import Travel
from dawalink.domain.money import usd_approx
from dawalink.domain.numbers import PROPOSAL_VALIDITY
from dawalink.domain.orders import OrderSource
from dawalink.domain.vocabulary import ProposalKind
from dawalink.services import clients, events, orders, requests, travel
from dawalink.services.context import Tx
from dawalink.services.errors import Code, ServiceError
from dawalink.services.events import Decision
from dawalink.services.orders import ReserveLine
from dawalink.services.requests import RequestLine


@dataclass(frozen=True)
class BoxFacts:
    """What the screen shows of a card's boxes, as search shows a box (B#5): the price with
    its saving, whether it lasts the client's days, the opening hours on the pickup day,
    how far the pharmacy is. Written by code with the card (R-AG7). **The model never reads
    these**: it reads the card's lines, which stay as they always were."""

    price_lbp: int  # at the counter, for every pack on the card
    saving_lbp: int  # against the public price, for every pack on the card
    expiry_date: date  # the box's, or the soonest of the card's boxes
    # The client's days of use, the same for every box on the card. None when the boxes
    # are for different days: each lasts its own, which the tool checked.
    days_of_use: int | None
    hours_on_pickup_day: str | None = None  # "08:00-13:00, 16:00-21:00"
    travel: Travel | None = None

    def stored(self) -> dict[str, Any]:
        return {
            "price_lbp": self.price_lbp,
            "saving_lbp": self.saving_lbp,
            "expiry_date": self.expiry_date.isoformat(),
            "days_of_use": self.days_of_use,
            "hours_on_pickup_day": self.hours_on_pickup_day,
            "travel": (
                {
                    "car_min": self.travel.car_min,
                    "walk_min": self.travel.walk_min,
                    "km": round(self.travel.km, 1),
                    "source": self.travel.source,
                }
                if self.travel is not None
                else None
            ),
        }


@dataclass(frozen=True)
class CardText:
    """What a card shows. Written by code when the card is created, and stored with it.

    `lines` are also what the model reads of the card, so their words never change (the
    saved evaluation runs compare them). `screen_lines`, when set, are what the website
    shows instead: the same facts in the website's own words, without those `box` shows.
    """

    title: str
    lines: Sequence[tuple[str, str]]  # (label, value)
    prescription_notice: bool = False
    recommended: bool = False
    screen_lines: Sequence[tuple[str, str]] | None = None
    box: BoxFacts | None = None

    def stored(self) -> dict[str, Any]:
        stored: dict[str, Any] = {
            "title": self.title,
            "lines": [list(line) for line in self.lines],
            "prescription_notice": self.prescription_notice,
            "recommended": self.recommended,
        }
        if self.screen_lines is not None:
            stored["screen_lines"] = [list(line) for line in self.screen_lines]
        if self.box is not None:
            stored["box"] = self.box.stored()
        return stored


def screen_money(amount_lbp: int, lbp_per_usd: Decimal | None) -> str:
    """ "716,000 LBP (about $8.0)": an amount on a card's screen line, with the dollars
    rounded as the website rounds them (docs/11 §8, B#31). The model's own copy of the
    line keeps `agent.display.money`, two decimals."""
    amount = f"{amount_lbp:,} LBP"
    if not lbp_per_usd:
        return amount
    # The exact value of the float, half up: what the website's toFixed(1) does.
    usd = usd_approx(amount_lbp, int(lbp_per_usd))
    shown = Decimal(usd).quantize(Decimal("0.1"), ROUND_HALF_UP)
    return f"{amount} (about ${shown:,})"


@dataclass(frozen=True)
class Executed:
    """What a tap did."""

    kind: ProposalKind
    orders: list[Order] = field(default_factory=list)
    request: SourcingRequest | None = None


def create(
    tx: Tx,
    *,
    conversation_id: uuid.UUID,
    client_id: uuid.UUID,
    kind: ProposalKind,
    payload: dict[str, Any],
    card: CardText,
    run_id: uuid.UUID | None,
) -> Proposal:
    """Stores a card. Only tools call this; the model never supplies a card's content."""
    proposal = Proposal(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        client_id=client_id,
        kind=kind.value,
        payload={**payload, "card": card.stored()},
        agent_run_id=run_id,
        expires_at=tx.now + PROPOSAL_VALIDITY,
        created_at=tx.now,
    )
    tx.session.add(proposal)
    tx.session.flush()
    return proposal


def _put_away(tx: Tx, proposal: Proposal) -> bool:
    """The card is in a chat the client left with [New chat]. An earlier chat is read,
    never continued (D9, BLD-D40): its cards are read too, and can't be tapped."""
    conversation = tx.session.get_one(Conversation, proposal.conversation_id)
    return conversation.kind == "chat" and conversation.status == "ARCHIVED"


def state_of(tx: Tx, proposal: Proposal) -> str:
    if proposal.used_at is not None:
        return "used"
    if proposal.expires_at <= tx.now or _put_away(tx, proposal):
        return "expired"
    return "open"


def of_conversation(
    tx: Tx, conversation_id: uuid.UUID, proposal_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Proposal]:
    """These cards, if they belong to this conversation. A foreign or invented ID is absent."""
    if not proposal_ids:
        return {}
    rows = tx.session.execute(
        select(Proposal).where(
            Proposal.id.in_(proposal_ids), Proposal.conversation_id == conversation_id
        )
    ).scalars()
    return {proposal.id: proposal for proposal in rows}


def made_in_run(tx: Tx, run_id: uuid.UUID) -> bool:
    """Did this agent turn create a card?"""
    made = tx.session.execute(
        select(Proposal.id).where(Proposal.agent_run_id == run_id).limit(1)
    ).first()
    return made is not None


def _own(tx: Tx, client_id: uuid.UUID, proposal_id: uuid.UUID) -> Proposal:
    proposal = tx.session.execute(
        select(Proposal)
        .where(Proposal.id == proposal_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar()
    if proposal is None or proposal.client_id != client_id:
        raise ServiceError(Code.NOT_FOUND, "Unknown card.")
    return proposal


def _check_open(tx: Tx, proposal: Proposal) -> None:
    if proposal.used_at is not None:
        raise ServiceError(Code.PROPOSAL_USED, "This card's button was already used.")
    if proposal.expires_at <= tx.now or _put_away(tx, proposal):
        raise ServiceError(
            Code.PROPOSAL_EXPIRED, "This option has expired; ask the assistant for fresh options."
        )


def open_card_units(tx: Tx, client_id: uuid.UUID) -> dict[uuid.UUID, int]:
    """The units on this client's [Reserve] cards that can still be tapped, by box.

    Matching leaves them alone for this client while the card is good (N-30): the agent
    proposed what a shelf has and waited for the rest, and the claim for the rest used to
    be offered the very boxes of the card, whose tap was then refused. Once the card is
    tapped, expires or is put away, the boxes are anyone's again, as before.
    """
    rows = tx.session.execute(
        select(Proposal.kind, Proposal.payload)
        .join(Conversation, Conversation.id == Proposal.conversation_id)
        .where(
            Proposal.client_id == client_id,
            Proposal.used_at.is_(None),
            Proposal.expires_at > tx.now,
            Proposal.kind.in_((ProposalKind.RESERVE.value, ProposalKind.RESERVE_GROUP.value)),
            Conversation.status == "ACTIVE",
        )
    ).all()
    units: dict[uuid.UUID, int] = {}
    for kind, payload in rows:
        group = kind == ProposalKind.RESERVE_GROUP.value
        for line in (payload.get("items") or []) if group else [payload]:
            item = uuid.UUID(str(line["listing_id"]))
            units[item] = units.get(item, 0) + int(line["qty"])
    return units


def _key(proposal: Proposal) -> str:
    """The idempotency key of what a card's tap makes: one order, or `key:N` for each order of
    a plan's card (`orders.reserve`), or the request it starts."""
    return f"proposal:{proposal.id}"


def made_orders(tx: Tx, proposal: Proposal) -> list[Order]:
    """The reservations a used card made, in the order they were made."""
    key = _key(proposal)
    return list(
        tx.session.execute(
            select(Order)
            .where(
                Order.client_id == proposal.client_id,
                (Order.idempotency_key == key) | Order.idempotency_key.startswith(f"{key}:"),
            )
            .order_by(Order.idempotency_key)
        ).scalars()
    )


def _again(tx: Tx, proposal: Proposal) -> Executed | None:
    """A second tap of a card that worked: what the first tap made, if it still stands.

    The answer to the first tap can be lost (the phone's connection dropped as it came). The
    client taps again and used to read "already used" about a reservation they had in fact
    made. Only what is still as the tap left it is given back: a reservation since cancelled
    or a request since ended is "already used", as before.
    """
    kind = ProposalKind(proposal.kind)
    if kind in (ProposalKind.RESERVE, ProposalKind.RESERVE_GROUP):
        made = made_orders(tx, proposal)
        if made and all(order.state == "RESERVED" for order in made):
            return Executed(kind, orders=made)
    elif kind is ProposalKind.REQUEST_SUMMARY:
        request = tx.session.execute(
            select(SourcingRequest).where(
                SourcingRequest.client_id == proposal.client_id,
                SourcingRequest.idempotency_key == _key(proposal),
            )
        ).scalar()
        if request is not None and request.state == "OPEN":
            return Executed(kind, request=request)
    return None


def _order_source(tx: Tx, proposal: Proposal) -> OrderSource:
    conversation = tx.session.get_one(Conversation, proposal.conversation_id)
    return OrderSource.REQUEST if conversation.kind == "request" else OrderSource.ASSISTANT


def _lines(items: Sequence[dict[str, Any]]) -> list[ReserveLine]:
    return [
        ReserveLine(
            item_id=uuid.UUID(item["listing_id"]),
            qty=int(item["qty"]),
            expected_price_lbp=int(item["price_lbp_shown"]),
            days_of_use=int(item["days_of_use"]),
            request_item_id=(
                uuid.UUID(item["request_item_id"]) if item.get("request_item_id") else None
            ),
        )
        for item in items
    ]


def call_number(session: Session, proposal: Proposal) -> str | None:
    """The pharmacy's phone for an "another brand" card: what its [Call] button dials.

    Read when the card is displayed, never stored in it: the card's text goes to the
    model, and a phone number typed by a pharmacy must not (R-AG8).
    """
    if ProposalKind(proposal.kind) is not ProposalKind.OTHER_BRAND:
        return None
    pharmacy = session.get(Pharmacy, uuid.UUID(proposal.payload["pharmacy_id"]))
    return pharmacy.phone if pharmacy is not None else None


def execute(
    tx: Tx,
    *,
    client_id: uuid.UUID,
    proposal_id: uuid.UUID,
    selected_item_keys: Sequence[str] | None = None,
) -> Executed:
    """The client tapped an agent card. The action is checked again as if it were new.

    If it is refused, nothing changed and the card stays usable (the transaction is rolled
    back by the caller). A card works once.
    """
    # The client's profile is the first lock (docs/05 §6), before the card's: "delete my
    # account" holds the profile and then expires the cards, and a tap that held the card
    # first could deadlock with it at the same instant.
    clients.profile(tx, client_id, lock=True)
    proposal = _own(tx, client_id, proposal_id)
    if proposal.used_at is not None and (again := _again(tx, proposal)) is not None:
        return again
    _check_open(tx, proposal)
    kind = ProposalKind(proposal.kind)
    payload = proposal.payload
    key = _key(proposal)
    done = Executed(kind)

    if kind is ProposalKind.RESERVE:
        done = Executed(
            kind,
            orders=orders.reserve(
                tx,
                client_id=client_id,
                lines=_lines([payload]),
                pickup_day=date.fromisoformat(payload["pickup_day"]),
                source=_order_source(tx, proposal),
                idempotency_key=key,
            ),
        )
    elif kind is ProposalKind.RESERVE_GROUP:
        done = _reserve_group(tx, client_id, proposal, selected_item_keys, key)
    elif kind is ProposalKind.CANCEL:
        done = Executed(
            kind, orders=[orders.cancel_by_client(tx, client_id, uuid.UUID(payload["order_id"]))]
        )
    elif kind is ProposalKind.REQUEST_SUMMARY:
        done = Executed(kind, request=_start_request(tx, client_id, proposal, key))
    elif kind is ProposalKind.CONSTRAINT_CHANGE:
        prices = payload.get("item_max_prices")
        done = Executed(
            kind,
            request=requests.change_constraints(
                tx,
                client_id,
                uuid.UUID(payload["request_id"]),
                alternatives_ok=payload.get("alternatives_ok"),
                max_prices=(
                    {uuid.UUID(item): price for item, price in prices.items()} if prices else None
                ),
            ),
        )
    elif kind is ProposalKind.REMOVE_ITEM:
        requests.remove_item(tx, client_id, uuid.UUID(payload["request_item_id"]))
    elif kind is ProposalKind.OTHER_BRAND:
        raise ServiceError(
            Code.VALIDATION_ERROR,
            "This card reserves nothing: call the pharmacy and ask the pharmacist first.",
            reason="RESERVES_NOTHING",
        )
    else:
        # No tool creates an "accept offer" card: offers are system cards with their own
        # button (docs/06 §5.5). The kind stays in the vocabulary for a later version.
        raise ServiceError(Code.NOT_FOUND, "Unknown card.")
    proposal.used_at = tx.now
    return done


def _reserve_group(
    tx: Tx,
    client_id: uuid.UUID,
    proposal: Proposal,
    selected_item_keys: Sequence[str] | None,
    key: str,
) -> Executed:
    """[Reserve these]: the ticked items of one pharmacy's card, all or none (R-RQ6)."""
    items: list[dict[str, Any]] = proposal.payload["items"]
    known = {item["item_key"] for item in items}
    ticked = set(known if selected_item_keys is None else selected_item_keys)
    if not ticked or not ticked <= known:
        raise ServiceError(Code.SELECTION_INVALID, "Choose at least one of the items on this card.")
    chosen = [item for item in items if item["item_key"] in ticked]
    made = orders.reserve(
        tx,
        client_id=client_id,
        lines=_lines(chosen),
        pickup_day=date.fromisoformat(proposal.payload["pickup_day"]),
        source=_order_source(tx, proposal),
        idempotency_key=key,
    )
    left = [item for item in items if item["item_key"] not in ticked]
    if left:
        _tell_the_agent(
            tx,
            proposal,
            Decision.ITEMS_UNTICKED,
            [item["request_item_id"] for item in left if item.get("request_item_id")],
            items=[item["item_key"] for item in left],
        )
    return Executed(ProposalKind.RESERVE_GROUP, orders=made)


def _tell_the_agent(
    tx: Tx,
    proposal: Proposal,
    decision: Decision,
    request_item_ids: Sequence[str],
    **facts: Any,
) -> None:
    """Unticked or failed items go back to the agent, in the card's own conversation."""
    conversation = tx.session.get_one(Conversation, proposal.conversation_id)
    if conversation.kind == "request" and conversation.request_id is not None:
        if decision is Decision.ITEMS_UNTICKED:
            requests.items_unticked(
                tx,
                proposal.client_id,
                conversation.request_id,
                [uuid.UUID(item) for item in request_item_ids],
            )
        else:
            requests.group_item_failed(
                tx, proposal.client_id, conversation.request_id, facts["failed_items"]
            )
        return
    events.post_decision(tx, conversation.id, decision, proposal_id=proposal.id, **facts)


def report_failed_group(
    tx: Tx, *, client_id: uuid.UUID, proposal_id: uuid.UUID, error: ServiceError
) -> None:
    """A plan card couldn't be reserved. Run this in a new transaction after the refusal.

    Nothing was reserved. The agent gets a turn: it says which item failed, offers the
    rest again and keeps looking for the failed one (R-RQ6, docs/09 FA-22).
    """
    if error.code is not Code.GROUP_ITEM_FAILED:
        return
    proposal = tx.session.get(Proposal, proposal_id)
    if proposal is None or proposal.client_id != client_id:
        return
    failed = [
        {
            "request_item_id": item.get("request_item_id"),
            "listing_id": str(item.get("item_id")),
            "code": item.get("code"),
        }
        for item in error.details.get("failed_items", [])
    ]
    _tell_the_agent(tx, proposal, Decision.GROUP_ITEM_FAILED, [], failed_items=failed)


# What the agent noted about the client in the chat and a request's thread needs too:
# the language, how they get there, the day they come. Never the location (INV-24: it
# isn't in the case state), and nothing code wrote there (cards, plans).
CARRIED_INTO_A_REQUEST = ("language", "preference", "pickup_day", "situation_notes")


def _start_request(tx: Tx, client_id: uuid.UUID, proposal: Proposal, key: str) -> SourcingRequest:
    """[Start sourcing] on the agent's summary card (R-RQ1). The thread starts with what
    the client told the agent in the chat, so nothing is asked twice."""
    payload = proposal.payload
    conversation = tx.session.get_one(Conversation, proposal.conversation_id)
    location = travel.conversation_location(tx, conversation)
    if location is None:
        # The chat had no location of its own: the request starts from the client's
        # home, as the agent's tools did when they made the card.
        home = clients.home(tx, client_id)
        location = home.location if home is not None else None
    if location is None:
        raise ServiceError(
            Code.VALIDATION_ERROR,
            "Share your location or choose a district first.",
            reason="LOCATION_NEEDED",
        )
    return requests.create_request(
        tx,
        client_id=client_id,
        lines=[
            RequestLine(
                product_id=uuid.UUID(item["product_id"]),
                qty=int(item["qty"]),
                days_of_use=int(item["days_of_use"]),
                max_price_lbp=item.get("max_price_lbp"),
            )
            for item in payload["items"]
        ],
        location=location,
        alternatives_ok=bool(payload["alternatives_ok"]),
        idempotency_key=key,
        known={
            field: conversation.case_state[field]
            for field in CARRIED_INTO_A_REQUEST
            if field in (conversation.case_state or {})
        },
    )
