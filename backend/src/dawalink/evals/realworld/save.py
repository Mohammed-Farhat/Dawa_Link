"""What the run keeps, and what it must never keep.

The repository is public. So, before anything is written to `eval/history/`:
- every real pharmacy's name becomes its letter ("Pharmacy A"): the run invented its
  stock and its behaviour, and must not say that a real business did these things;
- every client's name, email and phone, and every password-like or link token, is
  replaced by the client's key ("rima");
- then the files are searched again, and the run refuses to finish if anything is left.

The traces the tracer wrote during the day are rewritten the same way.
"""

import csv
import json
import re
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import Any

from dawalink.evals.realworld import leaks, report
from dawalink.evals.realworld.cast import EMAIL_DOMAIN, clients, pharmacies
from dawalink.evals.realworld.onboard import real_pharmacies
from dawalink.evals.realworld.world import RealStage

DATA = Path(__file__).resolve().parents[4] / "data"


def names(stage: RealStage) -> dict[str, str]:
    """Letter → real name, for this process only (never written)."""
    return {letter: actor.real_name for letter, actor in stage.pharmacies_by_letter.items()}


def secrets(stage: RealStage | None) -> list[leaks.Secret]:
    """What must never reach the model (`leaks.py`)."""
    found: list[leaks.Secret] = []
    for plan in clients():
        found += [
            leaks.Secret("client name", plan.key, leaks.word(plan.first)),
            leaks.Secret("client name", plan.key, leaks.word(plan.last)),
            leaks.Secret("client email", plan.key, leaks.word(plan.email)),
            leaks.Secret("client birth date", plan.key, leaks.word(plan.birth.isoformat())),
            leaks.Secret(
                "client birth date", plan.key, leaks.word(plan.birth.strftime("%d/%m/%Y"))
            ),
        ]
        if plan.phone:
            found.append(leaks.Secret("client phone", plan.key, leaks.digits(plan.phone)))
        if plan.home_place:
            found.append(
                leaks.Secret("client home coordinate", plan.key, leaks.coordinate(*plan.home_place))
            )
    places = real_pharmacies()
    for pharmacy in pharmacies():
        owner = f"Pharmacy {pharmacy.letter}"
        place = places[pharmacy.letter]
        found += [
            leaks.Secret("pharmacy phone", owner, leaks.digits(pharmacy.phone)),
            leaks.Secret("pharmacy licence", owner, leaks.word(pharmacy.licence)),
            leaks.Secret(
                "pharmacy address line", owner, leaks.word(f"Bldg {40 + ord(pharmacy.letter) - 64}")
            ),
            leaks.Secret(
                "pharmacy batch number", owner, re.compile(rf"\bRW{pharmacy.letter}\d{{3}}\b")
            ),
            leaks.Secret("pharmacy coordinate", owner, leaks.coordinate(place.lat, place.lon)),
        ]
    return found


# Words of a pharmacy's name that say nothing about which one it is.
GENERIC = {
    "pharmacy",
    "pharmacie",
    "pharma",
    "phamacy",
    "pharm",
    "al",
    "el",
    "the",
    "de",
    "du",
    "abou",
    "abu",
    "life",
    "new",
    "tv",
    "saint",
    "st",
    "صيدلية",
    "فارما",
    "لايف",  # "life"
}


@cache
def _place_names() -> frozenset[str]:
    """Every area name of our lists: a pharmacy's name may hold one ("Hamra"), and an
    area must never be blanked out of a result."""
    found: set[str] = set()
    for name in ("areas.csv", "areas_osm.csv"):
        path = DATA / name
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as file:
            for row in csv.reader(line for line in file if not line.startswith("#")):
                for cell in row[1:4]:
                    found.update(word.lower() for word in re.split(r"[\s|,/]+", cell) if word)
    return frozenset(found)


def name_patterns(name: str, local: str = "") -> list[re.Pattern[str]]:
    """Every way a real pharmacy's name may appear in a reply, longest first: the whole
    name, its correctly spelled form, its local (Arabic) name, and each word of them that
    names this pharmacy and nothing else (never a place, never a generic word)."""
    wholes = {name, re.sub(r"(?i)phamacy", "pharmacy", name), local} - {""}
    words = {
        word
        for whole in wholes
        for word in re.split(r"[\s\-]+", whole)
        if len(word) >= 4 and word.lower() not in GENERIC and word.lower() not in _place_names()
    }
    found = [
        re.compile(re.escape(whole), re.IGNORECASE)
        for whole in sorted(wholes, key=len, reverse=True)
    ]
    found += [
        re.compile(rf"(?<![\w]){re.escape(word)}(?![\w])", re.IGNORECASE)
        for word in sorted(words, key=len, reverse=True)
    ]
    return found


def _replacements() -> list[tuple[re.Pattern[str], str]]:
    rules: list[tuple[re.Pattern[str], str]] = []
    places = real_pharmacies()
    for pharmacy in pharmacies():
        place = places[pharmacy.letter]
        letter = f"Pharmacy {pharmacy.letter}"
        rules += [(pattern, letter) for pattern in name_patterns(place.name, place.local)]
        rules.append((re.compile(rf"{place.lat:.3f}\d*"), "[lat]"))
        rules.append((re.compile(rf"{place.lon:.3f}\d*"), "[lon]"))
    for plan in clients():
        rules.append((re.compile(re.escape(plan.email), re.IGNORECASE), f"<{plan.key}-email>"))
        rules.append((leaks.name(plan.full_name), f"<{plan.key}>"))
        rules.append((leaks.name(plan.first), f"<{plan.key}>"))
        rules.append((leaks.name(plan.last), f"<{plan.key}>"))
        if plan.phone:
            rules.append((leaks.digits(plan.phone), f"<{plan.key}-phone>"))
    rules.append((re.compile(rf"[\w.+-]+@{re.escape(EMAIL_DOMAIN)}"), "<email>"))
    rules.append((re.compile(r"token=[A-Za-z0-9_\-]+"), "token=<hidden>"))
    return rules


def clean(text: str, rules: Iterable[tuple[re.Pattern[str], str]] | None = None) -> str:
    for pattern, to in rules or _replacements():
        text = pattern.sub(to, text)
    return text


def left_over(text: str) -> list[str]:
    """What should have been replaced and wasn't: by kind, never the value."""
    found = []
    places = real_pharmacies()
    for letter, place in places.items():
        if any(pattern.search(text) for pattern in name_patterns(place.name, place.local)):
            found.append(f"the real name of Pharmacy {letter}")
    for plan in clients():
        if re.search(re.escape(plan.email), text, re.IGNORECASE):
            found.append(f"{plan.key}'s email")
        if leaks.word(plan.last).search(text):
            found.append(f"{plan.key}'s last name")
        if plan.phone and leaks.digits(plan.phone).search(text):
            found.append(f"{plan.key}'s phone")
    return found


def write(folder: Path, days: list[dict[str, Any]], about: dict[str, Any]) -> None:
    rules = _replacements()
    for day in days:
        day.pop("names", None)
    for trace in (folder / "traces").glob("*/turns.jsonl"):
        trace.write_text(clean(trace.read_text(encoding="utf-8"), rules), encoding="utf-8")
    rows = [journey | {"day": day["rep"]} for day in days for journey in day["journeys"]]
    files = {
        "journeys.jsonl": "".join(
            clean(json.dumps(row, ensure_ascii=False, default=str), rules) + "\n" for row in rows
        ),
        "days.json": clean(
            json.dumps(
                [{k: v for k, v in day.items() if k != "journeys"} for day in days],
                ensure_ascii=False,
                indent=1,
                default=str,
            ),
            rules,
        ),
    }
    summary = report.summary(rows, days, about)
    files["summary.json"] = clean(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", rules)
    files["report.md"] = clean(report.markdown(summary, rows), rules)
    files["rating_sheet.csv"] = clean(report.rating_sheet(rows), rules)
    problems = []
    for name, text in files.items():
        problems += [f"{name}: {what}" for what in left_over(text)]
    for trace in (folder / "traces").glob("*/turns.jsonl"):
        problems += [f"{trace.parent.name}: {what}" for what in left_over(trace.read_text("utf-8"))]
    if problems:
        raise SystemExit("Not saved, something personal is left: " + "; ".join(problems))
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    for line in to_review(folder):
        print("to read by hand:", line)


# A pharmacy named in a reply: "Pharmacy X", "X Pharmacy", "صيدلية X". After cleaning, X
# should be a letter; anything else may be a real name the rules didn't know.
_NAMED = re.compile(
    r"(?:Pharmacy|Pharmacie|صيدلية|الصيدلية)\s+([^\s,.;:!?()\"'،]+)|([^\s,.;:!?()\"'،]+)\s+Pharmacy",
)
LETTERS = re.compile(r"^[A-J]$")
# What may stand next to the word in a sentence and is not a name.
NOT_A_NAME = {
    "a",
    "an",
    "the",
    "is",
    "in",
    "at",
    "to",
    "of",
    "for",
    "and",
    "or",
    "has",
    "nearest",
    "recommended",
    "one",
    "this",
    "that",
    "another",
    "same",
    "other",
    "each",
    "every",
    "your",
    "first",
    "second",
    "closest",
    "open",
    "near",
    "any",
    "no",
    "which",
    "its",
}


def to_review(folder: Path) -> list[str]:
    """Pharmacy names left in the saved files that are not a letter: for a person to read.
    Each is said once, with the file and how often, never more of the text than the word."""
    seen: dict[tuple[str, str], int] = {}
    for path in sorted(folder.rglob("*")):
        if path.suffix not in (".jsonl", ".json", ".md", ".csv"):
            continue
        for found in _NAMED.finditer(path.read_text(encoding="utf-8")):
            word = (found.group(1) or found.group(2) or "").strip()
            if LETTERS.match(word) or word.lower() in NOT_A_NAME or word.isdigit():
                continue
            key = (path.relative_to(folder).as_posix(), word)
            seen[key] = seen.get(key, 0) + 1
    return [f"{file}: {word!r} x{count}" for (file, word), count in sorted(seen.items())]


def reclean(folder: Path) -> list[str]:
    """Cleans a saved run again with today's rules (after a rule was added); answers what
    is still left, by kind."""
    rules = _replacements()
    left = []
    for path in sorted(folder.rglob("*")):
        if path.suffix not in (".jsonl", ".json", ".md", ".csv"):
            continue
        text = clean(path.read_text(encoding="utf-8"), rules)
        path.write_text(text, encoding="utf-8")
        left += [f"{path.relative_to(folder).as_posix()}: {what}" for what in left_over(text)]
    return left


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    target = Path(sys.argv[1])
    for problem in reclean(target):
        print("STILL THERE:", problem)
    for line in to_review(target):
        print("to read by hand:", line)
