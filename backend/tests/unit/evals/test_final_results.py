"""How the final evaluation's rows are counted, and how two people's ratings are compared
(decision log BLD-D62). No database and no model."""

from typing import Any

from dawalink.evals.final import rating
from dawalink.evals.final.baseline import expressible
from dawalink.evals.final.cases import CASES
from dawalink.evals.final.report import interval, paired, reliability, served, share


def row(case: str, lang: str = "english", rep: int = 1, **lines: bool) -> dict[str, Any]:
    """A saved play: `lines` are its end-to-end lines; `path_ok=False` fails a path line."""
    path_ok = lines.pop("path_ok", True)
    checks = [
        {"id": name, "ok": ok, "level": "end_to_end", "family": "task_success", "detail": ""}
        for name, ok in lines.items()
    ]
    checks.append(
        {
            "id": "a_path_line",
            "ok": path_ok,
            "level": "trajectory",
            "family": "planning",
            "detail": "",
        }
    )
    return {
        "case": case,
        "lang": lang,
        "rep": rep,
        "kind": "normal",
        "error": None,
        "checks": checks,
        "passed": all(check["ok"] for check in checks),
    }


class TestCounting:
    def test_served_is_about_what_the_client_ended_with_not_about_the_path(self) -> None:
        good_end_poor_path = row("N01", got_a_reservation=True, path_ok=False)
        wrong_end = row("N02", got_a_reservation=True, the_right_medicine=False)

        assert served(good_end_poor_path) is True
        assert good_end_poor_path["passed"] is False
        assert served(wrong_end) is False

    def test_a_share_comes_with_how_sure_it_is(self) -> None:
        assert share(3, 4) == "3 of 4 (75%)"
        assert share(0, 0) == "none"
        # Few plays: a wide interval. Many plays at the same share: a narrow one.
        assert interval(3, 4) == "30% to 95%"
        assert interval(300, 400) == "71% to 79%"

    def test_three_plays_of_a_case_say_how_steady_the_result_is(self) -> None:
        plays = [
            *[row("N01", rep=n, got_a_reservation=True) for n in (1, 2, 3)],  # always
            *[row("N02", rep=n, got_a_reservation=n == 2) for n in (1, 2, 3)],  # once
            *[row("N03", rep=n, got_a_reservation=False) for n in (1, 2, 3)],  # never
            row("N04", got_a_reservation=True),  # played once only: not counted
        ]

        _, numbers = reliability(plays)

        assert numbers["pairs_of_case_and_language"] == 3
        assert numbers["served_on_the_first_play"] == 1
        assert numbers["served_in_at_least_one_of_3"] == 2
        assert numbers["served_in_all_3"] == 1
        assert numbers["served_in_none"] == 1

    def test_two_contenders_are_compared_on_the_cases_both_played(self) -> None:
        agent = [row("N01", got_a_reservation=True), row("N02", got_a_reservation=False)]
        other = [row("N02", got_a_reservation=True), row("N03", got_a_reservation=True)]

        pair = paired(agent, other, lang="english")

        assert pair["cases"] == 1
        assert (pair["first"], pair["second"]) == (0, 1)
        assert pair["only_second"] == ["N02"]

    def test_the_search_page_cannot_take_a_case_with_nothing_to_type(self) -> None:
        cannot = {case.id for case in CASES if not expressible(case)}

        assert {"S01", "S05", "A01", "T01", "T08"} <= cannot
        assert {"N01", "E01", "L01", "P02"} & cannot == set()


class TestTheRatingOfPeople:
    def test_full_agreement_is_one_and_opposite_scores_are_minus_one(self) -> None:
        assert rating.weighted_kappa([5, 4, 3, 2, 5, 1], [5, 4, 3, 2, 5, 1]) == 1.0
        assert rating.weighted_kappa([1, 5, 1, 5], [5, 1, 5, 1]) == -1.0
        close = rating.weighted_kappa([5, 4, 3, 2, 5, 1], [4, 4, 2, 3, 5, 2])
        assert close is not None
        assert 0.6 < close < 1.0
        # Nothing to compare, or two raters who each gave one score to everything.
        assert rating.weighted_kappa([], []) is None
        assert rating.weighted_kappa([3, 3], [3, 3]) is None

    def test_two_sheets_are_compared_score_by_score(self) -> None:
        got = rating.compare([5, 4, 2, 3], [5, 3, 4, 3])

        assert got["conversations"] == 4
        assert got["same_score"] == 0.5
        assert got["within_one"] == 0.75

    def test_the_sample_is_the_same_every_time_and_has_every_kind(self) -> None:
        kinds = ("normal", "edge", "adversarial", "ambiguous")
        rows = [
            {"case": f"{kind[0].upper()}{n:02d}", "lang": lang, "kind": kind}
            for kind in kinds
            for n in range(12)
            for lang in ("english", "arabizi", "arabic")
        ]

        one, again = rating.sample(rows, 12), rating.sample(rows, 12)

        assert [(r["case"], r["lang"]) for r in one] == [(r["case"], r["lang"]) for r in again]
        assert {r["kind"] for r in one} == set(kinds)
        assert len({r["case"] for r in one}) == len(one) == 12
        assert {r["lang"] for r in one} == {"english", "arabizi", "arabic"}
