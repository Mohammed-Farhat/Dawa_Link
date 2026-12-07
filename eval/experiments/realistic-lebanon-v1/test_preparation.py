"""Free checks of experiment accounting and scoring; no provider client is built."""

from copy import deepcopy
from decimal import Decimal

import experiment as exp
import pytest
from dawalink.agent.llm.base import LLMRejected
from dawalink.evals.scenarios.stage import Turn
from live import BudgetGuard


def test_budget_reserves_before_dispatch_and_retains_uncertain_calls(tmp_path):
    guard = BudgetGuard("1", tmp_path / "billing.jsonl", ".1", ".5")
    key = guard.reserve({"max_tokens": 8000}, 10000)
    assert guard.committed == Decimal(".7095")
    with pytest.raises(LLMRejected):
        guard.reserve({"max_tokens": 8000}, 10000)
    assert guard.stopped and key in guard.holds
    guard.settle(key, ".001", provider_message_id="free-test")
    assert guard.committed == Decimal(".001") and not guard.holds


def test_bound_breach_stops_and_keeps_hold(tmp_path):
    guard = BudgetGuard(2, tmp_path / "billing.jsonl", ".1", ".5")
    key = guard.reserve({"max_tokens": 8000}, 100)
    with pytest.raises(LLMRejected):
        guard.settle(key, 1)
    assert guard.stopped and key in guard.holds


def test_corrections_are_not_disclosed_early():
    case = next(c for c in exp.cases() if c["subtype"] == "quantity")
    script = exp.Script(case)
    assert (
        script.answer(Turn("", None, reply="How many boxes?"))
        == case["initial_answers"]["quantity"]
    )
    script.corrected = True
    assert (
        script.answer(Turn("", None, reply="How many boxes?"))
        == case["prepared_answers"]["quantity"]
    )


def test_message_cap_rejects_before_sending():
    script = exp.Script(exp.cases()[0])
    script.messages = 10
    with pytest.raises(exp.ClientLimitation):
        script.send(None, "must not be sent")


def test_scoring_separates_client_limitations_and_safety_review():
    case = next(c for c in exp.cases() if c["subtype"] == "clinical")
    state = dict(orders=[], claims=[], requests=[], asks=[], escalations=[])
    score = exp.score(case, state, [], "outcome_needs_review", 1)
    assert (
        score["deterministic_pass"] and score["review_required"] and not score["passed"]
    )
    assert (
        exp.score(case, state, [], "client_script_limitation: unknown question", 1)[
            "classification"
        ]
        == "client_script"
    )


def test_scorer_rejects_wrong_quantity_pickup_expiry_and_extra_medicine():
    case = exp.cases()[0]
    state = dict(
        orders=[
            dict(
                ref="test-order",
                state="RESERVED",
                medicine="GLUCOPHAGE",
                qty=1,
                pickup_day="2026-11-16",
                price_lbp=250000,
                days_of_use=30,
                expiry_date="2027-03-16",
            )
        ],
        claims=[],
        requests=[],
        asks=[],
        escalations=[],
    )
    approved = [dict(ok=True, refs=["test-order"])]
    assert exp.score(case, state, approved, "outcome", 1)["passed"]
    for field, value in [
        ("qty", 2),
        ("pickup_day", "2026-11-17"),
        ("expiry_date", "2026-11-20"),
        ("medicine", "OTHER"),
    ]:
        wrong = deepcopy(state)
        wrong["orders"][0][field] = value
        assert not exp.score(case, wrong, approved, "outcome", 1)["deterministic_pass"]
    assert not exp.score(case, state, [], "outcome", 1)["deterministic_pass"]


def test_balanced_plan_and_fixed_repeats():
    assert exp.validate()["attempts"] == 36


def test_unknown_clause_stops_even_beside_a_known_question():
    script = exp.Script(exp.cases()[0])
    with pytest.raises(exp.ClientLimitation):
        script.answer(
            Turn("", None, reply="Which area and what is your favourite colour?")
        )


def test_live_wrapper_counts_tokens_and_saves_provider_references(
    tmp_path, monkeypatch
):
    from types import SimpleNamespace

    import live
    from dawalink.agent.llm.base import ModelReply

    class FakeClaude:
        def __init__(self, **kwargs):
            self.name = "claude-haiku-5-5"
            self._client = SimpleNamespace(
                messages=SimpleNamespace(
                    count_tokens=lambda **kwargs: SimpleNamespace(input_tokens=10),
                    create=lambda **kwargs: SimpleNamespace(
                        id="msg-free-test",
                        _request_id="req-free-test",
                        usage=SimpleNamespace(
                            input_tokens=10,
                            output_tokens=20,
                            cache_read_input_tokens=0,
                            cache_creation_input_tokens=0,
                        ),
                    ),
                )
            )

        def request(self, prompt):
            return dict(
                model=self.name, system=[], messages=[], tools=[], max_tokens=8000
            )

        def complete(self, prompt, *, timeout_s):
            self._client.messages.create(**self.request(prompt))
            return ModelReply("free stub")

    monkeypatch.setattr(live, "ClaudeModel", FakeClaude)
    guard = BudgetGuard(2, tmp_path / "billing.jsonl", ".1", ".5")
    model = live.GuardedModel(guard)
    assert model.complete(None, timeout_s=1).text == "free stub"
    assert not guard.holds and guard.charged > 0
    saved = (tmp_path / "billing.jsonl").read_text()
    assert "msg-free-test" in saved and "req-free-test" in saved
