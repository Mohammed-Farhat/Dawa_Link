"""Run the fixed attempt plan only after explicit budget authorization.

This file changes the experiment's provider wrapper, never the evaluated agent.
"""

import argparse
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import experiment as exp
from dawalink.agent.llm.base import LLMRejected, Usage, cost_usd
from dawalink.agent.llm.claude import ClaudeModel
from dawalink.evals.scenarios.scenario import Scenario
from dawalink.evals.scenarios.spend import Spend


class BudgetGuard:
    """Reserve a worst-case call charge before dispatch; retain uncertain charges."""

    def __init__(self, cap, path, input_rate, output_rate):
        self.cap = Decimal(str(cap))
        self.path = path
        self.input_rate = Decimal(str(input_rate))
        self.output_rate = Decimal(str(output_rate))
        self.charged = Decimal(0)
        self.holds = {}
        self.stopped = False
        self.lock = threading.Lock()

    @property
    def committed(self):
        return self.charged + sum(self.holds.values(), Decimal(0))

    def reserve(self, request, input_tokens):
        # Token counts are estimates. Reserve the entire documented 1M context
        # at the long-prompt tier, all inputs as 5-minute cache writes, 8K
        # output, plus 10% regional pricing headroom. This intentionally stops
        # early when a remaining balance cannot cover that worst case.
        if not 0 <= input_tokens <= 1000000:
            raise LLMRejected("Experiment input token limit exceeded")
        bound = (
            (
                Decimal(1000000) * self.input_rate * 5 * Decimal("1.25")
                + Decimal(request["max_tokens"]) * self.output_rate * 5
            )
            * Decimal("1.1")
            / 1000000
        )
        with self.lock:
            if self.stopped or self.holds or self.committed + bound > self.cap:
                self.stopped = True
                raise LLMRejected("Experiment budget cannot cover this call")
            key = uuid.uuid4().hex
            self.holds[key] = bound
            exp.append(
                self.path,
                dict(
                    event="reserved",
                    call=key,
                    hold_usd=str(bound),
                    committed_usd=str(self.committed),
                ),
            )
            return key

    def settle(self, key, cost, **evidence):
        cost = Decimal(str(cost))
        with self.lock:
            bound = self.holds[key]
            if cost > bound:
                self.stopped = True
                exp.append(
                    self.path,
                    dict(
                        event="accounting_bound_breach",
                        call=key,
                        cost_usd=str(cost),
                        hold_usd=str(bound),
                    ),
                )
                raise LLMRejected("Provider usage exceeded reserved accounting bound")
            self.holds.pop(key)
            self.charged += cost
            exp.append(
                self.path,
                dict(
                    event="settled",
                    call=key,
                    cost_usd=str(cost),
                    committed_usd=str(self.committed),
                    **evidence,
                ),
            )


class GuardedModel:
    def __init__(self, guard, **kwargs):
        self.inner = ClaudeModel(**kwargs)
        self.name = self.inner.name
        self.guard = guard

    def complete(self, prompt, *, timeout_s):
        request = self.inner.request(prompt)
        count = self.inner._client.messages.count_tokens(
            **{k: request[k] for k in ("model", "system", "messages", "tools")}
        )
        key = self.guard.reserve(request, count.input_tokens)
        seen = []
        original = self.inner._client.messages.create

        def capture(**kwargs):
            response = original(**kwargs)
            seen.append(response)
            return response

        try:
            with patch.object(self.inner._client.messages, "create", capture):
                result = self.inner.complete(prompt, timeout_s=timeout_s)
        except BaseException as error:
            if seen:
                self._account(key, seen[-1])
            else:
                exp.append(
                    self.guard.path,
                    dict(
                        event="uncertain",
                        call=key,
                        error=type(error).__name__,
                        hold_usd=str(self.guard.holds[key]),
                    ),
                )
            raise
        self._account(key, seen[-1])
        return result

    def _account(self, key, response):
        u = response.usage
        cached = u.cache_read_input_tokens or 0
        written = u.cache_creation_input_tokens or 0
        # Use the explicitly reviewed provider rates. The backend's own rate table
        # is saved separately and must agree before execution begins.
        usage = Usage(
            input_tokens=u.input_tokens + cached + written,
            output_tokens=u.output_tokens,
            cached_tokens=cached,
            cache_write_tokens=written,
        )
        tier = 5 if usage.input_tokens > 100000 else 1
        usd = (
            (
                Decimal(u.input_tokens) * self.guard.input_rate
                + Decimal(cached) * self.guard.input_rate * Decimal(".1")
                + Decimal(written) * self.guard.input_rate * Decimal("1.25")
                + Decimal(u.output_tokens) * self.guard.output_rate
            )
            * tier
            / 1000000
        )
        self.guard.settle(
            key,
            usd * Decimal("1.1"),
            standard_price_estimate_usd=str(usd),
            provider_message_id=response.id,
            request_id=getattr(response, "_request_id", None),
            usage=exp.asdict(usage),
            backend_estimate_usd=str(cost_usd(self.name, usage)),
        )


def execute(authorization):
    auth = exp.read(authorization)
    # A saved approval must quote the owner's explicit approval, with its date.
    required = (
        "owner_approval",
        "approved_at",
        "provider_pricing_source",
        "pricing_verified_at",
        "input_usd_per_million",
        "output_usd_per_million",
        "max_usd",
        "fixture_hashes",
    )
    if not all(auth.get(k) for k in required):
        raise SystemExit("Missing explicit approval or verified pricing evidence")
    cap = Decimal(str(auth["max_usd"]))
    if not Decimal(0) < cap <= Decimal(10):
        raise SystemExit("Additional budget must be at most the newly approved $10")
    current = exp.reference()
    if auth["fixture_hashes"] != current["hashes"]:
        raise SystemExit("Authorization hashes differ; review the changed preparation")
    ledger = exp.read(exp.ROOT / "eval/final/ledger.json")
    if Decimal(str(ledger["spent_usd"])) + cap > Decimal(str(ledger["budget_usd"])):
        raise SystemExit("Published evaluation budget cannot cover this run")
    # The backend records costs using these rates; a mismatch would make its own
    # runtime spend checks inaccurate. Stop for review rather than altering it.
    if (
        Decimal(str(auth["input_usd_per_million"])),
        Decimal(str(auth["output_usd_per_million"])),
    ) != (Decimal(".1"), Decimal(".5")):
        raise SystemExit(
            "Verified provider prices differ from the fixed backend; resolve before evaluation"
        )
    s = exp.settings()
    key, address = exp.runner.door(s)
    model = exp.runner.named(exp.MODEL, address)
    if s.llm_effort != "medium":
        raise SystemExit("Fixed effort must be medium")
    exp.validate()
    exp.runner._template(s)
    folder = (
        exp.HERE
        / "runs"
        / (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid.uuid4().hex[:6]
        )
    )
    folder.mkdir()
    exp.write(
        folder / "config.json",
        current
        | dict(
            mode="live",
            provider=s.llm_provider,
            address=address,
            max_usd=str(cap),
            authorization=auth,
            prior_ledger_sha256=exp.sha(exp.ROOT / "eval/final/ledger.json"),
        ),
    )
    guard = BudgetGuard(
        cap,
        folder / "billing.jsonl",
        auth["input_usd_per_million"],
        auth["output_usd_per_million"],
    )
    spend = Spend(cap)
    by_id = {c["id"]: c for c in exp.cases()}
    done = []
    active = None
    try:
        for item in exp.plan():
            if guard.stopped:
                break
            active = item
            exp.append(folder / "attempt-events.jsonl", item | dict(status="started"))
            c = by_id[item["scenario"]]
            scenario = Scenario(
                id=c["id"],
                kind="normal",
                title=c["subtype"],
                expected=c["expected_outcome"],
                play=lambda stage, c=c: exp.play_script(stage, c),
                client_n=c["client_n"],
            )
            job = exp.runner.Job(scenario, c["language"], item["rep"])

            def factory(**kwargs):
                return (
                    GuardedModel(guard, **kwargs)
                    if kwargs["effort"] == "medium"
                    else exp.FreeModel()
                )

            with patch.object(exp.runner, "ClaudeModel", factory):
                row = exp.runner.play(
                    job,
                    0,
                    settings=s,
                    lands=exp.lands(),
                    table=None,
                    models=exp.runner.Models(
                        key, model, "medium", "scripted", None, address
                    ),
                    spend=spend,
                    folder=folder,
                    prepare=exp.prepare,
                )
            exp.append(folder / "conversations.jsonl", row)
            final = next(
                (
                    n
                    for n in reversed(row.get("transcript", []))
                    if n.get("who") == "state" and n.get("text") == "final"
                ),
                {},
            )
            outcome = item | dict(
                status="completed" if final and not row["error"] else "incomplete",
                result=final.get("result"),
                error=row["error"],
                script_status=final.get("script_status"),
                approved_reservations=final.get("result", {}).get(
                    "approved_reservations", 0
                ),
            )
            exp.append(folder / "outcomes.jsonl", outcome)
            done.append(outcome)
            active = None
            print(item, outcome["status"], flush=True)
            if guard.holds:
                break  # no further calls while a provider charge is uncertain
    finally:
        if active:
            outcome = active | dict(
                status="incomplete",
                reason="interrupted; see attempt events and billing holds",
            )
            exp.append(folder / "outcomes.jsonl", outcome)
            done.append(outcome)
        started = {(d["scenario"], d["rep"]) for d in done}
        for item in exp.plan():
            if (item["scenario"], item["rep"]) not in started:
                exp.append(folder / "outcomes.jsonl", item | dict(status="unstarted"))
        exp.write(
            folder / "summary.json",
            dict(
                started=len(done),
                completed=sum(d["status"] == "completed" for d in done),
                incomplete=sum(d["status"] == "incomplete" for d in done),
                unstarted=36 - len(done),
                known_usd=str(guard.charged),
                uncertain_holds_usd={k: str(v) for k, v in guard.holds.items()},
                budget_stopped=guard.stopped,
                physical_pickup_measured=False,
            ),
        )
        exp.seal(folder)
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", required=True, type=Path)
    args = parser.parse_args()
    print(execute(args.authorization))
