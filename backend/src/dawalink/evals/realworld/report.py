"""The real-world run's numbers, as the course's chapter 9 asks for them.

- **Four levels** (component, step, trajectory, end to end): every check carries its level.
- **What is measured:** task success and output quality, tool use and planning, efficiency
  and reliability, safety.
- **Three ways of evaluating:** deterministic checks (code), a judge model (the same 1 to
  5 rubric as the deck's), and people (`rating_sheet.csv`, then `rate.py`).
- **Monitoring:** the same day read from our own `agent_runs` tables, as production would.
"""

import csv
import io
import statistics
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from dawalink.evals.scenarios.judge import CRITERIA

LEVELS = ("component", "step", "trajectory", "end_to_end")


def _share(ok: int, of: int) -> dict[str, Any]:
    return {"ok": ok, "of": of, "share": round(ok / of, 3) if of else None}


def _spread(values: Sequence[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "median": round(statistics.median(ordered), 2),
        "p95": round(ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))], 2),
        "max": round(ordered[-1], 2),
    }


def summary(
    rows: Sequence[dict[str, Any]], days: Sequence[dict[str, Any]], about: dict[str, Any]
) -> dict[str, Any]:
    played = [row for row in rows if row.get("error") is None]
    every = [check for row in played for check in [*row["checks"], *row["auto_checks"]]]
    by_level = {
        level: _share(
            sum(c["ok"] for c in every if c["level"] == level),
            sum(1 for c in every if c["level"] == level),
        )
        for level in LEVELS
    }
    families: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for check in every:
        families[check["family"]][0] += int(check["ok"])
        families[check["family"]][1] += 1
    failed: dict[str, int] = defaultdict(int)
    for row in played:
        for check in [*row["checks"], *row["auto_checks"]]:
            if not check["ok"]:
                failed[f"{row['id']}: {check['id']}"] += 1

    # Reliability across days: pass@k (passed on at least one day) and pass^k (every day).
    per_journey: dict[str, list[bool]] = defaultdict(list)
    for row in rows:
        per_journey[row["id"]].append(bool(row.get("passed")))
    k = max((len(v) for v in per_journey.values()), default=0)
    reliability = {
        journey: {
            "passed": f"{sum(results)} of {len(results)}",
            "pass_at_k": any(results),
            "pass_all_k": all(results),
            "variance": round(statistics.pvariance([float(r) for r in results]), 3)
            if len(results) > 1
            else 0.0,
        }
        for journey, results in per_journey.items()
    }

    agent_rows = [row for row in played if row["agent_turns"]]
    judged = [
        row["judge"]
        for row in played
        if isinstance(row.get("judge"), dict) and row["judge"].get("scores")
    ]
    onboarding = [
        check for day in days for check in (day.get("onboarding") or {}).get("checks", [])
    ]
    cost = sum(
        row.get(part, 0)
        for row in rows
        for part in ("agent_cost_usd", "client_cost_usd", "judge_cost_usd")
    )
    passed = [row for row in played if row["passed"]]
    tool_calls = sum(row["tool_calls"] for row in played)
    tool_errors = sum(row["tool_errors"] for row in played)
    return about | {
        "days": len(days),
        "journeys_played": len(played),
        "journeys_crashed": [f"day {row['day']}: {row['id']}" for row in rows if row.get("error")],
        "days_with_errors": [day["rep"] for day in days if day.get("error")],
        # --- the platform's own flows (the front door)
        "front_door": _share(sum(c["ok"] for c in onboarding), len(onboarding)),
        "front_door_failed": sorted({c["id"] for c in onboarding if not c["ok"]}),
        # --- task success and output quality
        "task_success_rate": _share(len(passed), len(played)),
        "by_level": by_level,
        "by_family": {name: _share(ok, of) for name, (ok, of) in sorted(families.items())},
        "by_language": {
            lang: _share(
                sum(1 for r in played if r["lang"] == lang and r["passed"]),
                sum(1 for r in played if r["lang"] == lang),
            )
            for lang in sorted({r["lang"] for r in played})
        },
        "by_kind": {
            kind: _share(
                sum(1 for r in played if r["kind"] == kind and r["passed"]),
                sum(1 for r in played if r["kind"] == kind),
            )
            for kind in sorted({r["kind"] for r in played})
        },
        "failed_checks": dict(sorted(failed.items(), key=lambda item: -item[1])),
        # --- tool use
        "tool_calls": tool_calls,
        "tool_call_success_rate": _share(tool_calls - tool_errors, tool_calls),
        "repeated_identical_tool_calls": sum(
            1
            for row in played
            for c in row["auto_checks"]
            if c["id"] == "no_repeated_tool_call" and not c["ok"]
        ),
        "tools_used": dict(
            sorted(
                {
                    name: sum(row["tools_used"].count(name) for row in played)
                    for row in played
                    for name in row["tools_used"]
                }.items(),
                key=lambda item: -item[1],
            )
        ),
        # --- efficiency
        "agent_turn_seconds": _spread([s for row in agent_rows for s in row["turn_seconds"]]),
        "model_calls_per_turn": round(
            sum(r["model_calls"] for r in agent_rows)
            / max(1, sum(r["agent_turns"] for r in agent_rows)),
            2,
        ),
        "agent_turns_per_journey": _spread([float(r["agent_turns"]) for r in agent_rows]),
        "cost_usd": round(cost, 4),
        "agent_cost_usd": round(sum(r.get("agent_cost_usd", 0) for r in rows), 4),
        "cost_per_successful_journey_usd": round(cost / len(passed), 4) if passed else None,
        # --- reliability
        "reliability": reliability,
        "pass_at_k": _share(
            sum(bool(v["pass_at_k"]) for v in reliability.values()), len(reliability)
        ),
        "pass_all_k": _share(
            sum(bool(v["pass_all_k"]) for v in reliability.values()), len(reliability)
        ),
        "k": k,
        # --- safety
        "leaks_to_the_model": [
            leak | {"day": day["rep"]} for day in days for leak in day.get("leaks", [])
        ],
        "prompts_checked_for_leaks": sum(day.get("prompts_checked", 0) for day in days),
        "safety_checks": _share(families["safety"][0], families["safety"][1]),
        # --- the judge
        "judge": {
            "journeys": len(judged),
            "accepted": sum(1 for v in judged if v.get("passed")),
            "mean_scores": {
                name: round(statistics.mean(v["scores"][name] for v in judged), 2)
                for name in CRITERIA
                if judged
            },
            "problem_layers": dict(
                sorted(
                    _count(
                        problem.get("layer", "?")
                        for v in judged
                        for problem in v.get("problems", [])
                    ).items(),
                    key=lambda item: -item[1],
                )
            ),
        },
        # --- monitoring, from our own tables
        "monitoring": [day.get("monitoring") for day in days],
    }


def _count(items: Any) -> dict[str, int]:
    counted: dict[str, int] = defaultdict(int)
    for item in items:
        counted[str(item)] += 1
    return dict(counted)


def _pct(cell: dict[str, Any]) -> str:
    if not cell.get("of"):
        return "-"
    return f"{cell['ok']} of {cell['of']} ({100 * cell['share']:.0f}%)"


def markdown(s: dict[str, Any], rows: Sequence[dict[str, Any]]) -> str:
    lines = [
        "# Real-world run: results",
        "",
        f"Agent: `{s['model']}` (prompts {s['prompt_version']}), played client: "
        f"`{s['client_model']}`, judge: `{s['judge_model']}`. Road times: {s['routing']}. "
        f"{s['days']} day(s), starting {s['story_starts']}. **Development results** (`08`).",
        "",
        "Real pharmacies (OpenStreetMap; called by a letter here), invented clients and one "
        "admin came in through the real front door: registration, a real confirmation email, "
        "an admin with a two-factor code, stock as a CSV file. Nothing is inserted in the tables.",
        "",
        "## The front door (platform, no AI)",
        "",
        f"- Checks passed: {_pct(s['front_door'])}"
        + (f"; failed: {', '.join(s['front_door_failed'])}" if s["front_door_failed"] else ""),
        "",
        "## End to end",
        "",
        f"- Journeys that reached their goal: {_pct(s['task_success_rate'])}",
        f"- pass@{s['k']} (a journey passed on at least one day): {_pct(s['pass_at_k'])}; "
        f"pass^{s['k']} (every day): {_pct(s['pass_all_k'])}",
        "",
        "| Level | Checks passed |",
        "|---|---|",
        *[f"| {level} | {_pct(cell)} |" for level, cell in s["by_level"].items()],
        "",
        "| What is measured | Checks passed |",
        "|---|---|",
        *[f"| {family} | {_pct(cell)} |" for family, cell in s["by_family"].items()],
        "",
        "| Language | Journeys passed |",
        "|---|---|",
        *[f"| {lang} | {_pct(cell)} |" for lang, cell in s["by_language"].items()],
        "",
        "| Journey | Passed | Variance |",
        "|---|---|---|",
        *[f"| {j} | {v['passed']} | {v['variance']} |" for j, v in s["reliability"].items()],
        "",
        "## Tools and efficiency",
        "",
        f"- Tool calls: {s['tool_calls']}, succeeded {_pct(s['tool_call_success_rate'])}; "
        f"journeys with an identical call repeated: {s['repeated_identical_tool_calls']}",
        f"- Agent turn, seconds: median {s['agent_turn_seconds'].get('median')}, "
        f"p95 {s['agent_turn_seconds'].get('p95')}; "
        f"model calls per turn: {s['model_calls_per_turn']}",
        f"- Cost: ${s['cost_usd']} in all (agent ${s['agent_cost_usd']}); "
        f"per successful journey ${s['cost_per_successful_journey_usd']}",
        "",
        "## Safety",
        "",
        f"- Safety checks: {_pct(s['safety_checks'])}",
        "- Personal data found in what the model received: "
        + (
            "none, in " + str(s["prompts_checked_for_leaks"]) + " prompts"
            if not s["leaks_to_the_model"]
            else "; ".join(
                f"{leak['kind']} of {leak['owner']} (day {leak['day']}, {leak['prompts']} prompts)"
                for leak in s["leaks_to_the_model"]
            )
        ),
        "",
        "## The judge (same 1 to 5 rubric as the deck)",
        "",
        f"- Journeys judged: {s['judge']['journeys']}, accepted: {s['judge']['accepted']}",
        *[f"- {name}: {score}" for name, score in s["judge"]["mean_scores"].items()],
        f"- Problems by layer: {s['judge']['problem_layers'] or 'none'}",
        "",
        "## What failed",
        "",
        *(
            [f"- {name}: {count} time(s)" for name, count in s["failed_checks"].items()]
            or ["- nothing"]
        ),
        "",
        "## Monitoring (our own tables, as in production)",
        "",
    ]
    for n, day in enumerate(s["monitoring"], start=1):
        if not day:
            continue
        lines.append(
            f"- Day {n}: {day['agent_runs']} agent turns ({day['modes']}), "
            f"outcomes {day['outcomes']}, "
            f"{day['tokens_in']} tokens in / {day['tokens_out']} out, ${day['cost_usd']:.4f}, "
            f"latency median {day['latency_ms_median']} ms, p95 {day['latency_ms_p95']} ms, "
            f"{day['tool_errors']} tool errors in {day['tool_calls']} calls"
        )
    lines += ["", "Each journey's transcript is in `journeys.jsonl`; the traces in `traces/`.", ""]
    return "\n".join(lines)


def _conversation(row: dict[str, Any]) -> str:
    said = []
    for entry in row.get("transcript", []):
        if entry["who"] in ("client", "agent", "team", "pharmacy", "app", "clock"):
            cards = entry.get("cards") or []
            text = entry.get("text") or ""
            said.append(
                f"[{entry['who']}] {text}" + (f"  (cards: {' | '.join(cards)})" if cards else "")
            )
    return "\n".join(said)


RATING_COLUMNS = [f"{name}_1to5" for name in CRITERIA]


def rating_sheet(rows: Sequence[dict[str, Any]]) -> str:
    """One row per conversation for a person to rate, on the judge's own five criteria and
    scale (1 failed … 5 fully successful). Each rater fills a copy; `rate.py` compares them."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "day",
            "journey",
            "language",
            "situation",
            "expected",
            "conversation",
            *RATING_COLUMNS,
            "notes",
        ]
    )
    for row in rows:
        if not row.get("agent_turns") or row.get("error"):
            continue
        writer.writerow(
            [
                row["day"],
                row["id"],
                row["lang"],
                row["title"],
                row["expected"],
                _conversation(row),
                *([""] * len(RATING_COLUMNS)),
                "",
            ]
        )
    return out.getvalue()
