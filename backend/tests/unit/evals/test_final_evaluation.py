"""The final evaluation's dataset and its played client (decision log BLD-D62). No database
and no model: what a play does with a real model is the evaluation itself."""

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from dawalink.agent.llm.base import ModelReply, Prompt, ToolCall, Usage
from dawalink.evals.final.cases import CASES
from dawalink.evals.final.play import EXPECTED, F_DAYS, F_PICKUP, F_WHERE, facts_of, manner_of
from dawalink.evals.final.run import BUDGET_USD, as_scenario
from dawalink.evals.scenarios.client_model import Brief, Line, next_message, prompt_for
from dawalink.evals.scenarios.scenario import KINDS
from dawalink.ops.seed_demo import DEMO_CLIENTS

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

    def test_the_budget_is_the_owners(self) -> None:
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
