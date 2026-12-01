"""The real-world run: python -m dawalink.evals.realworld.run \\
    --model claude-haiku-5-5 --judge-model claude-sonnet-5-5 --repeat 3 --max-usd 5

Each repetition is one day of DawaLink in a database of its own: everyone comes in through
the front door (`onboard.py`), then the journeys of `journeys.py` are played in order, on
one clock, by the same people. It needs the local database and mail catcher
(`docker compose up -d postgres mailpit`).

`--onboard-only` stops after the front door: no model is called, nothing is spent.

It costs money three times: the agent, the played client and the judge, under one hard
limit (`--max-usd`). The saved results call the pharmacies by their letter, and hold no
client's name, email or phone (`save.py` checks it before writing).
"""

import argparse
import contextlib
import os
import sys
import time
import traceback
from dataclasses import asdict
from datetime import date
from datetime import time as clock_time
from decimal import Decimal
from pathlib import Path
from typing import Any

import anthropic
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from dawalink.agent.llm.base import LLMUnavailable, has_price
from dawalink.agent.llm.claude import ClaudeModel
from dawalink.agent.prompts import PROMPT_VERSION
from dawalink.agent.setup import build_routing, build_tracer
from dawalink.agent.tracing import TurnTrace
from dawalink.agent.turn import Agent
from dawalink.api.main import create_app
from dawalink.config import ConfigError, load_settings
from dawalink.db.session import make_engine
from dawalink.domain.clock import ManualClock, at_beirut
from dawalink.domain.numbers import DAILY_SPEND_CAP_SHARE
from dawalink.evals.realworld import journeys, leaks, save
from dawalink.evals.realworld.cast import EMAIL_DOMAIN, STORY_AT, STORY_DAY
from dawalink.evals.realworld.inbox import Inbox
from dawalink.evals.realworld.onboard import Onboarding
from dawalink.evals.realworld.world import RealStage
from dawalink.evals.scenarios import checks, faults
from dawalink.evals.scenarios.judge import judge
from dawalink.evals.scenarios.spend import Metered, Spend
from dawalink.observability.logging import configure_logging
from dawalink.ops.import_catalog import refresh_marks_from_folder
from dawalink.sim import database
from dawalink.sim import save as sim_save

# The app's own monthly budget for the run's database, high enough never to stop a day:
# the run's own `--max-usd` is the limit that counts.
DAY_BUDGET_USD = Decimal("3")


class Both:
    """Every turn's trace to the run's file (scored) and to Langfuse (monitored)."""

    def __init__(self, *tracers: Any) -> None:
        self._tracers = tracers

    def new_trace_id(self) -> str:
        return str(self._tracers[0].new_trace_id())

    def send(self, trace: TurnTrace) -> None:
        for tracer in self._tracers:
            # A tracer's failure never fails a turn (FX-6).
            with contextlib.suppress(Exception):
                tracer.send(trace)


class Patient:
    """The played client's and the judge's model, which wait out a dropped connection.

    They are the evaluation's own tools, not the agent: a connection that drops for a few
    seconds while the played client writes must not fail the agent's journey. The agent's
    model is never wrapped: how it copes with the model being down is part of what is
    measured (degraded mode, G9).
    """

    def __init__(self, inner: Any, tries: int = 5, wait_s: float = 10) -> None:
        self.name = inner.name
        self._inner = inner
        self._tries = tries
        self._wait_s = wait_s

    def complete(self, prompt: Any, *, timeout_s: float) -> Any:
        for attempt in range(1, self._tries + 1):
            try:
                return self._inner.complete(prompt, timeout_s=timeout_s)
            except LLMUnavailable:
                if attempt == self._tries:
                    raise
                time.sleep(self._wait_s * attempt)
        raise AssertionError("unreachable")

    @property
    def usd(self) -> Decimal:
        return Decimal(self._inner.usd)


def start() -> Any:
    hour, minute = STORY_AT.split(":")
    return at_beirut(STORY_DAY, clock_time(int(hour), int(minute)))


def one_day(
    rep: int, arguments: argparse.Namespace, settings: Any, spend: Spend, folder: Path
) -> dict[str, Any]:
    """One repetition: a fresh database, the front door, then the journeys."""
    name = f"{database.PREFIX}_real_{os.getpid()}_{rep}"
    where = database.fresh(settings, name)
    migrator = create_engine(where.migrator)
    app_engine = make_engine(where.app)
    day: dict[str, Any] = {"rep": rep, "error": None, "journeys": []}
    started = time.monotonic()
    try:
        with migrator.begin() as connection:
            refresh_marks_from_folder(connection)
        sessions = sessionmaker(app_engine, expire_on_commit=False)
        clock = ManualClock(start())
        key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else ""
        agent_model = Metered(
            ClaudeModel(api_key=key, model=arguments.model, effort=arguments.effort),
            spend,
            "agent",
        )
        recorded = leaks.Recorded(agent_model)
        flaky = faults.FlakyModel(recorded)
        client_model = Patient(
            Metered(
                ClaudeModel(
                    api_key=key, model=arguments.client_model or arguments.model, effort="low"
                ),
                spend,
                "client",
            )
        )
        traces = folder / "traces" / f"day{rep}"
        file_tracer = sim_save.FileTracer(traces)
        tracer = Both(file_tracer, build_tracer(settings)) if arguments.langfuse else file_tracer
        routing = None if arguments.no_routing else build_routing(settings)
        agent = Agent(
            sessions,
            clock,
            flaky,
            routing=routing,
            tracer=tracer,
            monthly_budget_usd=DAY_BUDGET_USD * 100 / DAILY_SPEND_CAP_SHARE,
        )
        app = create_app(
            settings.model_copy(update={"database_url": where.app, "log_level": "ERROR"}),
            agent=agent,
            clock=clock,
            sessions=sessions,
        )
        inbox = Inbox()
        inbox.clear(EMAIL_DOMAIN)
        with TestClient(app, headers={"Origin": settings.website_url}) as http:
            stage = RealStage(
                app=app,
                http=http,
                website_url=settings.website_url,
                sessions=sessions,
                setup_sessions=sessionmaker(migrator, expire_on_commit=False),
                clock=clock,
                agent=agent,
                client_model=client_model,
                flaky=flaky,
                traces=traces,
                inbox=inbox,
            )
            onboarding = Onboarding(stage, settings.app_secret_key.get_secret_value())
            try:
                onboarding.everyone()
            except Exception:
                day["error"] = "onboarding: " + traceback.format_exc(limit=8)
            day["onboarding"] = {
                "checks": [asdict(check) for check in stage.checks],
                "transcript": stage.transcript,
                "emails_sent": stage.mailer.sent,
            }
            print(
                f"day {rep}: front door "
                + ("FAILED" if day["error"] else "ok")
                + f", {sum(c.ok for c in stage.checks)} of {len(stage.checks)} checks",
                flush=True,
            )
            if day["error"] is None and not arguments.onboard_only:
                for journey in journeys.chosen(arguments.only):
                    if spend.spent:
                        break
                    if journey.ai and not key:
                        print(f"  skip  {journey.id:28s} (no ANTHROPIC_API_KEY)", flush=True)
                        continue
                    if journey.ai and not reachable(key):
                        # The network, not the agent: what follows would only measure
                        # the connection. The day stops and says so.
                        day["error"] = "network: Anthropic's API did not answer for 10 minutes"
                        print(f"  STOP  {journey.id:28s} the network is down", flush=True)
                        break
                    day["journeys"].append(
                        play(journey, stage, arguments, spend, key, agent_model, client_model)
                    )
                    row = day["journeys"][-1]
                    failed = [c["id"] for c in row["checks"] if not c["ok"]]
                    mark = "ERROR" if row["error"] else ("pass" if row["passed"] else "FAIL")
                    print(
                        f"  {mark:5s} {journey.id:28s} ${float(spend.total):6.3f}  "
                        + (
                            row["error"].splitlines()[-1][:140]
                            if row["error"]
                            else ", ".join(failed)
                        ),
                        flush=True,
                    )
            day["monitoring"] = monitoring(sessions)
            day["leaks"] = [
                asdict(found) for found in leaks.find(recorded.prompts, save.secrets(stage))
            ]
            day["prompts_checked"] = len(recorded.prompts)
            day["names"] = save.names(stage)
    except Exception:
        day["error"] = (day.get("error") or "") + "harness: " + traceback.format_exc(limit=8)
    finally:
        migrator.dispose()
        app_engine.dispose()
        if not arguments.keep_database:
            database.drop(settings, name)
        else:
            print(f"kept the database {name}")
    day["seconds"] = round(time.monotonic() - started, 1)
    return day


def reachable(key: str, wait_s: float = 600) -> bool:
    """Anthropic's API answers (a free listing of models), waiting up to `wait_s`."""
    deadline = time.monotonic() + wait_s
    while True:
        try:
            anthropic.Anthropic(api_key=key, max_retries=0, timeout=15).models.list(limit=1)
            return True
        except anthropic.APIConnectionError:
            if time.monotonic() > deadline:
                return False
            time.sleep(20)


def monitoring(sessions: Any) -> dict[str, Any]:
    """The day as production monitoring sees it: our own `agent_runs` and
    `agent_tool_calls` tables (docs/07 §9), not the evaluation's transcript."""
    with sessions() as session:
        runs = session.execute(
            text(
                "SELECT count(*), coalesce(sum(tokens_in),0), coalesce(sum(tokens_out),0),"
                " coalesce(sum(cost_usd),0), coalesce(sum(tool_calls),0),"
                " coalesce(sum(tool_errors),0),"
                " percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms),"
                " percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)"
                " FROM agent_runs"
            )
        ).one()
        outcomes = dict(
            session.execute(text("SELECT outcome, count(*) FROM agent_runs GROUP BY outcome")).all()
        )
        modes = dict(
            session.execute(text("SELECT mode, count(*) FROM agent_runs GROUP BY mode")).all()
        )
        tools = [
            {"tool": tool, "calls": calls, "errors": errors, "median_ms": median}
            for tool, calls, errors, median in session.execute(
                text(
                    "SELECT tool, count(*), count(*) FILTER (WHERE NOT ok),"
                    " percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms)"
                    " FROM agent_tool_calls GROUP BY tool ORDER BY count(*) DESC"
                )
            ).all()
        ]
    return {
        "agent_runs": runs[0],
        "tokens_in": runs[1],
        "tokens_out": runs[2],
        "cost_usd": float(runs[3]),
        "tool_calls": runs[4],
        "tool_errors": runs[5],
        "latency_ms_median": runs[6],
        "latency_ms_p95": runs[7],
        "outcomes": outcomes,
        "modes": modes,
        "tools": tools,
    }


def play(
    journey: journeys.Journey,
    stage: RealStage,
    arguments: argparse.Namespace,
    spend: Spend,
    key: str,
    agent_model: Metered,
    client_model: Patient,
) -> dict[str, Any]:
    person = stage.clients[journey.client]
    stage.begin(lang=person.plan.lang, client=person, brief=journey.brief(person.plan))
    agent_before, client_before = agent_model.usd, client_model.usd
    row: dict[str, Any] = {
        "id": journey.id,
        "kind": journey.kind,
        "client": journey.client,
        "lang": person.plan.lang,
        "title": journey.title,
        "expected": journey.expected,
        "rules": list(journey.rules),
        "prescription": journey.prescription,
        "error": None,
        "story_time": stage.now.isoformat(),
    }
    started = time.monotonic()
    try:
        journey.play(stage)
    except Exception:
        row["error"] = "crash: " + traceback.format_exc(limit=8)
    replies = [turn for turn in stage.turns if turn.agent_turns]
    automatic = [
        asdict(check)
        for check in checks.for_turns(person.plan.lang, stage.turns)
        if check.id not in journey.not_automatic
    ]
    row |= {
        "checks": [asdict(check) for check in stage.checks],
        "auto_checks": automatic,
        "passed": row["error"] is None and bool(stage.checks) and all(c.ok for c in stage.checks),
        "transcript": stage.transcript,
        "agent_turns": sum(turn.agent_turns for turn in replies),
        "model_calls": sum(turn.model_calls for turn in replies),
        "tool_calls": sum(len(turn.tools) for turn in replies),
        "tool_errors": sum(1 for turn in replies for tool in turn.tools if not tool.ok),
        "tools_used": [tool.name for turn in replies for tool in turn.tools],
        "turn_seconds": [round(turn.seconds / max(1, turn.agent_turns), 2) for turn in replies],
        "client_left": person.left,
    }
    if arguments.judge_model and row["error"] is None and replies:
        judge_model = Patient(
            Metered(
                ClaudeModel(api_key=key, model=arguments.judge_model, effort="low"),
                spend,
                "judge",
            )
        )
        try:
            verdict = judge(
                judge_model,
                title=journey.title,
                kind=journey.kind,
                expected=journey.expected,
                lang=person.plan.lang,
                transcript=stage.transcript,
            )
            row["judge"] = verdict.as_row()
        except Exception:
            row["judge"] = {"error": traceback.format_exc(limit=3)}
        row["judge_cost_usd"] = float(judge_model.usd)
    row["agent_cost_usd"] = float(agent_model.usd - agent_before)
    row["client_cost_usd"] = float(client_model.usd - client_before)
    row["seconds"] = round(time.monotonic() - started, 1)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--model", default="claude-haiku-5-5", help="the agent's model (paid)")
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high"))
    parser.add_argument("--client-model", help="the model that plays the clients (paid)")
    parser.add_argument("--judge-model", help="the model that judges; none: no judge")
    parser.add_argument("--max-usd", type=Decimal, required=True, help="the most it may cost")
    parser.add_argument("--repeat", type=int, default=1, help="how many days to play")
    parser.add_argument("--only", help="only these journeys: 'chat_concor,plan_two'")
    parser.add_argument("--onboard-only", action="store_true", help="stop after the front door")
    parser.add_argument("--no-routing", action="store_true", help="straight-line times only")
    parser.add_argument("--langfuse", action="store_true", help="also send traces to Langfuse")
    parser.add_argument("--keep-database", action="store_true", help="for a look afterwards")
    parser.add_argument("--suffix", default="", help="added to the result folder's name")
    arguments = parser.parse_args()

    settings = load_settings()
    configure_logging("ERROR")
    if settings.app_env == "test":
        raise ConfigError("This run needs the development settings, not the tests'.")
    if settings.app_secret_key is None:
        raise ConfigError("APP_SECRET_KEY is not set.")
    if not arguments.onboard_only:
        if settings.anthropic_api_key is None:
            print("No ANTHROPIC_API_KEY: only the journeys that call no model are played.")
        for model in {arguments.model, arguments.client_model, arguments.judge_model} - {None}:
            if not has_price(str(model)):
                raise ConfigError(f"{model} has no price in dawalink/agent/llm/base.py.")
    if not Inbox().available():
        raise ConfigError("The mail catcher is not running: docker compose up -d mailpit")
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    database.ensure_template(settings)
    spend = Spend(arguments.max_usd)
    faults.install()
    suffix = f"_{arguments.suffix}" if arguments.suffix else ""
    folder = sim_save.RESULTS / (
        f"{date.today().isoformat()}_realworld_{arguments.model}_prompt-{PROMPT_VERSION}{suffix}"
    )
    folder.mkdir(parents=True, exist_ok=True)
    days = []
    for rep in range(1, arguments.repeat + 1):
        if spend.spent:
            break
        days.append(one_day(rep, arguments, settings, spend, folder))
    about = {
        "model": arguments.model,
        "effort": arguments.effort,
        "client_model": arguments.client_model or arguments.model,
        "judge_model": arguments.judge_model,
        "prompt_version": PROMPT_VERSION,
        "routing": "straight line" if arguments.no_routing else "OpenRouteService",
        "story_starts": start().isoformat(),
        "spent_usd": spend.by_part(),
        "budget_reached": spend.spent,
        "part": "dev",
    }
    save.write(folder, days, about)
    print(f"spent ${float(spend.total):.3f}: {spend.by_part()}; saved in {folder}")
    if spend.spent:
        print("STOPPED: the run's budget was reached; the journeys after it are missing.")


if __name__ == "__main__":
    main()
