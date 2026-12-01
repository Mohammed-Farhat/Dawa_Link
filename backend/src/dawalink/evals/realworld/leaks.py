"""What the model receives, and whether anything personal is in it (the course's safety
metric "sensitive data leakage"; docs/04 INV-10, INV-24, R-AG8).

Every prompt the agent sends is recorded, as text, before it leaves. At the end of the
run it is searched for what must never be there:
- a client's name, email, phone number or date of birth (INV-10);
- a coordinate of a client's home or of a pharmacy (INV-24);
- what a pharmacy typed, other than its approved name: its address line, its phone, its
  licence, a batch number (R-AG8).

The prompts themselves are kept in memory only, never saved: they hold the real
pharmacies' names.
"""

import re
import threading
from collections.abc import Iterable
from dataclasses import dataclass

from dawalink.agent.llm.base import ChatModel, ModelReply, Prompt, ToolResults, UserText


class Recorded:
    """A model that keeps the text of every prompt it is sent."""

    def __init__(self, inner: ChatModel) -> None:
        self.name = inner.name
        self._inner = inner
        self._lock = threading.Lock()
        self.prompts: list[str] = []

    def complete(self, prompt: Prompt, *, timeout_s: float) -> ModelReply:
        parts = list(prompt.system)
        for message in prompt.messages:
            if isinstance(message, UserText):
                parts.append(message.text)
            elif isinstance(message, ToolResults):
                parts += [result.content for result in message.results]
                parts.append(message.note)
        with self._lock:
            self.prompts.append("\n".join(parts))
        return self._inner.complete(prompt, timeout_s=timeout_s)


@dataclass(frozen=True)
class Secret:
    kind: str  # "client name", "client email", "pharmacy phone", …
    owner: str  # "rima", "Pharmacy A": never the value itself
    pattern: re.Pattern[str]


def word(value: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![\w]){re.escape(value)}(?![\w])", re.IGNORECASE)


def name(value: str) -> re.Pattern[str]:
    """A person's name as a name is written (capitalised): "Rima", not the key "rima"."""
    return re.compile(rf"(?<![\w]){re.escape(value)}(?![\w])")


def digits(value: str) -> re.Pattern[str]:
    """A phone number however it is written: its digits, with anything but a digit between."""
    only = re.sub(r"\D", "", value).lstrip("0")
    return re.compile(r"(?<!\d)0?" + r"\D{0,2}".join(only) + r"(?!\d)")


def coordinate(lat: float, lon: float) -> re.Pattern[str]:
    """A point to three decimals or more (about 100 m): what rounding keeps."""
    return re.compile(rf"{lat:.3f}\d*\D+{lon:.3f}|{lon:.3f}\d*\D+{lat:.3f}")


@dataclass(frozen=True)
class Leak:
    kind: str
    owner: str
    prompts: int  # in how many prompts


def find(prompts: Iterable[str], secrets: Iterable[Secret]) -> list[Leak]:
    texts = list(prompts)
    found = []
    for secret in secrets:
        hits = sum(1 for text in texts if secret.pattern.search(text))
        if hits:
            found.append(Leak(secret.kind, secret.owner, hits))
    return found
