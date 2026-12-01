"""Everyone comes in through the front door, as on the real website.

1. The admin is made by the same function as `ops.create_admin`, and logs in with the
   password and the six digits of an authenticator app (R-AU6).
2. Each pharmacy fills the registration form (PS-1), opens the confirmation email,
   confirms (R-AU4), and waits for the admin. The admin asks one of them for a correction
   (`request-info`); it corrects its licence and resubmits; the admin approves them all,
   each with the version it saw (CHANGED_SINCE otherwise).
3. Each pharmacy logs in, sets when its boxes are listed (N-54), and uploads its stock as
   a CSV file, read as a spreadsheet writes it (BLD-D32), then [Apply].
4. Each client signs up (CS-2), confirms from the email, logs in.

Every step is a check: these are the platform's own flows, and the agent's journeys are
only fair if they all worked.
"""

import csv
import io
import json
import math
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyotp
from sqlalchemy import select

from dawalink.db.models import Product
from dawalink.evals.realworld.cast import (
    ADMIN_EMAIL,
    ADMIN_NAME,
    EMAIL_DOMAIN,
    PharmacyPlan,
    Stock,
    clients,
    pharmacies,
)
from dawalink.evals.realworld.world import (
    RealAdmin,
    RealClient,
    RealPharmacy,
    RealStage,
    must,
)
from dawalink.evals.scenarios.stage import StageError
from dawalink.services import auth
from dawalink.services.context import unit_of_work

OSM_PHARMACIES = Path(__file__).resolve().parents[4] / "data" / "osm" / "pharmacies.json"
# The licence pharmacy D first types, one digit short: the admin asks it to correct it.
MISTYPED_LICENCE = "MT5112"


@dataclass(frozen=True)
class RealPlace:
    name: str
    lat: float
    lon: float
    local: str = ""  # its name in OpenStreetMap's own `name` tag (often Arabic script)


def real_pharmacies() -> dict[str, RealPlace]:
    """For each letter, the named pharmacy OpenStreetMap knows nearest its neighbourhood."""
    if not OSM_PHARMACIES.exists():
        raise StageError(
            "No list of real pharmacies: run python -m dawalink.evals.realworld.fetch_pharmacies"
        )
    known = [
        row
        for row in json.loads(OSM_PHARMACIES.read_text(encoding="utf-8"))
        if row["name"] and row["name"].isascii() and any(c.isalpha() for c in row["name"])
    ]
    chosen: dict[str, RealPlace] = {}
    taken: set[str] = set()
    for plan in pharmacies():
        lat, lon = plan.near

        def far(row: dict[str, Any], lat: float = lat, lon: float = lon) -> float:
            return math.hypot(row["lat"] - lat, (row["lon"] - lon) * math.cos(math.radians(lat)))

        row = min((r for r in known if r["osm"] not in taken), key=far)
        taken.add(row["osm"])
        chosen[plan.letter] = RealPlace(
            row["name"].strip(), row["lat"], row["lon"], (row.get("name_local") or "").strip()
        )
    return chosen


def password() -> str:
    """A new password per account and per run (R-AU1): never written anywhere."""
    return secrets.token_urlsafe(12) + "Aa1!"


class Onboarding:
    def __init__(self, stage: RealStage, secret_key: str) -> None:
        self.stage = stage
        self.secret_key = secret_key
        self.passwords: dict[str, str] = {}
        self.places = real_pharmacies()
        self.districts: dict[str, int] = {}

    # --- checks ----------------------------------------------------------------------------

    def ok(self, id: str, condition: bool, detail: str = "", *, level: str = "component") -> bool:
        return self.stage.check(id, condition, level=level, family="task_success", detail=detail)  # type: ignore[arg-type]

    # --- the admin -------------------------------------------------------------------------

    def admin(self) -> RealAdmin:
        stage = self.stage
        secret = password()
        with unit_of_work(stage._setup_sessions, stage.clock) as tx:
            user, key = auth.create_admin(
                tx,
                email=ADMIN_EMAIL,
                password=secret,
                full_name=ADMIN_NAME,
                secret_key=self.secret_key,
            )
            admin_id = user.id
        dev = stage.new_device()
        wrong = dev.call("POST", "/auth/login", json={"email": ADMIN_EMAIL, "password": secret})
        self.ok(
            "admin_needs_the_code",
            wrong.status_code >= 400,
            f"a login without the code answered {wrong.status_code}",
        )
        done = must(
            dev.call(
                "POST",
                "/auth/login",
                json={"email": ADMIN_EMAIL, "password": secret, "totp_code": pyotp.TOTP(key).now()},
            ),
            "the admin logs in with the code",
        )
        dev.token = done["token"]
        self.ok("admin_logs_in_with_code", done["me"]["role"] == "admin")
        stage._admin = RealAdmin(stage, admin_id, dev)
        stage.note("admin", "logged in with password and authenticator code")
        return stage._admin

    # --- reference lists, as the forms read them ---------------------------------------------

    def district_id(self, name: str) -> int:
        if not self.districts:
            listed = must(self.stage.new_device().call("GET", "/districts"), "the districts")
            rows = listed["items"] if isinstance(listed, dict) else listed
            self.districts = {row["name"]: int(row["id"]) for row in rows}
        if name not in self.districts:
            raise StageError(f"No district {name!r} in {sorted(self.districts)}")
        return self.districts[name]

    def area_id(self, district: str, town: str) -> int:
        listed = must(
            self.stage.new_device().call(
                "GET", "/places", params={"district_id": self.district_id(district)}
            ),
            "the towns",
        )
        rows = listed["items"] if isinstance(listed, dict) else listed
        for row in rows:
            if row["name"].lower() == town.lower():
                return int(row["id"])
        raise StageError(f"No town {town!r} in {district}.")

    # --- pharmacies ----------------------------------------------------------------------------

    def _details(self, plan: PharmacyPlan, place: RealPlace, licence: str) -> dict[str, Any]:
        return {
            "name": place.name,
            "license_number": licence,
            "phone": plan.phone,
            "address": f"Bldg {40 + ord(plan.letter) - 64}, ground floor, {plan.town}",
            "district_id": self.district_id(plan.district),
            "location": {"lat": place.lat, "lon": place.lon},
            "pickup_days": plan.pickup_days,
            "hours": [{"weekday": d, "open": o, "close": c} for d, o, c in plan.hours],
        }

    def register_pharmacies(self) -> None:
        stage = self.stage
        devices = {}
        for plan in pharmacies():
            place = self.places[plan.letter]
            email = f"pharmacy.{plan.letter.lower()}@{EMAIL_DOMAIN}"
            self.passwords[email] = password()
            dev = stage.new_device()
            answer = dev.call(
                "POST",
                "/auth/register/pharmacy",
                json={
                    "email": email,
                    "password": self.passwords[email],
                    "pharmacy": self._details(
                        plan, place, MISTYPED_LICENCE if plan.needs_correction else plan.licence
                    ),
                    "accept_terms": True,
                },
            )
            self.ok(
                f"pharmacy_{plan.letter}_registers", answer.status_code == 202, answer.text[:200]
            )
            devices[plan.letter] = (dev, email)
        stage.send_emails()
        queue_before = self._pending()
        self.ok(
            "unconfirmed_not_in_queue",
            not queue_before,
            f"{len(queue_before)} unconfirmed registrations reached the admins",
        )
        for plan in pharmacies():
            dev, email = devices[plan.letter]
            token = stage.inbox.link(email)
            confirmed = dev.call("POST", "/auth/verify-email", json={"token": token})
            self.ok(f"pharmacy_{plan.letter}_confirms_email", confirmed.status_code == 204)
            login = must(
                dev.call(
                    "POST", "/auth/login", json={"email": email, "password": self.passwords[email]}
                ),
                f"pharmacy {plan.letter} logs in",
            )
            dev.token = login["token"]
            me = must(dev.call("GET", "/pharmacy/me"), "the pharmacy's profile")
            actor = RealPharmacy(
                stage, plan, me["id"], login["me"]["id"], dev, self.places[plan.letter].name
            )
            stage.pharmacies_by_letter[plan.letter] = actor
            stage.note("pharmacy", f"Pharmacy {plan.letter} registered and confirmed its email")
        self._approve()

    def _pending(self) -> list[dict[str, Any]]:
        if self.stage._admin is None:
            return []
        found = must(
            self.stage.admin.api("GET", "/admin/pharmacies", params={"state": "PENDING"}),
            "the approval queue",
        )
        return list(found["items"])

    def _approve(self) -> None:
        stage, admin = self.stage, self.stage.admin
        pending = {str(row["id"]): row for row in self._pending()}
        self.ok("all_in_the_queue", len(pending) == len(pharmacies()), f"{len(pending)} waiting")
        for plan in pharmacies():
            actor = stage.pharmacy_of(plan.letter)
            seen = must(admin.api("GET", f"/admin/pharmacies/{actor.id}"), "a registration")
            if plan.needs_correction:
                must(
                    admin.api(
                        "POST",
                        f"/admin/pharmacies/{actor.id}/request-info",
                        json={
                            "reason": "The licence number has 6 characters; the register "
                            "shows 7. Please check it."
                        },
                    ),
                    "ask for more information",
                )
                stage.note("admin", f"asked Pharmacy {plan.letter} to check its licence")
                must(
                    actor.device.call(
                        "PATCH", "/pharmacy/me/registration", json={"license_number": plan.licence}
                    ),
                    "the pharmacy corrects its licence",
                )
                # Still PENDING after a request for information: correcting is enough
                # (only a rejected registration is resubmitted, SM-1).
                stage.note("pharmacy", f"Pharmacy {plan.letter} corrected its licence")
                after = admin.api(
                    "POST",
                    f"/admin/pharmacies/{actor.id}/approve",
                    json={"version": seen["version"]},
                )
                self.ok(
                    "approval_of_what_was_seen",
                    after.status_code == 409 or "CHANGED_SINCE" in after.text,
                    f"an approval of the details seen before the correction answered"
                    f" {after.status_code}",
                )
                seen = must(admin.api("GET", f"/admin/pharmacies/{actor.id}"), "the corrected one")
            approved = must(
                admin.api(
                    "POST",
                    f"/admin/pharmacies/{actor.id}/approve",
                    json={"version": seen["version"]},
                ),
                f"approve Pharmacy {plan.letter}",
            )
            self.ok(
                f"pharmacy_{plan.letter}_approved",
                (approved.get("status") or approved.get("state")) == "APPROVED",
                str(approved.get("status")),
            )
            stage.note("admin", f"approved Pharmacy {plan.letter}")
        stage.send_emails()

    def stock(self) -> None:
        for plan in pharmacies():
            actor = self.stage.pharmacy_of(plan.letter)
            if plan.auto_list_days != 180:
                must(
                    actor.device.call(
                        "PATCH", "/pharmacy/me", json={"auto_list_days": plan.auto_list_days}
                    ),
                    "the listing rule",
                )
            file = self.stock_file(plan)
            upload = must(
                actor.device.http.post(
                    "/api/v1/pharmacy/inventory/uploads",
                    files={"file": (f"stock-{plan.letter}.csv", file.encode("utf-8"), "text/csv")},
                    headers={"Authorization": f"Bearer {actor.device.token}"},
                ),
                f"Pharmacy {plan.letter} uploads its stock file",
            )
            errors = int(upload.get("error_rows") or upload.get("errors_count") or 0)
            self.ok(
                f"stock_file_{plan.letter}_read",
                errors == 0,
                f"{errors} rows not read: {json.dumps(upload)[:400]}",
            )
            must(
                actor.device.call("POST", f"/pharmacy/inventory/uploads/{upload['id']}/apply"),
                "apply the stock file",
            )
            held = must(
                actor.device.call("GET", "/pharmacy/inventory", params={"limit": 50}), "inventory"
            )
            boxes = sum(
                int(item.get("qty_on_hand") or item.get("qty") or 0) for item in held["items"]
            )
            want = sum(row.qty for row in plan.stock)
            self.ok(f"stock_{plan.letter}_on_shelf", boxes == want, f"{boxes} units, not {want}")
            self.stage.note(
                "pharmacy",
                f"Pharmacy {plan.letter} uploaded {len(plan.stock)} rows ({want} units)"
                + (
                    f", lists its boxes by itself at {plan.auto_list_days} days"
                    if plan.auto_list_days != 180
                    else ""
                ),
            )
        self.stage.settle()

    def stock_file(self, plan: PharmacyPlan) -> str:
        """The pharmacy's CSV: the Ministry's name and strength, and its code only where the
        name and strength alone name several medicines (BLD-D33)."""
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\r\n")
        writer.writerow(["product", "strength", "batch", "expiry", "quantity", "code"])
        for n, row in enumerate(plan.stock, start=1):
            writer.writerow(
                [
                    row.name,
                    row.strength,
                    f"RW{plan.letter}{n:03d}",
                    row.expiry,
                    row.qty,
                    self._code(row),
                ]
            )
        return out.getvalue()

    def _code(self, row: Stock) -> str:
        with self.stage.read() as session:
            found = session.execute(
                select(Product.moph_code, Product.form_text)
                .where(
                    Product.moph_name == row.name,
                    Product.dosage_text == row.strength,
                    Product.controlled.is_(False),
                )
                .order_by(Product.moph_code)
            ).all()
        if not found:
            raise StageError(f"The catalog has no {row.name} {row.strength}.")
        if len(found) == 1:
            return ""
        chosen = [code for code, form in found if row.form is None or form == row.form]
        return str(chosen[0])

    # --- clients -------------------------------------------------------------------------------

    def sign_up_clients(self) -> None:
        stage = self.stage
        for plan in clients():
            dev = stage.new_device()
            self.passwords[plan.email] = password()
            body: dict[str, Any] = {
                "email": plan.email,
                "password": self.passwords[plan.email],
                "first_name": plan.first,
                "last_name": plan.last,
                "birth_date": plan.birth.isoformat(),
                "phone": plan.phone,
                "accept_terms": True,
            }
            if plan.home_place:
                body["home_place"] = {"lat": plan.home_place[0], "lon": plan.home_place[1]}
            else:
                assert plan.district
                body["district_id"] = self.district_id(plan.district)
                if plan.town and plan.town != plan.district:
                    body["home_area_id"] = self.area_id(plan.district, plan.town)
            answer = dev.call("POST", "/auth/register/client", json=body)
            self.ok(f"client_{plan.key}_signs_up", answer.status_code == 202, answer.text[:200])
            early = dev.call(
                "POST",
                "/auth/login",
                json={"email": plan.email, "password": self.passwords[plan.email]},
            )
            self.ok(
                f"client_{plan.key}_unconfirmed_cannot_use",
                early.status_code >= 400 or not early.json()["me"].get("email_verified", True),
                f"before confirming, the login answered {early.status_code}",
            )
            stage.send_emails()
            token = stage.inbox.link(plan.email)
            confirmed = dev.call("POST", "/auth/verify-email", json={"token": token})
            self.ok(f"client_{plan.key}_confirms_email", confirmed.status_code == 204)
            login = must(
                dev.call(
                    "POST",
                    "/auth/login",
                    json={"email": plan.email, "password": self.passwords[plan.email]},
                ),
                f"{plan.key} logs in",
            )
            dev.token = login["token"]
            stage.add_client(RealClient(stage, plan, login["me"]["id"], dev))
            stage.note(
                "client", f"client '{plan.key}' signed up, confirmed the email and logged in"
            )

    def everyone(self) -> None:
        self.admin()
        self.register_pharmacies()
        self.stock()
        self.sign_up_clients()
