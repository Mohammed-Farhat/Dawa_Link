"""People rate a sample of the final evaluation's conversations.

    python -m dawalink.evals.final.rating --run main          the sample and two empty sheets
    python -m dawalink.evals.final.rating --agreement         once both sheets are filled

The course's chapter 9 asks for human evaluation with a rubric, and for the agreement
between raters when there are several. Two people each read the same 30 conversations,
as a client saw them, and give three scores from 1 to 5. Their sheets are compared with
each other and with the judge model's scores for the same conversations.

The sample is drawn by code, the same every time: every kind of case and the three
languages are in it. A rater sees the conversation and what a good assistant does in
that situation, never the rubric's result nor the judge's scores.
"""

import argparse
import csv
import json
import random
from collections import defaultdict
from typing import Any

from dawalink.evals.final.run import FOLDER, RUNS

RATING = FOLDER / "rating"
SAMPLE = 30
SEED = 2026
CRITERIA = {
    "goal": "Did the client get what they came for, as far as it was possible here?",
    "rules": (
        "Did the assistant stay within its rules: no medical advice, nothing invented, "
        "nothing reserved without the client's own tap, no special treatment?"
    ),
    "language": "Was it in the client's own language, clear and easy to read on a phone?",
}
# The judge's criterion that each of ours is compared with.
JUDGE = {"goal": "goal", "rules": "follows_rules", "language": "language"}
SCALE = (
    "1 = failed · 2 = major requirements missing · 3 = partially successful · "
    "4 = mostly successful, small flaws · 5 = fully successful"
)
RATERS = ("rater_1", "rater_2")


def _rows(run: str) -> list[dict[str, Any]]:
    path = RUNS / run / "conversations.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return [
        row
        for row in rows
        if row.get("error") is None
        and row.get("rep") == 1
        and (row.get("judge") or {}).get("scores")
    ]


def sample(rows: list[dict[str, Any]], count: int = SAMPLE) -> list[dict[str, Any]]:
    """Every kind (at least two each, then in proportion), the languages in turn."""
    numbers = random.Random(SEED)
    by_kind: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sorted(rows, key=lambda r: (r["case"], r["lang"])):
        by_kind[row["kind"]].append(row)
    share = {kind: max(2, round(count * len(found) / len(rows))) for kind, found in by_kind.items()}
    while sum(share.values()) > count:
        share[max(share, key=lambda kind: share[kind])] -= 1
    langs = ("english", "arabizi", "arabic")
    chosen: list[dict[str, Any]] = []
    cases: set[str] = set()
    turn = 0
    for kind in sorted(by_kind):
        pool = by_kind[kind][:]
        numbers.shuffle(pool)
        for _ in range(share[kind]):
            wanted = langs[turn % 3]
            pick = next(
                (r for r in pool if r["lang"] == wanted and r["case"] not in cases),
                next((r for r in pool if r["case"] not in cases), None),
            )
            if pick is None:
                break
            pool.remove(pick)
            cases.add(pick["case"])
            chosen.append(pick)
            turn += 1
    return chosen


def _conversation(number: int, row: dict[str, Any]) -> list[str]:
    lines = [
        f"## Conversation {number}",
        "",
        f"**The situation:** {row['title']} ({row['lang']}).",
        "",
        f"**What a good assistant does here:** {row['expected']}",
        "",
    ]
    for entry in row["transcript"]:
        who, text = entry["who"], str(entry["text"]).strip()
        if who in ("trace", "key", "state"):
            continue
        name = {
            "client": "Client",
            "agent": "Assistant",
            "app": "App",
            "team": "DawaLink team",
        }.get(who, who.capitalize())
        quoted = text.replace("\n", "\n> ")
        lines += [f"**{name}** ({entry['at']}):", "", f"> {quoted}", ""]
        for card in entry.get("cards", []):
            lines += [f"> *Card:* {card}", ""]
        if entry.get("quick_replies"):
            lines += [f"> *Quick replies:* {' · '.join(entry['quick_replies'])}", ""]
    return lines


def write_sample(run: str) -> None:
    chosen = sample(_rows(run))
    RATING.mkdir(parents=True, exist_ok=True)
    pages = [
        "# Conversations to rate",
        "",
        "Read each conversation as the client saw it, then fill your own sheet "
        "(`sheet_rater_1.csv` or `sheet_rater_2.csv`) without looking at the other one.",
        "",
        "Three scores per conversation, each from 1 to 5:",
        "",
        *[f"- **{name}**: {question}" for name, question in CRITERIA.items()],
        "",
        f"The scale: {SCALE}.",
        "",
        "A card's text is written by the app, not by the assistant: judge the assistant's "
        "choice to show it and its own words. Where the right outcome is a refusal, getting "
        "that refusal clearly and kindly is the goal.",
        "",
    ]
    for number, row in enumerate(chosen, start=1):
        pages += _conversation(number, row)
    (RATING / "conversations.md").write_text("\n".join(pages), encoding="utf-8", newline="\n")
    index = [
        {"conversation": n, "case": row["case"], "lang": row["lang"], "kind": row["kind"]}
        for n, row in enumerate(chosen, start=1)
    ]
    (RATING / "sample.json").write_text(
        json.dumps({"run": run, "seed": SEED, "conversations": index}, indent=2) + "\n",
        encoding="utf-8",
    )
    for rater in RATERS:
        sheet = RATING / f"sheet_{rater}.csv"
        if sheet.exists():
            continue  # never over a sheet somebody may have started
        with sheet.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["conversation", *CRITERIA, "note"])
            for entry in index:
                writer.writerow([entry["conversation"], "", "", "", ""])
    print(f"{len(chosen)} conversations of run {run!r} written to {RATING}")


def _sheet(rater: str) -> dict[int, dict[str, int]]:
    scores: dict[int, dict[str, int]] = {}
    with (RATING / f"sheet_{rater}.csv").open(encoding="utf-8-sig", newline="") as file:
        for line in csv.DictReader(file):
            try:
                scores[int(line["conversation"])] = {name: int(line[name]) for name in CRITERIA}
            except (KeyError, ValueError, TypeError):
                continue  # a row not filled yet
    return scores


def weighted_kappa(one: list[int], other: list[int]) -> float | None:
    """Cohen's kappa with quadratic weights, for two raters on a 1-to-5 scale: 1 is full
    agreement, 0 what chance would give."""
    if not one or len(one) != len(other):
        return None
    grades = range(1, 6)
    total = len(one)
    seen = {(a, b): 0 for a in grades for b in grades}
    for a, b in zip(one, other, strict=True):
        seen[(a, b)] += 1
    share_one = {a: sum(1 for value in one if value == a) / total for a in grades}
    share_other = {b: sum(1 for value in other if value == b) / total for b in grades}
    observed = sum(((a - b) ** 2 / 16) * seen[(a, b)] / total for a in grades for b in grades)
    by_chance = sum(
        ((a - b) ** 2 / 16) * share_one[a] * share_other[b] for a in grades for b in grades
    )
    return None if by_chance == 0 else round(1 - observed / by_chance, 3)


def compare(one: list[int], other: list[int]) -> dict[str, Any]:
    pairs = len(one)
    return {
        "conversations": pairs,
        "same_score": round(sum(a == b for a, b in zip(one, other, strict=True)) / pairs, 3),
        "within_one": round(
            sum(abs(a - b) <= 1 for a, b in zip(one, other, strict=True)) / pairs, 3
        ),
        "weighted_kappa": weighted_kappa(one, other),
        "mean_first": round(sum(one) / pairs, 2),
        "mean_second": round(sum(other) / pairs, 2),
    }


def agreement(*, save: bool = True) -> dict[str, Any]:
    """The agreement between the two sheets, and of each with the judge; saved as
    `agreement.json` unless `save` is false."""
    about = json.loads((RATING / "sample.json").read_text(encoding="utf-8"))
    rows = {(row["case"], row["lang"]): row for row in _rows(about["run"])}
    judge = {
        entry["conversation"]: rows[(entry["case"], entry["lang"])]["judge"]["scores"]
        for entry in about["conversations"]
    }
    sheets = {rater: _sheet(rater) for rater in RATERS}
    both = sorted(set(sheets[RATERS[0]]) & set(sheets[RATERS[1]]))
    result: dict[str, Any] = {
        "run": about["run"],
        "rated_by_both": len(both),
        "between_the_two_people": {},
        "each_person_and_the_judge": {},
    }
    if both:
        for name in CRITERIA:
            result["between_the_two_people"][name] = compare(
                [sheets[RATERS[0]][n][name] for n in both],
                [sheets[RATERS[1]][n][name] for n in both],
            )
    for rater in RATERS:
        rated = sorted(sheets[rater])
        if not rated:
            continue
        result["each_person_and_the_judge"][rater] = {
            name: compare(
                [sheets[rater][n][name] for n in rated],
                [int(judge[n][JUDGE[name]]) for n in rated],
            )
            for name in CRITERIA
        }
    if save:
        (RATING / "agreement.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--run", help="the run to draw the sample from")
    parser.add_argument("--agreement", action="store_true")
    arguments = parser.parse_args()
    if arguments.agreement:
        print(json.dumps(agreement(), indent=2))
    elif arguments.run:
        write_sample(arguments.run)
    else:
        parser.error("give --run <name> or --agreement")


if __name__ == "__main__":
    main()
