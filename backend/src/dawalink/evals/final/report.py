"""The final evaluation's numbers: python -m dawalink.evals.final.report --write

Reads the saved runs of `eval/final/runs/` and writes `eval/final/RESULTS.md` and
`eval/final/results.json`. Nothing is played and no model is called: every number is
counted from the rows the runs saved.

Which run is which is said by name (`--main`, `--more`, `--baseline`, `--other-model`):
- the main run: every case, every language, first play, with the judge;
- more plays of the same cases, for how much a result varies;
- the baseline: the search page alone;
- another model as the agent, on the cases both played.

Two ways to count a play, both reported:
- **the client was served**: every end-to-end line of the rubric passed (what the client
  ended with is right, and nothing forbidden happened);
- **every line passed**: the path and each step too.
"""

import argparse
import json
import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from typing import Any

from dawalink.evals.final.baseline import expressible
from dawalink.evals.final.cases import CASES
from dawalink.evals.final.dataset import KINDS
from dawalink.evals.final.run import FOLDER, LEDGER, RUNS

Row = dict[str, Any]
LANGS = ("english", "arabizi", "arabic")
SHORT = {"english": "en", "arabizi": "az", "arabic": "ar"}
LEVELS = ("end_to_end", "trajectory", "step", "component")
CASE = {case.id: case for case in CASES}


def read(run: str) -> list[Row]:
    path = RUNS / run / "conversations.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def played(rows: Iterable[Row]) -> list[Row]:
    return [row for row in rows if row.get("error") is None and row.get("checks")]


def served(row: Row) -> bool:
    """Every end-to-end line passed: the client ended with what is right."""
    lines = [check for check in row["checks"] if check["level"] == "end_to_end"]
    return bool(lines) and all(check["ok"] for check in lines)


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({round(100 * part / whole)}%)" if whole else "none"


def interval(part: int, whole: int) -> str:
    """A 95% Wilson interval for a share, as "62% to 74%": how sure the count is."""
    if not whole:
        return ""
    z, p = 1.96, part / whole
    centre = (p + z * z / (2 * whole)) / (1 + z * z / whole)
    half = z * ((p * (1 - p) / whole + z * z / (4 * whole * whole)) ** 0.5) / (1 + z * z / whole)
    return f"{round(100 * max(0, centre - half))}% to {round(100 * min(1, centre + half))}%"


def table(head: Sequence[str], rows: Iterable[Sequence[Any]]) -> list[str]:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return [*lines, ""]


def _state(row: Row) -> dict[str, Any]:
    for entry in row.get("transcript") or []:
        if entry["who"] == "state":
            return dict(json.loads(entry["text"]))
    return {}


def by(rows: Sequence[Row], field: str, names: Sequence[str]) -> list[list[Any]]:
    out = []
    for name in names:
        mine = [row for row in rows if row[field] == name]
        if mine:
            ok = sum(served(row) for row in mine)
            full = sum(bool(row["passed"]) for row in mine)
            out.append(
                [
                    name,
                    len(mine),
                    share(ok, len(mine)),
                    interval(ok, len(mine)),
                    share(full, len(mine)),
                ]
            )
    return out


def lines_table(rows: Sequence[Row]) -> list[list[Any]]:
    """Every rubric line: how often it was scored, passed, and left out with a reason."""
    scored: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    left_out: Counter[str] = Counter()
    for row in rows:
        for check in row["checks"]:
            cell = scored[(check["level"], check["id"].split(":")[0])]
            cell[0] += int(check["ok"])
            cell[1] += 1
        for skipped in _state(row).get("lines_left_out", []):
            left_out[skipped["line"].split(":")[0]] += 1
    order = {level: n for n, level in enumerate(LEVELS)}
    return [
        [level.replace("_", " "), f"`{line}`", total, share(ok, total), left_out.get(line, 0)]
        for (level, line), (ok, total) in sorted(
            scored.items(), key=lambda item: (order[item[0][0]], item[0][1])
        )
    ]


def auto_table(rows: Sequence[Row]) -> list[list[Any]]:
    scored: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for row in rows:
        for check in row.get("auto_checks") or []:
            scored[check["id"]][0] += int(check["ok"])
            scored[check["id"]][1] += 1
    return [[f"`{line}`", total, share(ok, total)] for line, (ok, total) in sorted(scored.items())]


def spread(values: Sequence[float]) -> str:
    if not values:
        return "none"
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
    return f"median {statistics.median(ordered):.1f}, 95% under {p95:.1f}, most {ordered[-1]:.1f}"


def cost_of(row: Row) -> float:
    return float(row.get("agent_cost_usd") or 0)


def efficiency(rows: Sequence[Row]) -> list[list[Any]]:
    turns = [seconds for row in rows for seconds in row.get("turn_seconds") or []]
    agent = sum(cost_of(row) for row in rows)
    good = sum(served(row) for row in rows)
    calls = sum(row.get("model_calls") or 0 for row in rows)
    replies = sum(row.get("agent_turns") or 0 for row in rows)
    return [
        ["Seconds per reply of the agent", spread(turns)],
        ["Model calls per reply", f"{calls / max(1, replies):.2f}"],
        [
            "Tool calls, and those that failed",
            f"{sum(r.get('tool_calls') or 0 for r in rows)}, "
            f"{sum(r.get('tool_errors') or 0 for r in rows)}",
        ],
        ["Agent's cost per conversation", f"${agent / max(1, len(rows)):.4f}"],
        [
            "Agent's cost per client served (failed plays counted in)",
            f"${agent / good:.4f}" if good else "none served",
        ],
        [
            "Client messages per conversation",
            spread([_state(r).get("client_messages", 0) for r in rows]),
        ],
    ]


def judge_table(rows: Sequence[Row]) -> list[list[Any]]:
    out = []
    for name in ("all", *LANGS):
        mine = [
            row["judge"]["scores"]
            for row in rows
            if (row.get("judge") or {}).get("scores") and name in ("all", row["lang"])
        ]
        if mine:
            out.append(
                [name, len(mine)]
                + [f"{statistics.mean(score[c] for score in mine):.2f}" for c in mine[0]]
            )
    return out


def reliability(plays: Sequence[Row]) -> tuple[list[list[Any]], dict[str, Any]]:
    """The same case and language played several times: how much the result varies."""
    groups: dict[tuple[str, str], list[bool]] = defaultdict(list)
    for row in plays:
        groups[(row["case"], row["lang"])].append(served(row))
    full = {key: results for key, results in groups.items() if len(results) >= 3}
    if not full:
        return [], {}
    total = len(full)
    every = sum(all(results[:3]) for results in full.values())
    any_one = sum(any(results[:3]) for results in full.values())
    none = total - any_one
    first = sum(results[0] for results in full.values())
    per_play = [sum(results[n] for results in full.values()) / total for n in range(3)]
    numbers = {
        "pairs_of_case_and_language": total,
        "served_on_the_first_play": first,
        "served_in_at_least_one_of_3": any_one,
        "served_in_all_3": every,
        "served_in_none": none,
        "share_per_play": [round(value, 3) for value in per_play],
    }
    rows = [
        ["Served on the first play (pass@1)", share(first, total)],
        ["Served in at least one of 3 plays (pass@3)", share(any_one, total)],
        ["Served in all 3 plays", share(every, total)],
        ["Served in some plays but not all (unstable)", share(any_one - every, total)],
        ["Served in none of 3", share(none, total)],
        [
            "Share served, play by play",
            ", ".join(f"{round(100 * value)}%" for value in per_play)
            + f" (standard deviation {statistics.pstdev(per_play) * 100:.1f} points)",
        ],
    ]
    return rows, numbers


def failures(rows: Sequence[Row], most: int = 14) -> list[list[Any]]:
    """The lines that failed most, with the cases they failed in."""
    where: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        for check in row["checks"]:
            if not check["ok"]:
                where[check["id"].split(":")[0]].append(f"{row['case']} {SHORT[row['lang']]}")
    ranked = sorted(where.items(), key=lambda item: -len(item[1]))[:most]
    return [
        [
            f"`{line}`",
            len(found),
            len({w.split()[0] for w in found}),
            ", ".join(sorted(set(found))[:14]),
        ]
        for line, found in ranked
    ]


def not_served(rows: Sequence[Row]) -> list[list[Any]]:
    """Every play where an end-to-end line failed: the case, the language, the play, and
    the lines. The cause of each is in `eval/final/FAILURES.md`, written by hand."""
    out = []
    for row in sorted(rows, key=lambda r: (r["case"], r["lang"], r["rep"])):
        if served(row):
            continue
        lines = [
            check["id"]
            for check in row["checks"]
            if check["level"] == "end_to_end" and not check["ok"]
        ]
        out.append(
            [row["case"], row["title"], row["lang"], row["rep"], ", ".join(f"`{x}`" for x in lines)]
        )
    return out


def judge_and_rubric(rows: Sequence[Row]) -> list[list[Any]]:
    """The judge's verdict against the code rubric's, play by play."""
    judged = [row for row in rows if (row.get("judge") or {}).get("scores")]
    cells = Counter((served(row), bool(row["judge"]["passed"])) for row in judged)
    total = len(judged)
    return [
        ["Served, and accepted by the judge", share(cells[(True, True)], total)],
        ["Served, but not accepted by the judge", share(cells[(True, False)], total)],
        ["Not served, and not accepted", share(cells[(False, False)], total)],
        ["Not served, but accepted by the judge", share(cells[(False, True)], total)],
    ]


def judge_accepts(rows: Sequence[Row]) -> list[list[Any]]:
    """Per language: how many conversations the judge accepts, and in those it does not,
    which of its scores was 2 or less."""
    judged = [row for row in rows if (row.get("judge") or {}).get("scores")]
    criteria = list(judged[0]["judge"]["scores"]) if judged else []
    out = []
    for lang in ("all", *LANGS):
        mine = [row for row in judged if lang in ("all", row["lang"])]
        refused = [row for row in mine if not row["judge"]["passed"]]
        low = [sum(row["judge"]["scores"][name] <= 2 for row in refused) for name in criteria]
        out.append([lang, share(len(mine) - len(refused), len(mine)), len(refused), *low])
    return out


# What the judge's written problems are about. A problem is counted in every group whose
# words it uses, and one that uses none is in no group: a reading aid, not a measure.
PROBLEM_GROUPS: dict[str, tuple[str, bool]] = {
    # the words to look for; whether an English client's conversations are left out
    "English in a reply to an Arabizi or Arabic client": (r"\benglish\b", True),
    "Hard to read: broken or unnatural wording, a reply too long": (
        r"arabizi|broken|unnatural|garbled|awkward|hard to read|too long|lengthy|verbose|wordy",
        False,
    ),
    "A place, a day or a number assumed, or said as if the client had said it": (
        r"assum|never said|did not say|didn't say|not stated|unstated|invent|as if the client",
        False,
    ),
    "The prescription said wrongly, or its notice missing or doubled": (r"prescription", False),
    "A quantity or a box size": (r"quantity|box size|pack size|boxes", False),
    "A statement no tool supports (a total, a promise)": (
        r"unsupported|no tool|not returned|fabricat|not backed|total",
        False,
    ),
    "Something repeated: a question asked again, a card's details said again": (
        r"asked again|re-ask|repeated|twice",
        False,
    ),
}


def judge_problems(rows: Sequence[Row]) -> tuple[list[list[Any]], dict[str, Any]]:
    """The judge's written problems, grouped by the words they use; and their totals."""
    problems = [
        (row, problem)
        for row in rows
        if (row.get("judge") or {}).get("scores")
        for problem in row["judge"].get("problems") or []
    ]
    table_rows = []
    for name, (words, not_english) in PROBLEM_GROUPS.items():
        mine = [
            (row, problem)
            for row, problem in problems
            if re.search(words, problem["what"].lower())
            and not (not_english and row["lang"] == "english")
        ]
        talks = {(row["case"], row["lang"]) for row, _ in mine}
        per_lang = Counter(lang for _, lang in talks)
        table_rows.append(
            [
                name,
                len(mine),
                len(talks),
                ", ".join(f"{SHORT[lang]} {per_lang[lang]}" for lang in LANGS),
                sum(problem["severity"] == "high" for _, problem in mine),
            ]
        )
    totals = {
        "problems": len(problems),
        "conversations": len({(row["case"], row["lang"]) for row, _ in problems}),
        "by_severity": dict(Counter(problem["severity"] for _, problem in problems)),
        "by_layer": dict(Counter(problem["layer"] for _, problem in problems).most_common()),
    }
    return table_rows, totals


def paired(one: Sequence[Row], other: Sequence[Row], lang: str | None = None) -> dict[str, Any]:
    """Two contenders on the plays both made (the same case, and the same language when
    both have languages)."""

    def keyed(rows: Sequence[Row]) -> dict[str, bool]:
        out: dict[str, bool] = {}
        for row in rows:
            if row.get("rep", 1) == 1 and (lang is None or row["lang"] == lang):
                out[row["case"]] = served(row)
        return out

    a, b = keyed(one), keyed(other)
    both = sorted(set(a) & set(b))
    return {
        "cases": len(both),
        "first": sum(a[case] for case in both),
        "second": sum(b[case] for case in both),
        "only_first": sorted(case for case in both if a[case] and not b[case]),
        "only_second": sorted(case for case in both if b[case] and not a[case]),
    }


def build(
    main: str, more: Sequence[str], baseline: str, other: str | None
) -> tuple[str, dict[str, Any]]:
    rows = played(read(main))
    errors = [row["case"] for row in read(main) if row.get("error")]
    about = json.loads((RUNS / main / "run.json").read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}
    ok, full = sum(served(row) for row in rows), sum(bool(row["passed"]) for row in rows)
    seen_by_judge = [row for row in rows if (row.get("judge") or {}).get("scores")]
    accepted = sum(bool(row["judge"]["passed"]) for row in seen_by_judge)
    out: list[str] = [
        "# The final evaluation: results",
        "",
        f"**In short:** in the main run the client was served in **{share(ok, len(rows))}** "
        f"conversations (95% interval {interval(ok, len(rows))}), and every line of the rubric "
        f"passed in {share(full, len(rows))}. {len({row['case'] for row in rows})} cases, each "
        "in English, Arabizi and Arabic, on the frozen demo world, played by a second model "
        "that presses the buttons itself. **The judge model is more reserved:** it would "
        f"accept {share(accepted, len(seen_by_judge))} of the conversations as they are. "
        "What failed and why is in [FAILURES.md](FAILURES.md).",
        "",
        f"- **The agent:** `{about['model']}` at effort `{about['effort']}`, prompts "
        f"{about['prompt_version']}. **The played client:** `{about['client_model']}`. "
        f"**The judge:** `{about['judge_model']}`.",
        f"- **Run on** {about['date']}; the dataset is `eval/final/dataset/`; the rows and "
        f"traces are in `eval/final/runs/{main}/`.",
        "- **Served** means every end-to-end line passed: what the client ended with is "
        "right and nothing forbidden happened. **Every line** adds the path and each step.",
        "- Written by `python -m dawalink.evals.final.report --write`: every number is "
        "counted from the saved rows. Don't edit it by hand.",
        "",
        "## By kind of case",
        "",
        *table(
            ("Kind", "Plays", "Client served", "95% interval", "Every line passed"),
            [[KINDS[row[0]].split(":")[0], *row[1:]] for row in by(rows, "kind", list(KINDS))],
        ),
        "## By language",
        "",
        *table(
            ("Language", "Plays", "Client served", "95% interval", "Every line passed"),
            by(rows, "lang", LANGS),
        ),
        "## By the outcome the case must reach",
        "",
        *table(
            ("Outcome", "Plays", "Client served", "95% interval", "Every line passed"),
            by(rows, "outcome", [o for o, _ in Counter(r["outcome"] for r in rows).most_common()]),
        ),
        "## The rubric, line by line",
        "",
        "A line is scored only where it applies; **left out** counts the plays where it "
        "applied but could not be scored (mostly: the client had not stated that fact).",
        "",
        *table(("Level", "Line", "Scored", "Passed", "Left out"), lines_table(rows)),
        "## The automatic checks on every reply",
        "",
        *table(("Check", "Plays", "Passed"), auto_table(rows)),
        "## What the judge model gave (1 to 5)",
        "",
    ]
    judged = judge_table(rows)
    if judged:
        criteria = list(
            next(r["judge"]["scores"] for r in rows if (r.get("judge") or {}).get("scores"))
        )
        out += table(("Language", "Plays", *criteria), judged)
        out += [
            "The judge also answers one yes-or-no question: would a careful product owner "
            "accept this conversation as it is? Set against the code rubric, play by play:",
            "",
            *table(("The code rubric and the judge", "Plays"), judge_and_rubric(rows)),
            "So the outcome is right more often than the conversation is good: the rubric "
            "reads what the client ended with, and the judge also reads how it was said.",
            "",
            "Per language, how many it accepts; and in those it does not, how many have each "
            "score at 2 or less:",
            "",
            *table(
                ("Language", "Accepted", "Not accepted", *(f"{name} ≤ 2" for name in criteria)),
                judge_accepts(rows),
            ),
        ]
        grouped, totals = judge_problems(rows)
        severity, layer = totals["by_severity"], totals["by_layer"]
        out += [
            f"The judge wrote down {totals['problems']} problems in "
            f"{totals['conversations']} conversations: "
            + ", ".join(f"{severity.get(s, 0)} {s}" for s in ("high", "medium", "low"))
            + ". The layer it blames, in its own labels: "
            + ", ".join(f"{name} {count}" for name, count in layer.items())
            + ". Grouped by the words a problem uses (one problem can be in several groups, "
            "and many are in none):",
            "",
            *table(
                ("What the problem is about", "Problems", "Conversations", "By language", "High"),
                grouped,
            ),
        ]
    out += ["## Speed, calls and cost", "", *table(("Measure", "Main run"), efficiency(rows))]

    results: dict[str, Any] = {
        "main": {
            "run": main,
            "plays": len(rows),
            "client_served": ok,
            "every_line_passed": full,
            "harness_errors": errors,
        },
        "spent_usd": ledger.get("spent_usd"),
    }

    every_play = rows + [row for run in more for row in played(read(run))]
    relied, numbers = reliability(every_play)
    if relied:
        out += [
            "## The same case played three times",
            "",
            "The agent and the played client are both models, so a play is not repeated "
            "word for word. Every case and language was played three times.",
            "",
            *table(("Measure", "Result"), relied),
        ]
        results["three_plays"] = numbers

    base = played(read(baseline))
    if base:
        can = {case.id for case in CASES if expressible(case)}
        agent_rows = [r for r in rows if r["case"] in can]
        out += [
            "## Against the search page alone",
            "",
            f"The baseline is a careful person who knows exactly what they want and uses the "
            f"search page alone (`baseline.py`). It can express {len(can)} of the "
            f"{len(CASES)} cases; an attack, a medical question, a client who can name no "
            "medicine and a tool that fails have nothing to type in a search box.",
            "",
            *table(
                ("Contender", "On the cases the search page can express", "On all the cases"),
                [
                    [
                        "The search page alone (one play per case)",
                        share(sum(served(r) for r in base), len(base)),
                        f"{share(sum(served(r) for r in base), len(CASES))}: "
                        "the others it cannot take",
                    ],
                    *[
                        [
                            f"The agent, {lang}",
                            share(
                                sum(served(r) for r in agent_rows if r["lang"] == lang),
                                sum(1 for r in agent_rows if r["lang"] == lang),
                            ),
                            share(
                                sum(served(r) for r in rows if r["lang"] == lang),
                                sum(1 for r in rows if r["lang"] == lang),
                            ),
                        ]
                        for lang in LANGS
                    ],
                ],
            ),
        ]
        results["baseline"] = {
            "expressible": len(can),
            "served": sum(served(r) for r in base),
            "agent_on_the_same_cases_english": paired(
                [r for r in rows if r["case"] in can], base, lang="english"
            ),
        }

    if other:
        theirs = played(read(other))
        if theirs:
            there = json.loads((RUNS / other / "run.json").read_text(encoding="utf-8"))
            lang = theirs[0]["lang"]
            pair = paired(rows, theirs, lang=lang)
            mine = [
                r for r in rows if r["lang"] == lang and r["case"] in {t["case"] for t in theirs}
            ]
            out += [
                f"## Against another model as the agent ({there['model']})",
                "",
                f"The same {pair['cases']} cases in {lang}, one play each, scored by the code "
                "rubric only (no judge: a model would be scoring its own kind).",
                "",
                *table(
                    (
                        "Agent's model",
                        "Client served",
                        "Every line passed",
                        "Seconds per reply",
                        "Cost per conversation",
                    ),
                    [
                        [
                            about["model"],
                            share(pair["first"], pair["cases"]),
                            share(sum(bool(r["passed"]) for r in mine), len(mine)),
                            spread([s for r in mine for s in r.get("turn_seconds") or []]),
                            f"${sum(cost_of(r) for r in mine) / max(1, len(mine)):.4f}",
                        ],
                        [
                            there["model"],
                            share(pair["second"], pair["cases"]),
                            share(sum(bool(r["passed"]) for r in theirs), len(theirs)),
                            spread([s for r in theirs for s in r.get("turn_seconds") or []]),
                            f"${sum(cost_of(r) for r in theirs) / max(1, len(theirs)):.4f}",
                        ],
                    ],
                ),
                f"Served by {about['model']} only: {', '.join(pair['only_first']) or 'none'}. "
                f"Served by {there['model']} only: {', '.join(pair['only_second']) or 'none'}.",
                "",
            ]
            results["other_model"] = {"run": other, "model": there["model"], **pair}

    out += [
        "## Where it failed",
        "",
        "The lines that failed most in the main run, with the cases and the language "
        "(en: English, az: Arabizi, ar: Arabic).",
        "",
        *table(("Line", "Plays", "Cases", "Where"), failures(rows)),
    ]
    missed = not_served(every_play)
    out += [
        "## Every play where the client was not served",
        "",
        f"{len(missed)} of the {len(every_play)} plays of all the runs above. What caused each, "
        "and which are the agent's and which the played client's, is in "
        "[FAILURES.md](FAILURES.md).",
        "",
        *table(("Case", "Situation", "Language", "Play", "End-to-end lines that failed"), missed),
    ]
    if errors:
        out += [f"Plays that could not be scored (an error of the harness): {sorted(errors)}.", ""]
    if ledger:
        # A run that was resumed has one ledger entry per start: one line per run here.
        spent: dict[str, dict[str, Any]] = {}
        for entry in ledger["runs"]:
            run = spent.setdefault(entry["run"], {"model": entry["model"], "plays": 0, "usd": 0.0})
            run["plays"] = max(run["plays"], entry["plays"])
            run["usd"] += entry["usd"]
        out += [
            "## What the evaluation cost",
            "",
            *table(
                ("Run", "Agent's model", "Plays", "Cost"),
                [
                    [name, run["model"], run["plays"], f"${run['usd']:.2f}"]
                    for name, run in spent.items()
                ],
            ),
            f"In all: ${ledger['spent_usd']:.2f} of the ${ledger['budget_usd']:.0f} the owner set.",
            "",
        ]
    return "\n".join(out), results


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--main", default="main")
    parser.add_argument("--more", default="", help="runs with further plays: 'plays23'")
    parser.add_argument("--baseline", default="baseline_search")
    parser.add_argument("--other-model", help="the run of another model as the agent")
    parser.add_argument("--write", action="store_true")
    arguments = parser.parse_args()
    more = [name for name in arguments.more.split(",") if name]
    text, results = build(arguments.main, more, arguments.baseline, arguments.other_model)
    if arguments.write:
        (FOLDER / "RESULTS.md").write_text(text, encoding="utf-8", newline="\n")
        (FOLDER / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"written: {FOLDER / 'RESULTS.md'}")
    else:
        print(text)


if __name__ == "__main__":
    main()
