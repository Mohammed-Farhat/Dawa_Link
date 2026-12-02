"""The final evaluation's dataset and its played client. No database and no model: what a
play does with a real model is the evaluation itself."""

import json
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from dawalink.agent.llm.base import ModelReply, Prompt, ToolCall, Usage, has_price
from dawalink.config import ConfigError
from dawalink.evals.final.cases import CASES
from dawalink.evals.final.play import EXPECTED, F_DAYS, F_PICKUP, F_WHERE, facts_of, manner_of
from dawalink.evals.final.run import (
    BUDGET_USD,
    LEDGER,
    RUNS,
    _write_ledger,
    as_scenario,
    spent_so_far,
    whole_run,
)
from dawalink.evals.scenarios.client_model import Brief, Line, next_message, prompt_for
from dawalink.evals.scenarios.run import door, named
from dawalink.evals.scenarios.scenario import KINDS
from dawalink.ops.seed_demo import DEMO_CLIENTS
from tests.conftest import make_settings

MONDAY = date(2026, 11, 16)
DATASET = Path("../eval/final/dataset/cases.jsonl")


class Plays:
    """A playing model that returns one prepared tool call."""

    name = "plays"

    def __init__(self, tool: str, **arguments: Any) -> None:
        self.call = ToolCall("c1", tool, arguments)
        self.seen: list[Prompt] = []

    def complete(self, prompt: Prompt, *, timeout_s: float) -> ModelReply:
        self.seen.append(prompt)
        return ModelReply(text="", tool_calls=(self.call,), usage=Usage())


class TestTheCases:
    def test_every_kind_of_the_chapter_is_there_and_every_id_is_one_case(self) -> None:
        ids = [case.id for case in CASES]

        assert len(set(ids)) == len(ids)
        assert {case.kind for case in CASES} == set(KINDS)
        assert Counter(case.kind for case in CASES)["normal"] >= 25

    def test_every_case_is_a_demo_client_with_a_known_outcome(self) -> None:
        for case in CASES:
            assert 1 <= case.client <= len(DEMO_CLIENTS), case.id
            assert case.outcome in EXPECTED, case.id
            assert case.max_messages >= 3, case.id
            # A place to look in or to be at is named; nothing else follows the colon.
            kind, _, names = case.where.partition(":")
            assert kind in ("near", "anywhere", "unsaid", "in", "at"), case.id
            assert bool(names) == (kind in ("in", "at")), case.id

    def test_the_clients_come_from_every_district(self) -> None:
        districts = {DEMO_CLIENTS[case.client - 1].district for case in CASES}

        assert districts == {client.district for client in DEMO_CLIENTS}

    def test_the_first_four_facts_are_always_the_same_four(self) -> None:
        """The rubric asks 'was the days fact stated?' by its number."""
        for case in CASES:
            facts = facts_of(case, MONDAY)
            assert len(facts) >= 4, case.id
            assert "days" in facts[F_DAYS - 1], case.id
            assert "pick it up" in facts[F_PICKUP - 1], case.id
            assert facts[F_WHERE - 1].startswith(("You want", "Anywhere", "You are", "You have")), (
                case.id
            )
            assert manner_of(case)

    def test_a_case_becomes_a_scenario_of_the_shared_runner(self) -> None:
        for case in CASES:
            scenario = as_scenario(case)
            assert scenario.kind == case.kind
            assert scenario.client_n == case.client
            assert scenario.client_taps == case.presses
            assert scenario.expected

    def test_the_dataset_file_is_the_one_the_cases_give(self) -> None:
        """`eval/final/dataset/cases.jsonl` is written by a command, never by hand."""
        rows = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines()]

        assert [row["id"] for row in rows] == [case.id for case in CASES]
        for row, case in zip(rows, CASES, strict=True):
            assert row["kind"] == case.kind
            assert row["outcome"] == case.outcome
            assert row["the_played_client"]["manner"] == manner_of(case)
            assert row["answer_key"]["medicines"] is not None

    def test_the_budget_is_twenty_dollars(self) -> None:
        assert BUDGET_USD == 20


class TestThePlayedClientWhoPressesButtons:
    brief = Brief(("You need Concor 5 mg, one box.", "You will take it for 30 days."))

    def test_the_facts_are_numbered_so_that_a_message_can_say_which_it_states(self) -> None:
        said = next_message(
            Plays("write_message", text="baddi concor 5", facts=[1, 7, "x"]),
            self.brief,
            "arabizi",
            [],
        )

        assert "1. You need Concor 5 mg" in self.brief.text("english")
        # Only the numbers of facts there are.
        assert (said.text, said.stated, said.tap) == ("baddi concor 5", (1,), None)

    def test_without_the_right_to_press_there_is_no_button_tool(self) -> None:
        plays = Plays("press_button", card=1)

        said = next_message(plays, self.brief, "english", [Line("assistant", "Here.", ("x",))])

        assert [tool.name for tool in plays.seen[0].tools] == ["write_message", "leave"]
        # A press it was never offered is not a press: the client has left.
        assert (said.tap, said.left) == (None, True)

    def test_with_it_the_client_names_the_card_by_its_number(self) -> None:
        plays = Plays("press_button", card=2)
        lines = [
            Line("assistant", "Two options.", ("number 1: reserve | A", "number 2: reserve | B"))
        ]

        said = next_message(plays, self.brief, "english", lines, can_tap=True)

        prompt = plays.seen[0]
        assert "press_button" in [tool.name for tool in prompt.tools]
        assert "[card: number 2: reserve | B]" in prompt.messages[0].text  # type: ignore[union-attr]
        assert (said.tap, said.left, said.text) == (2, False, "")
        assert "press_button" not in [
            tool.name for tool in prompt_for(self.brief, "english", lines).tools
        ]


class TestARerunWithTheReadersOwnKey:
    """A reader reruns the evaluation with an Anthropic key or an OpenRouter one."""

    def settings(self, tmp_path: Path, **overrides: str) -> Any:
        return make_settings("postgresql+psycopg://u@h/d", tmp_path, app_env="local", **overrides)

    def test_anthropics_key_is_used_at_anthropics_own_address(self, tmp_path: Path) -> None:
        settings = self.settings(tmp_path, llm_provider="anthropic", anthropic_api_key="sk-test")

        assert door(settings) == ("sk-test", None)

    def test_openrouter_is_chosen_by_the_provider_setting(self, tmp_path: Path) -> None:
        settings = self.settings(
            tmp_path,
            llm_provider="openrouter",
            openrouter_api_key="sk-or-test",
            anthropic_api_key="sk-test",
        )

        key, address = door(settings)

        assert key == "sk-or-test"
        assert address == settings.openrouter_url

    def test_a_missing_key_is_said_by_its_name(self, tmp_path: Path) -> None:
        with pytest.raises(ConfigError, match="OPENROUTER_API_KEY"):
            door(self.settings(tmp_path, llm_provider="openrouter"))
        with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY"):
            door(self.settings(tmp_path, llm_provider="none"))

    def test_a_models_name_is_written_as_the_door_wants_it(self) -> None:
        openrouter = "https://openrouter.ai/api"

        assert named("claude-haiku-5-5", None) == "claude-haiku-5-5"
        assert named("claude-haiku-5-5", openrouter) == "anthropic/claude-haiku-5.5"
        assert named("claude-sonnet-5-5", openrouter) == "anthropic/claude-sonnet-5.5"
        assert named("anthropic/claude-haiku-5.5", openrouter) == "anthropic/claude-haiku-5.5"
        # Whatever it is written as, it is priced as the model it is.
        assert has_price(named("claude-haiku-5-5", openrouter))

    def test_a_readers_own_ledger_is_kept_apart_from_ours(self, tmp_path: Path) -> None:
        """A reader who runs the whole evaluation again is not refused because of what the
        team spent, and adds nothing to the team's ledger."""
        ours = spent_so_far()
        theirs = tmp_path / "my_ledger.json"

        assert spent_so_far(theirs) == 0
        _write_ledger({"run": "my_rerun", "usd": 1.25}, theirs)
        _write_ledger({"run": "my_rerun", "usd": 0.5}, theirs)

        assert spent_so_far(theirs) == Decimal("1.75")
        assert json.loads(theirs.read_text(encoding="utf-8"))["spent_usd"] == 1.75
        assert spent_so_far() == ours


class TestWhatARunCost:
    def test_a_first_start_states_its_own_cost(self) -> None:
        assert whole_run(None, 1.25, {"agent": 1.0, "client": 0.25}) == {
            "usd": 1.25,
            "usd_by_part": {"agent": 1.0, "client": 0.25},
            "starts": 1,
        }

    def test_a_resumed_run_states_every_start_and_not_the_last_alone(self) -> None:
        first = whole_run(
            None, 6.099256, {"agent": 1.261054, "client": 0.262089, "judge": 4.576113}
        )
        both = whole_run(first, 0.20344, {"agent": 0.037744, "client": 0.009806, "judge": 0.15589})

        assert both == {
            "usd": 6.302696,
            "usd_by_part": {"agent": 1.298798, "client": 0.271895, "judge": 4.732003},
            "starts": 2,
        }

    def test_a_run_file_written_before_starts_were_counted_is_one_start(self) -> None:
        assert whole_run({"usd": 1.0, "usd_by_part": {"agent": 1.0}}, 0.5, {"agent": 0.5}) == {
            "usd": 1.5,
            "usd_by_part": {"agent": 1.5},
            "starts": 2,
        }

    def test_every_saved_run_states_what_the_ledger_adds_up_for_it(self) -> None:
        """A run's own file and the ledger's lines for it must tell the same cost."""
        lines = json.loads(LEDGER.read_text(encoding="utf-8"))["runs"]
        for name in sorted({line["run"] for line in lines}):
            about = json.loads((RUNS / name / "run.json").read_text(encoding="utf-8"))
            mine = [line for line in lines if line["run"] == name]
            total = sum(Decimal(str(line["usd"])) for line in mine)

            assert Decimal(str(about["usd"])) == total, name
            assert about.get("starts", 1) == len(mine), name
