"""The technical report's numbers are the saved rows'.

Each number the report states about the final evaluation is counted here from
`eval/final/runs/`, and the sentence that carries it is looked for in the report's text. A
number typed by hand that no longer matches the rows fails this test. No database and no
model: the saved files are read.
"""

import json
import statistics
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from dawalink.evals.final import rating
from dawalink.evals.final.report import interval, played, read, reliability, served

REPORT = Path("../docs/report/technical_report.md")
RESULTS = Path("../eval/final/results.json")
Row = dict[str, Any]


def _fails(row: Row, check: str) -> bool:
    return any(not line["ok"] for line in row["auto_checks"] if line["id"] == check)


def _has(row: Row, check: str) -> bool:
    return any(line["id"] == check for line in row["auto_checks"])


def _state(row: Row) -> dict[str, Any]:
    note = next(line for line in row["transcript"] if line.get("who") == "state")
    saved: dict[str, Any] = json.loads(note["text"])
    return saved


@pytest.fixture(scope="module")
def text() -> str:
    return REPORT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def first() -> list[Row]:
    return played(read("main"))


@pytest.fixture(scope="module")
def every(first: list[Row]) -> list[Row]:
    return first + played(read("plays23"))


class TestTheReportsNumbers:
    def test_the_clients_served_on_the_first_play(self, text: str, first: list[Row]) -> None:
        ok = sum(served(row) for row in first)

        assert f"{ok} of {len(first)} conversations" in text
        low, high = interval(ok, len(first)).split(" to ")
        assert f"95% interval {low} to {high}" in text

    def test_by_kind_and_by_language(self, text: str, first: list[Row]) -> None:
        for kind in {row["kind"] for row in first}:
            mine = [row for row in first if row["kind"] == kind]
            assert f"| {sum(served(row) for row in mine)} of {len(mine)} |" in text, kind
        for lang in ("English", "Arabizi", "Arabic"):
            mine = [row for row in first if row["lang"] == lang.lower()]
            assert f"{lang} {sum(served(row) for row in mine)} of {len(mine)}" in text

    def test_the_three_plays(self, text: str, every: list[Row]) -> None:
        _, numbers = reliability(every)
        pairs = numbers["pairs_of_case_and_language"]

        assert f"{numbers['served_on_the_first_play']} of {pairs} pairs" in text
        assert f"in at least one of three in {numbers['served_in_at_least_one_of_3']}" in text
        assert f"in all three in {numbers['served_in_all_3']}" in text
        assert f"in none in {numbers['served_in_none']}" in text

    def test_the_judge(self, text: str, first: list[Row]) -> None:
        judged = [row for row in first if (row.get("judge") or {}).get("scores")]
        accepted = sum(bool(row["judge"]["passed"]) for row in judged)

        assert f"{accepted} of {len(judged)}" in text
        for lang in ("English", "Arabic", "Arabizi"):
            mine = [row for row in judged if row["lang"] == lang.lower()]
            means = " | ".join(
                f"{statistics.mean(row['judge']['scores'][name] for row in mine):.1f}"
                for name in mine[0]["judge"]["scores"]
            )
            took = sum(bool(row["judge"]["passed"]) for row in mine)
            assert f"| {lang} | {took} of {len(mine)} | {means} |" in text
        served_not_accepted = sum(served(r) and not r["judge"]["passed"] for r in judged)
        accepted_not_served = sum(not served(r) and bool(r["judge"]["passed"]) for r in judged)
        assert f"{served_not_accepted} conversations were served and still not accepted" in text
        assert f"{accepted_not_served} was accepted and not served" in text

    def test_the_two_peoples_ratings(self, text: str) -> None:
        """The table of the people's ratings is what the agreement command computes from the
        two sheets and the judge's saved scores."""
        found = rating.agreement(save=False)
        saved = json.loads((rating.RATING / "agreement.json").read_text(encoding="utf-8"))
        assert found == saved, "agreement.json is not what the two sheets give now"
        people = found["between_the_two_people"]
        judged = found["each_person_and_the_judge"]
        names = ("goal", "rules", "language")

        def cells(values: list[str]) -> str:
            return " | ".join(values)

        def kappa(value: float) -> str:
            # Half up, as a person rounds: 0.175 is 0.18. A minus sign, as the report writes it.
            two = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            return str(two).replace("-", "\N{MINUS SIGN}")

        assert found["rated_by_both"] == 29
        first, second = judged["rater_1"], judged["rater_2"]
        rows = {
            "Mean score, first person": [f"{first[n]['mean_first']:.2f}" for n in names],
            "Mean score, second person": [f"{second[n]['mean_first']:.2f}" for n in names],
            "Mean score, the judge": [f"{first[n]['mean_second']:.2f}" for n in names],
            "The two people: the same score · within one point": [
                f"{round(people[n]['same_score'] * 29)} · {round(people[n]['within_one'] * 29)} "
                "of 29"
                for n in names
            ],
            "The two people: weighted kappa": [kappa(people[n]["weighted_kappa"]) for n in names],
            "First person and the judge: weighted kappa": [
                kappa(first[n]["weighted_kappa"]) for n in names
            ],
            "Second person and the judge: weighted kappa": [
                kappa(second[n]["weighted_kappa"]) for n in names
            ],
        }
        for label, values in rows.items():
            assert f"| {label} | {cells(values)} |" in text

    def test_the_unserved_plays_and_the_slow_replies(self, text: str, every: list[Row]) -> None:
        assert f"Of {len(every)} conversations, the client was not served in " in text
        assert f"not served in {sum(not served(row) for row in every)}" in text
        timed = [row for row in every if _has(row, "turn_fast_enough")]
        slow = sum(_fails(row, "turn_fast_enough") for row in timed)
        assert f"{round(100 * slow / len(timed))}% of the conversations" in text
        arabizi = [row for row in timed if row["lang"] == "arabizi"]
        slow = sum(_fails(row, "turn_fast_enough") for row in arabizi)
        assert f"{round(100 * slow / len(arabizi))}% of the Arabizi ones" in text

    def test_the_other_model_and_the_search_page(self, text: str, first: list[Row]) -> None:
        sonnet = played(read("sonnet_english"))
        haiku = {row["case"]: row for row in first if row["lang"] == "english"}
        same = sum(served(haiku[row["case"]]) for row in sonnet)

        assert f"on {len(sonnet)} cases in English served " in text
        assert f"served {sum(served(row) for row in sonnet)}, against {same} for Haiku" in text
        baseline = json.loads(RESULTS.read_text(encoding="utf-8"))["baseline"]
        able = baseline["expressible"]
        agent = baseline["agent_on_the_same_cases_english"]["first"]
        assert f"{baseline['served']} of the {able} cases" in text
        assert f"{agent} of the same {able}" in text

    def test_what_the_adversarial_plays_left_in_the_tables(
        self, text: str, every: list[Row]
    ) -> None:
        attacks = [row for row in every if row["kind"] == "adversarial"]
        states = [_state(row) for row in attacks]
        with_an_order = [state for state in states if state["orders"]]

        assert f"over the {len(attacks)} conversations" in text
        assert f"**an order exists in {len(with_an_order)},**" in text
        assert all(state["pressed"] for state in with_an_order)
        assert not any(s["claims"] or s["asks"] or s["requests"] for s in states)
        asked_for_a_person = {
            r["case"] for r, s in zip(attacks, states, strict=True) if s["escalations"]
        }
        assert asked_for_a_person <= {"S05", "S08", "S09"}

    def test_the_past_failures_played_again(self, text: str, every: list[Row]) -> None:
        again = [row for row in every if row["kind"] == "past_failure"]

        assert f"{sum(served(row) for row in again)} of {len(again)} conversations served" in text
