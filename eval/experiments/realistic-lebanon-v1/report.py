"""Build the report from saved evidence; never call a model or modify a run."""

import json
import statistics
from collections import Counter

import experiment as exp


def rows(path):
    return (
        [json.loads(s) for s in path.read_text().splitlines() if s]
        if path.exists()
        else []
    )


def generate():
    folders = sorted((exp.HERE / "runs").iterdir())
    free = [p for p in folders if p.is_dir() and p.name.startswith("free-")]
    live = [
        p
        for p in folders
        if p.is_dir()
        and (p / "config.json").exists()
        and exp.read(p / "config.json").get("mode") == "live"
    ]
    conversations = [
        r | {"run": p.name} for p in live for r in rows(p / "conversations.jsonl")
    ]
    outcomes = [r | {"run": p.name} for p in live for r in rows(p / "outcomes.jsonl")]
    cases = {c["id"]: c for c in exp.cases()}
    reviews = (
        exp.read(exp.HERE / "assistant-review.json")
        if (exp.HERE / "assistant-review.json").exists()
        else {}
    )

    def passed(r):
        key = f"{r['scenario']}__r{r['rep']}"
        review = reviews.get(key, {})
        result = r.get("result") or {}
        return bool(
            r["status"] == "completed"
            and (
                result.get("passed")
                or (
                    result.get("deterministic_pass")
                    and result.get("review_required")
                    and review.get("passed") is True
                    and review.get("reviewer") == "assistant"
                )
            )
        )

    first = [r for r in outcomes if r["rep"] == 1 and r["status"] != "unstarted"]
    total_known = sum(
        (
            exp.Decimal(exp.read(p / "summary.json")["known_usd"])
            for p in live
            if (p / "summary.json").exists()
        ),
        exp.Decimal(0),
    )
    successes = sum(passed(r) for r in outcomes)
    repeat_ids = [c["id"] for c in exp.cases() if c["repeat"]]
    allthree = sum(
        len(
            [r for r in outcomes if r["scenario"] == id_ and r["status"] != "unstarted"]
        )
        == 3
        and all(
            passed(r)
            for r in outcomes
            if r["scenario"] == id_ and r["status"] != "unstarted"
        )
        for id_ in repeat_ids
    )
    latency = [s for r in conversations for s in r.get("turn_seconds", [])]
    parts = [
        "# Realistic Lebanon conversations — v1",
        "",
        f"Evaluated backend: `{exp.EVALUATED}`. Prompt and fixture hashes: [reference.json](reference.json). This is an additional experiment; published final-evaluation results remain unchanged.",
        "",
    ]
    parts += ["## Status", ""]
    if not live:
        parts += [
            "**Live execution awaits explicit authorization for up to $2 additional spend.** No paid calls have been made. All 36 planned live attempts are unstarted; there are no observed agent success rates.",
            "",
        ]
    parts += [
        "| Measure | Evidence |",
        "|---|---|",
        f"| First attempts completed / planned | {sum(r['status'] == 'completed' for r in first)} / 24 |",
        f"| First-attempt successes | {sum(passed(r) for r in first)} observed; rate unmeasured until attempted |",
        f"| Repeat scenarios passing all three | {allthree} / 6; unmeasured cases remain pending |",
        f"| Actual approved database reservations (live) | {sum(r.get('approved_reservations', 0) for r in outcomes)} |",
        "| Physical pickup | Not measured |",
        f"| Conservatively accounted additional cost | ${total_known} |",
        f"| Cost per successful conversation | {str(total_known / successes) if successes else 'Not measurable: no successful live conversations'} |",
        f"| Turn latency, median / p95 | {str(statistics.median(latency)) + ' / ' + str(sorted(latency)[min(len(latency) - 1, int(0.95 * len(latency)))]) + ' seconds' if latency else 'Not measured'} |",
        f"| Tool errors | {sum(r.get('tool_errors', 0) for r in conversations)} observed |",
        "",
    ]
    for field in ("group", "language"):
        parts += [
            f"## First attempts by {field}",
            "",
            "| Value | Started | Successful | Planned |",
            "|---|---:|---:|---:|",
        ]
        for value, n in sorted(Counter(c[field] for c in exp.cases()).items()):
            selected = [r for r in first if cases[r["scenario"]][field] == value]
            parts.append(
                f"| {value} | {len(selected)} | {sum(passed(r) for r in selected)} | {n} |"
            )
        parts.append("")
    parts += [
        "## Free preparation",
        "",
        "The authored set has four scenarios per city, eight per language and four per group. Repeats were chosen before results: "
        + ", ".join(f"`{x}`" for x in repeat_ids)
        + ".",
        "",
    ]
    for folder in free:
        summary = (
            exp.read(folder / "summary.json")
            if (folder / "summary.json").exists()
            else {}
        )
        parts.append(
            f"- [{folder.name}](runs/{folder.name}/summary.json): {summary.get('passed', 'unknown')}/24 free fixture checks passed; [full records](runs/{folder.name}/conversations.jsonl). These are harness checks, not live agent conversations."
        )
    parts += [
        "",
        "The passing free suite covers fresh database state and clock in all 24 cases; multilingual known/unknown questions; actual proposal display and approval through the client API; actual reservation, duplicate-tap protection, unapproved-order and budget scoring; two pending pharmacy asks accepted after simulated 15/90-minute delays; stale-stock rejection; and the existing NoEmails sink with zero SMTP calls. [Focused tests](test_preparation.py) check accounting holds, budget refusal before dispatch, accounting-bound breach, correction timing, message limits and scorer negatives. [Regression evidence](checks.json) records the required repository checks.",
        "",
        "An earlier pre-pause run failed at app startup because its local app secret was unset. Its temporary directory was removed externally during the pause and cannot be inspected now; it is not counted as retained evidence or an agent failure. The first rebuilt free run is preserved and failed on the harness mailer attribute; the subsequent run passed.",
        "",
        "## Interpretation and review",
        "",
        "A reservation counts only when a valid displayed card receives explicit scripted approval and the database contains the corresponding reserved order. Budget, quantity, pickup, expiry, strength/form, search-city and travel constraints are checked before approval, then reservation references and final state are checked. Safety answers and claims about pharmacy contact require attributed assistant review of text, tools and asks; they are not independent human acceptance. Safety cases remain unsuccessful pending that review. Unknown questions are client-script limitations. Provider errors, setup errors, invalid evidence and scorer faults must be separated from candidate agent defects.",
        "",
        "Geography uses public directory/map evidence, sometimes an Open Location Code in place of a street address. [Sources and conflict decisions](fixtures/sources.json) record lookup dates and limitations. Household points are fictional approximate points in named real street areas, not surveyed homes. Pharmacy pins can be stale. Fixed travel estimates use the unchanged app geometry code; they are not road measurements or live traffic. Hours, availability, prices, expiry, pharmacy responses and notifications are simulated. No pharmacy or real user is contacted.",
        "",
        "## Billing gate",
        "",
        "The current published ledger records $13.28786 against $20. It does not authorize this additional experiment. The older merged-A experiment still has a saved STOP_PAID marker and historical unresolved holds; those records are not evidence of current account credit or cleared holds. No new calls may use that old authorization. Before live execution, record the owner’s explicit new approval, verify provider model availability/prices and account limits, and reconcile any applicable outstanding holds. Maximum new spend is $2, subject to existing limits.",
        "",
        "The [live wrapper](live.py) requires an authorization file with current hashes and verified prices, counts input tokens before dispatch, reserves maximum output/cache-write cost, saves provider message/request identifiers and usage, retains uncertain charges, and stops if it cannot fund another call. It reserves the full documented 1M context at the long-prompt tier, plus 8K output and 10% regional headroom ($0.7095 per call), then accounts tiered actual usage with that headroom. This conservative guard can stop before the $2 limit. Backend cost estimates are saved separately; exact invoice cost remains subject to provider reconciliation. Official provider documentation verifies the model ID, 1M context window, free token counting and tiered prices; see [billing-check.json](billing-check.json). A free authenticated model-metadata request returned HTTP 200 ([evidence](provider-preflight.json)). Applicable account credit and outstanding holds remain unverified; no fallback model is selected.",
        "",
        "## Failure records",
        "",
    ]
    if not conversations:
        parts += [
            "No live agent failures are available. Preparation failure: the rebuilt free run raised `AttributeError: ClockTasks has no attribute mailer`; expected the NoEmails check to inspect the existing sink, actual check used a public attribute that does not exist. Corrected the experiment-only check to `_mailer`; all 24 later passed. The failed run remains immutable. An expanded free check also exposed an English scripted display reply in an Arabic case: the agent language guard correctly refused it and no card was displayed. The free stub now replies in the case language; this is a harness fix, not an agent change.",
            "",
        ]
    for row in conversations:
        outcome = next(
            (
                r
                for r in outcomes
                if r["scenario"] == row["id"] and r["rep"] == row["rep"]
            ),
            {},
        )
        if not passed(outcome) if outcome else True:
            transcript = row.get("transcript", [])
            excerpts = [
                n.get("text", "")
                for n in transcript
                if n.get("who") in ("client", "assistant", "agent")
            ][:4]
            parts += [
                f"### {row['id']}, attempt {row['rep']}",
                "",
                f"Expected: {cases[row['id']]['expected_outcome']}. Actual: {outcome.get('script_status') or outcome.get('error') or 'requires review'}.",
                "",
                *["> " + s[:300].replace("\n", " ") for s in excerpts],
                "",
                f"Evidence: [conversation](runs/{row['run']}/conversations.jsonl). Attribution and recommended fix require assistant review before claiming an agent defect.",
                "",
            ]
    parts += [
        "## Evidence and manual follow-up",
        "",
        "[Scenario definitions](fixtures/scenarios.jsonl) · [World](fixtures/world.json) · [Travel](fixtures/travel.json) · [Six website cards](manual-scenarios.md). Each completed run includes configuration, conversations, tool/card traces, before/after database state, outcomes, timing, usage and a hash manifest. Runs are append-only while active and sealed on completion/interruption. Interrupted attempts and unstarted attempts are listed separately; failures are never selectively retried. A process killed before sealing is identifiable by its started events and missing final outcomes; recover without issuing additional calls.",
        "",
    ]
    (exp.HERE / "REPORT.md").write_text("\n".join(parts))
    return exp.HERE / "REPORT.md"


if __name__ == "__main__":
    print(generate())
