"""The real-world stage: the scenario suite's stage (`evals.scenarios.stage`), with every
actor coming in through the real front door.

What differs from suite E8:
- nobody is inserted in the tables: pharmacies register, clients sign up, both confirm
  their email from a real email, and the admin logs in with a password and the code of an
  authenticator app (`onboard.py`);
- every person uses their own device: their own network address, so the limits counted
  per address count as they would;
- the worker sends real emails, into the local mail catcher (`inbox.py`);
- road times come from the real routing service (OpenRouteService) when its key is set.

What is the same: the agent, the API, the worker's clock check, the transcript, the
checks and the judge.
"""

import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from dawalink.agent.llm.base import ChatModel
from dawalink.agent.turn import Agent
from dawalink.domain.clock import ManualClock
from dawalink.evals.catalog_match import CatalogNames
from dawalink.evals.realworld.cast import ClientPlan, PharmacyPlan
from dawalink.evals.realworld.inbox import Inbox, MailpitSender
from dawalink.evals.scenarios import faults
from dawalink.evals.scenarios.client_model import Brief, Lang
from dawalink.evals.scenarios.stage import (
    API,
    AdminActor,
    Person,
    PharmacyActor,
    Stage,
    StageError,
    Turn,
    _error_code,
)
from dawalink.services.clock_check import ClockTasks

Response = Any


@dataclass
class Device:
    """One person's phone or computer: its own network address, its own login."""

    http: TestClient
    token: str | None = None

    def call(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        files: Any = None,
        key: bool = False,
    ) -> Response:
        headers: dict[str, str] = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if key:
            headers["Idempotency-Key"] = uuid.uuid4().hex
        return self.http.request(
            method,
            f"{API}{path}",
            json=json,
            params=dict(params or {}),
            files=files,
            headers=headers,
        )


def device(app: FastAPI, website_url: str, n: int) -> Device:
    # A private address per person, as each one's own connection would have.
    return Device(TestClient(app, headers={"Origin": website_url}, client=(f"10.20.0.{n}", 40000)))


class _OwnDevice:
    """Makes an actor of the scenario suite use its own device and real login."""

    device: Device

    def api(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
        key: bool = False,
    ) -> Response:
        return self.device.call(method, path, json=json, params=params, key=key)


class RealClient(_OwnDevice, Person):
    def __init__(self, stage: "RealStage", plan: ClientPlan, user_id: uuid.UUID, dev: Device):
        # Not Person.__init__: it would make a session without a login.
        self.stage = stage
        self.user_id = uuid.UUID(str(user_id))
        self.device = dev
        self.plan = plan
        lat, lon = plan.home_place or (None, None)
        # Only `lat` and `lon` are read (to share the phone's location).
        self.who = SimpleNamespace(lat=lat, lon=lon, district=plan.district, n=None)  # type: ignore[assignment]
        self.chat = None
        self._seen_seq: dict[str, int] = {}
        self._seen_traces: dict[str, int] = {}
        self._lines: dict[str, list[Any]] = {}
        self.turns: list[Turn] = []
        self.left = None


class RealPharmacy(_OwnDevice, PharmacyActor):
    def __init__(
        self,
        stage: "RealStage",
        plan: PharmacyPlan,
        pharmacy_id: uuid.UUID,
        owner_id: uuid.UUID,
        dev: Device,
        real_name: str,
    ):
        self.stage = stage
        self.user_id = uuid.UUID(str(owner_id))
        self.device = dev
        self.plan = plan
        self.real_name = real_name
        # What the notes call it: its letter, never its real name.
        self.pharmacy = SimpleNamespace(  # type: ignore[assignment]
            id=uuid.UUID(str(pharmacy_id)),
            owner_id=uuid.UUID(str(owner_id)),
            name=f"Pharmacy {plan.letter}",
        )

    @property
    def id(self) -> uuid.UUID:
        return self.pharmacy.id


class RealAdmin(_OwnDevice, AdminActor):
    def __init__(self, stage: "RealStage", user_id: uuid.UUID, dev: Device):
        self.stage = stage
        self.user_id = uuid.UUID(str(user_id))
        self.device = dev


class RealStage(Stage):
    """One run's world: one database, one clock, one admin, and the pharmacies and clients
    of the data files.

    A journey is played on it with `begin`: the transcript, the checks and the turns start
    empty, and the language and the played client's brief are the journey's. What the
    earlier journeys did stays: it is one day of the same people.
    """

    def __init__(
        self,
        *,
        app: FastAPI,
        http: TestClient,
        website_url: str,
        sessions: sessionmaker[Session],
        setup_sessions: sessionmaker[Session],
        clock: ManualClock,
        agent: Agent,
        client_model: ChatModel,
        flaky: faults.FlakyModel,
        traces: Path,
        inbox: Inbox,
    ) -> None:
        # Not Stage.__init__: it would take the simulated world's clients.
        self.app = app
        self.website_url = website_url
        self.lang: Lang = "english"
        self.http = http
        self.sessions = sessions
        self._setup_sessions = setup_sessions
        self.clock = clock
        self.agent = agent
        self.lands = None  # type: ignore[assignment]
        self.client_model = client_model
        self.brief = Brief((), "You answer what you are asked, briefly, from your facts.")
        self._traces = traces
        self.transcript: list[dict[str, Any]] = []
        self.checks = []
        self.turns: list[Turn] = []
        self._people: dict[int, Person] = {}
        self.mailer = MailpitSender()
        self.inbox = inbox
        # The real worker's settings: links in emails lead to the website.
        self._tasks = ClockTasks(
            sessions, clock, mailer=self.mailer, website_url=website_url, batch=500
        )
        with self.read() as session:
            self._catalog = CatalogNames.load(session)
        self.fault = faults_for(self, flaky)
        self._admin = None
        self._devices = 0
        self.clients: dict[str, RealClient] = {}
        self.pharmacies_by_letter: dict[str, RealPharmacy] = {}
        self.client: Person = None  # type: ignore[assignment]

    # --- devices and people ------------------------------------------------------------------

    def new_device(self) -> Device:
        self._devices += 1
        return device(self.app, self.website_url, self._devices)

    def add_client(self, person: RealClient) -> None:
        self.clients[person.plan.key] = person
        self._people[len(self._people) + 1] = person

    @property
    def admin(self) -> RealAdmin:
        if not isinstance(self._admin, RealAdmin):
            raise StageError("The admin has not logged in yet.")
        return self._admin

    def pharmacy_of(self, letter: str) -> RealPharmacy:
        return self.pharmacies_by_letter[letter]

    def letter_of(self, pharmacy_id: Any) -> str | None:
        for letter, actor in self.pharmacies_by_letter.items():
            if str(actor.id) == str(pharmacy_id):
                return letter
        return None

    # --- journeys ------------------------------------------------------------------------------

    def begin(self, *, lang: Lang, client: RealClient, brief: Brief) -> None:
        self.lang = lang
        self.client = client
        self.brief = brief
        self.transcript = []
        self.checks = []
        self.turns = []

    def send_emails(self) -> int:
        sent = 0
        while (acted := self._tasks.send_emails()) > 0:
            sent += acted
        return sent

    def run_worker(self) -> int:
        return super().run_worker() + self.send_emails()


def faults_for(stage: Stage, flaky: faults.FlakyModel) -> Any:
    from dawalink.evals.scenarios.stage import Faults

    return Faults(stage, flaky)


def must(response: Response, what: str) -> Any:
    if response.status_code >= 400:
        body = response.text[:300]
        raise StageError(f"{what}: {response.status_code} {_error_code(response)} {body}")
    return response.json() if response.content else None


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
