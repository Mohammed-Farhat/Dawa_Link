"""The real-world run's own pieces that need no database: what counts as a leak to the
model, the raters' agreement, the report's numbers and the confirmation link."""

from typing import Any

import pytest

from dawalink.evals.realworld import leaks, rate, report
from dawalink.evals.realworld.inbox import _LINK
from dawalink.evals.scenarios.judge import CRITERIA


class TestLeaks:
    def test_a_phone_is_found_however_it_is_written(self) -> None:
        pattern = leaks.digits("03 418 276")

        for written in ("03 418 276", "03418276", "+961 3 418 276", "3-418-276"):
            assert pattern.search(f"call {written} now"), written
        assert not pattern.search("order 1034182760")

    def test_a_point_is_found_to_three_decimals(self) -> None:
        pattern = leaks.coordinate(33.8961, 35.4834)

        assert pattern.search('{"lat": 33.8961, "lon": 35.4834}')
        assert pattern.search("35.483, 33.896")
        assert not pattern.search("33.89, 35.48")  # two decimals: a district, not a home

    def test_a_name_is_a_whole_word_and_a_key_is_not_a_name(self) -> None:
        assert leaks.name("Rima").search("Hello Rima,")
        assert not leaks.name("Rima").search("client rima")  # the run's own key
        assert not leaks.word("Zein").search("Zeinab")

    def test_find_counts_prompts_never_values(self) -> None:
        found = leaks.find(
            ["Hello Rima", "nothing", "Rima again"],
            [leaks.Secret("client name", "rima", leaks.name("Rima"))],
        )

        assert found == [leaks.Leak("client name", "rima", 2)]


class TestAgreement:
    def test_full_agreement_is_one(self) -> None:
        assert rate.alpha_interval([[1, 1], [3, 3], [5, 5]]) == 1.0

    def test_raters_who_swap_their_scores_disagree_below_chance(self) -> None:
        # Observed disagreement 1, expected 2/3: alpha = 1 - 1.5.
        assert rate.alpha_interval([[1, 2], [2, 1]]) == -0.5

    def test_one_rating_alone_says_nothing(self) -> None:
        assert rate.alpha_interval([[4]]) is None

    def test_people_against_the_judge(self) -> None:
        a = {("1", "j"): dict.fromkeys(CRITERIA, 4)}
        b = {("1", "j"): dict.fromkeys(CRITERIA, 5)}
        judge = {("1", "j"): dict.fromkeys(CRITERIA, 3)}

        result = rate.agreement([a, b], judge)

        goal = result["criteria"]["goal"]
        assert (goal["within_one_point"], goal["all_same"]) == (1.0, 0.0)
        assert goal["people_vs_judge_mean_abs_diff"] == 1.5


def _row(id: str, day: int, passed: bool, **more: Any) -> dict[str, Any]:
    check = {"id": "c", "ok": passed, "level": "end_to_end", "family": "task_success"}
    return {
        "id": id,
        "day": day,
        "kind": "normal",
        "lang": "english",
        "title": id,
        "expected": "",
        "error": None,
        "passed": passed,
        "checks": [check],
        "auto_checks": [],
        "agent_turns": 1,
        "model_calls": 2,
        "tool_calls": 3,
        "tool_errors": 0,
        "tools_used": ["find_options"],
        "turn_seconds": [4.0],
        "transcript": [{"who": "client", "text": "hi"}, {"who": "agent", "text": "hello"}],
    } | more


class TestReport:
    def test_pass_at_k_and_pass_all_k_across_days(self) -> None:
        rows = [_row("a", 1, True), _row("a", 2, False), _row("b", 1, True), _row("b", 2, True)]
        days = [{"rep": 1, "onboarding": {"checks": []}}, {"rep": 2, "onboarding": {"checks": []}}]

        summary = report.summary(rows, days, {})

        assert summary["k"] == 2
        assert summary["pass_at_k"]["ok"] == 2  # both passed at least once
        assert summary["pass_all_k"]["ok"] == 1  # only b passed every day
        assert summary["reliability"]["a"]["variance"] == 0.25
        assert summary["task_success_rate"] == {"ok": 3, "of": 4, "share": 0.75}

    def test_the_rating_sheet_has_one_row_per_conversation(self) -> None:
        sheet = report.rating_sheet([_row("a", 1, True), _row("b", 1, True, agent_turns=0)])

        lines = sheet.strip().splitlines()
        assert lines[0].endswith("path_1to5,notes")
        assert sum(1 for line in lines if line.startswith("1,a,")) == 1
        assert not any(line.startswith("1,b,") for line in lines)  # no AI, nothing to rate


@pytest.mark.parametrize(
    ("body", "kind"),
    [
        ("open http://localhost:5173/verify-email?token=abc_DEF-123456 now", "verify-email"),
        ("https://x.cloudfront.net/reset-password?token=abcdefghij", "reset-password"),
    ],
)
def test_the_link_of_an_email_is_read(body: str, kind: str) -> None:
    found = _LINK.search(body)

    assert found is not None
    assert found.group(1) == kind
