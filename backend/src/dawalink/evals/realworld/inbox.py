"""Real emails: the worker sends them to the local mail catcher (mailpit), and a person of
the story opens their inbox there to read the confirmation link, as anyone would.

The development stack's mailpit takes SMTP inside Docker's own network only; from this
computer it takes an email through its HTTP API, which is the same message in the same
inbox (http://localhost:8025).
"""

import re
import time
from dataclasses import dataclass

import httpx

from dawalink.services.email import MailServerDown

MAILPIT = "http://127.0.0.1:8025"
SENDER = "DawaLink <noreply@dawalink.test>"
_LINK = re.compile(r"https?://\S+?/(verify-email|reset-password)\?token=([A-Za-z0-9_\-]+)")


class MailpitSender:
    """The worker's email sender (`services.email.EmailSender`), into mailpit."""

    def __init__(self, base: str = MAILPIT) -> None:
        self._base = base
        self.sent = 0

    def send(self, to: str, subject: str, body: str) -> None:
        try:
            response = httpx.post(
                f"{self._base}/api/v1/send",
                json={
                    "From": {"Email": "noreply@dawalink.test", "Name": "DawaLink"},
                    "To": [{"Email": to}],
                    "Subject": subject,
                    "Text": body,
                },
                timeout=10,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise MailServerDown(str(error)) from error
        self.sent += 1


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str


class Inbox:
    """Reading what reached an address, newest first."""

    def __init__(self, base: str = MAILPIT) -> None:
        self._base = base

    def available(self, tries: int = 5) -> bool:
        for _ in range(tries):
            try:
                if httpx.get(f"{self._base}/api/v1/info", timeout=5).status_code == 200:
                    return True
            except httpx.HTTPError:
                pass
            time.sleep(2)
        return False

    def clear(self, address_part: str) -> None:
        """Deletes the run's earlier emails (every address of the run's own domain)."""
        httpx.request(
            "DELETE",
            f"{self._base}/api/v1/search",
            params={"query": f"to:{address_part}"},
            timeout=10,
        )

    def of(self, address: str) -> list[Email]:
        found = httpx.get(
            f"{self._base}/api/v1/search",
            params={"query": f"to:{address}", "limit": 50},
            timeout=10,
        ).json()
        emails = []
        for summary in found.get("messages") or []:
            message = httpx.get(f"{self._base}/api/v1/message/{summary['ID']}", timeout=10).json()
            emails.append(Email(address, message.get("Subject", ""), message.get("Text", "")))
        return emails

    def link(self, address: str, kind: str = "verify-email", wait_s: float = 10) -> str:
        """The token of the newest link of this kind sent to `address`."""
        deadline = time.monotonic() + wait_s
        while True:
            for email in self.of(address):
                for found in _LINK.finditer(email.body):
                    if found.group(1) == kind:
                        return found.group(2)
            if time.monotonic() > deadline:
                raise LookupError(f"No {kind} link reached {address}.")
            time.sleep(0.5)
