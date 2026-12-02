"""The final evaluation:

    python -m dawalink.evals.final.run --check-world              free: every case's answer key
    python -m dawalink.evals.final.run --name main --model claude-haiku-5-5 \\
        --judge-model claude-sonnet-5-5 --max-usd 6

Every case of `cases.py` is played in English, Arabizi and Arabic on a copy of the frozen
demo world (`world.py`), by a second model that writes as the client and presses the
buttons itself (`play.py`). The rows, the traces and what each run cost are saved in
`eval/final/runs/<name>/`.

It costs money three times: the agent's turns, the played client's messages and the
judge. `--max-usd` is one hard limit for the run, and `eval/final/ledger.json` adds up
every run: a run that could take the total over the evaluation's budget does not start.
"""

import argparse
import json
import queue
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from dawalink.agent.llm.base import has_price
from dawalink.agent.prompts import PROMPT_VERSION
from dawalink.config import ConfigError, load_settings
from dawalink.domain.clock import beirut_date
from dawalink.evals.final import world
from dawalink.evals.final.cases import CASES, Case
from dawalink.evals.final.play import expected_of, facts_of, manner_of, player
from dawalink.evals.scenarios import faults
from dawalink.evals.scenarios.client_model import LANGS, Lang
from dawalink.evals.scenarios.run import Job, Models, _template, door, named, play
from dawalink.evals.scenarios.scenario import Scenario
from dawalink.evals.scenarios.spend import Spend
from dawalink.evals.scenarios.stage import start_of
from dawalink.observability.logging import configure_logging

FOLDER = Path("../eval/final")
RUNS = FOLDER / "runs"
LEDGER = FOLDER / "ledger.json"
# The budget for the whole final evaluation: every paid run counts.
BUDGET_USD = Decimal("20")
_file_lock = threading.Lock()


def as_scenario(case: Case, *, key_only: bool = False) -> Scenario:
    today = beirut_date(start_of(case.day, case.at))
    return Scenario(
        id=f"{case.group}.{case.id}",
        kind=case.kind,
        title=case.title,
        expected=case.expected or expected_of(case),
        play=player(case, key_only=key_only),
        rules=case.rules,
        facts=facts_of(case, today),
        manner=manner_of(case),
        client_n=case.client,
        client_taps=case.presses,
        day=case.day,
        at=case.at,
        routing=case.routing,
    )


def no_road_times(connection: object, now: object) -> None:
    """Nothing to add to the copy of the frozen world: no saved road time."""


def spent_so_far(ledger: Path = LEDGER) -> Decimal:
    if not ledger.exists():
        return Decimal(0)
    runs = json.loads(ledger.read_text(encoding="utf-8"))["runs"]
    return sum((Decimal(str(run["usd"])) for run in runs), Decimal(0))


def whole_run(
    earlier: dict[str, Any] | None, usd: float, by_part: dict[str, float]
) -> dict[str, Any]:
    """A run's cost over every start of it: what `run.json` states.

    A run that was stopped and resumed spends in several starts. Each start is a line of
    the ledger; the run's own file adds them up, so that it never shows the last start alone.
    """
    earlier = earlier or {}
    parts = {key: Decimal(str(value)) for key, value in earlier.get("usd_by_part", {}).items()}
    for key, value in by_part.items():
        parts[key] = parts.get(key, Decimal(0)) + Decimal(str(value))
    return {
        "usd": float(Decimal(str(earlier.get("usd", 0))) + Decimal(str(usd))),
        "usd_by_part": {key: float(value) for key, value in parts.items()},
        "starts": int(earlier.get("starts", 1 if earlier else 0)) + 1,
    }


def _write_ledger(entry: dict[str, Any], ledger: Path = LEDGER) -> None:
    runs = json.loads(ledger.read_text(encoding="utf-8"))["runs"] if ledger.exists() else []
    runs.append(entry)
    total = sum(Decimal(str(run["usd"])) for run in runs)
    ledger.write_text(
        json.dumps(
            {"budget_usd": float(BUDGET_USD), "spent_usd": float(total), "runs": runs}, indent=2
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _done(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return {f"{row['id']}__{row['lang']}__r{row['rep']}": row for row in rows}


def _commit() -> str:
    """The commit the run is played from, marked when tracked files differ from it."""
    try:
        head = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        changed = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return head + ("+changes" if changed else "")


def _chosen(only: str | None, kinds: str | None) -> list[Case]:
    ids = set((only or "").split(",")) - {""}
    wanted = set((kinds or "").split(",")) - {""}
    unknown = ids - {case.id for case in CASES}
    if unknown:
        raise ConfigError(f"No such case: {sorted(unknown)}")
    return [
        case
        for case in CASES
        if (not ids or case.id in ids) and (not wanted or case.kind in wanted)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--check-world", action="store_true", help="free: only the answer keys")
    parser.add_argument("--name", help="the run's folder under eval/final/runs/")
    parser.add_argument("--model", default="claude-haiku-5-5", help="the agent's model (paid)")
    parser.add_argument("--effort", default="medium", choices=("low", "medium", "high"))
    parser.add_argument("--client-model", default="claude-haiku-5-5")
    parser.add_argument("--judge-model", help="the model that judges; left out: no judge")
    parser.add_argument("--max-usd", type=Decimal, default=Decimal(0))
    parser.add_argument("--lang", default="all", choices=("all", *LANGS))
    parser.add_argument("--only", help="only these cases: 'N01,E09'")
    parser.add_argument("--kind", help="only these kinds: 'normal,edge'")
    parser.add_argument("--reps", default="1", help="which plays: '1' or '2,3'")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--resume", action="store_true", help="keep the rows already saved")
    parser.add_argument(
        "--ledger",
        type=Path,
        default=LEDGER,
        help="where paid runs are added up; a reader's own file keeps theirs apart from ours",
    )
    arguments = parser.parse_args()
    ledger: Path = arguments.ledger

    settings = load_settings()
    configure_logging("ERROR")
    if settings.app_env == "test":
        raise ConfigError("A run of the evaluation is never started from the tests.")
    check = arguments.check_world
    # The answer keys are read from the tables: no model is called, so no key is needed.
    key, address = ("", None) if check else door(settings)
    name = "world_check" if check else arguments.name
    if not name or not name.replace("_", "").replace("-", "").isalnum():
        raise ConfigError("Give the run a --name of letters, digits, - and _.")
    if not check:
        if arguments.max_usd <= 0:
            raise ConfigError("A paid run needs --max-usd.")
        if spent_so_far(ledger) + arguments.max_usd > BUDGET_USD:
            raise ConfigError(
                f"${spent_so_far(ledger)} of the ${BUDGET_USD} are spent: a run of at most "
                f"${arguments.max_usd} could go over. Lower --max-usd, or keep a ledger of "
                "your own with --ledger."
            )
    judge_model = None if check else arguments.judge_model
    models = Models(
        key=key,
        agent=named(arguments.model, address),
        effort=arguments.effort,
        client=named(arguments.client_model, address),
        judge=named(judge_model, address) if judge_model else None,
        address=address,
    )
    for model in {models.agent, models.client, models.judge} - {None}:
        if not has_price(str(model)):
            raise ConfigError(f"{model} has no price in dawalink/agent/llm/base.py.")

    cases = _chosen(arguments.only, arguments.kind)
    langs: tuple[Lang, ...] = LANGS if arguments.lang == "all" else (arguments.lang,)
    if check:
        langs = ("english",)
    reps = [int(rep) for rep in arguments.reps.split(",")]
    folder = RUNS / name
    folder.mkdir(parents=True, exist_ok=True)
    rows_file = folder / "conversations.jsonl"
    rows = _done(rows_file) if arguments.resume else {}
    if not arguments.resume:
        rows_file.write_text("", encoding="utf-8")
    by_scenario = {f"{case.group}.{case.id}": case for case in cases}
    jobs = [
        Job(as_scenario(case, key_only=check), lang, rep)
        for rep in reps
        for case in cases
        for lang in langs
    ]
    jobs = [job for job in jobs if job.key not in rows]

    spend = Spend(arguments.max_usd if not check else Decimal(1))
    faults.install()
    _template(settings)
    lands = world.build(settings)
    prepare = world.prepare(lands, world.road_times())
    slots: queue.Queue[int] = queue.Queue()
    for slot in range(arguments.workers):
        slots.put(slot)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(f"{len(jobs)} plays of {len(cases)} cases, at most ${arguments.max_usd}", flush=True)

    def work(job: Job) -> None:
        if spend.spent:
            return
        slot = slots.get()
        try:
            row = play(
                job,
                slot,
                settings=settings,
                lands=lands,
                table=None,
                models=models,
                spend=spend,
                folder=folder,
                template=world.TEMPLATE,
                # With the routing service down there are no saved road times either:
                # every trip is then a straight-line estimate, which is the case's point.
                prepare=no_road_times if job.scenario.routing == "down" else prepare,
            )
        finally:
            slots.put(slot)
        case = by_scenario[job.scenario.id]
        row |= {
            "case": case.id,
            "group": case.group,
            "outcome": case.outcome,
            "model": models.agent,
        }
        with _file_lock:
            rows[job.key] = row
            with rows_file.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            failed = [c["id"] for c in row.get("checks") or [] if not c["ok"]]
            mark = "ERROR" if row["error"] else ("pass" if row.get("passed") else "FAIL")
            if check:
                mark = "ERROR" if row["error"] else "ok"
            print(
                f"{mark:5s} {case.id} {job.lang:8s} r{job.rep} ${float(spend.total):6.3f} "
                f"{row['seconds']:5.1f}s  "
                + (row["error"].splitlines()[-1][:150] if row["error"] else ", ".join(failed)),
                flush=True,
            )

    with ThreadPoolExecutor(max_workers=arguments.workers) as pool:
        list(pool.map(work, jobs))

    played = [row for row in rows.values() if row.get("error") is None]
    errors = sorted(row["case"] for row in rows.values() if row.get("error"))
    about_file = folder / "run.json"
    earlier = (
        json.loads(about_file.read_text(encoding="utf-8"))
        if arguments.resume and about_file.exists()
        else None
    )
    usd, by_part = float(spend.total), spend.by_part()
    this_start = {"usd": usd, "usd_by_part": by_part}
    about = {
        "run": name,
        "date": date.today().isoformat(),
        "commit": _commit(),
        "reached_through": "openrouter" if address else "anthropic",
        "prompt_version": PROMPT_VERSION,
        "model": models.agent,
        "effort": models.effort,
        "client_model": models.client,
        "judge_model": models.judge,
        "langs": list(langs),
        "reps": reps,
        "cases": len(cases),
        "plays": len(rows),
        "passed": sum(1 for row in played if row.get("passed")),
        "harness_errors": errors,
        **whole_run(earlier, usd, by_part),
        "stopped_by_budget": spend.spent and not check,
    }
    about_file.write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")
    if check:
        print(f"{len(played)} of {len(rows)} cases hold in the frozen world; errors: {errors}")
        return
    # The ledger gets this start alone: adding the run's total again would count twice.
    _write_ledger(
        {**{key: about[key] for key in ("run", "date", "model", "plays")}, **this_start}, ledger
    )
    print(
        f"{about['passed']} of {len(played)} plays passed every line; "
        f"${usd:.3f} ({by_part}); "
        f"${float(spent_so_far(ledger)):.2f} of ${BUDGET_USD} spent in all"
    )
    if about["stopped_by_budget"]:
        print("STOPPED: the run's limit was reached; the plays after it are missing.")


if __name__ == "__main__":
    main()
