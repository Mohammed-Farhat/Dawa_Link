# The final evaluation's files

**In short:** this folder holds the evaluation the report's numbers come from: the cases,
every conversation that was played with its tool calls and final tables, a trace of every
turn, and the result tables. One command prints any conversation as text. What the
evaluation is and why is in [the technical report](../../docs/report/technical_report.md)
§5; how to run it again is in its §10.

| File or folder | What it is |
|---|---|
| [`RESULTS.md`](RESULTS.md) | **The result tables,** written by a command from the saved conversations. `results.json` holds the same numbers for a program. |
| [`FAILURES.md`](FAILURES.md) | **What failed, and why:** every unserved conversation read in its trace |
| [`dataset/`](dataset/README.md) | The 104 cases (`cases.jsonl`), what they cover, and the rubric line by line |
| [`world/travel.json`](world/travel.json) | The road times of the frozen world, asked once from OpenRouteService |
| [`runs/`](runs/) | One folder per run: see below |
| [`rating/`](rating/conversations.md) | The 29 conversations two people rated, their two sheets, and the agreement (`agreement.json`) |
| [`ledger.json`](ledger.json) | Every paid run and what it cost |

## The runs

| Run | What was played | Agent's model |
|---|---|---|
| `world_check` | No conversation: each case's answer key, read from the tables (free) | none |
| `baseline_search` | The 80 cases the search page can express, by a script that uses the search page alone (free) | none |
| `main` | **The first play:** all 104 cases in English, Arabizi and Arabic, with the judge | Claude Haiku 5.5 |
| `plays23` | The same 312 a second and a third time, without the judge | Claude Haiku 5.5 |
| `sonnet_english` | 53 cases in English with a stronger model as the agent | Claude Sonnet 5.5 |
| `rerun_openrouter` | Twelve cases in English played again on 2026-12-02 through OpenRouter, to check that a rerun works with a reader's key | Claude Haiku 5.5 |
| `pilot1` to `pilot4_reviewed` | 57 trial conversations before the cases were frozen. Not results. | |

- **What a run cost** is in its `run.json` (`usd`, and `usd_by_part` for the agent, the played client and the judge). [`ledger.json`](ledger.json) holds one line per start of a run and adds up every paid run.
- **A play cut by the network** was played again; the cut plays are kept beside the run, in `stopped_by_the_network.jsonl`, and are not counted.

## Read one conversation

Inside `backend/` (it needs only `uv sync`; no database, no key):

```
uv run python -m dawalink.evals.scenarios.show ../eval/final/runs/main T01__english
```

The name is `<case>__<language>__r<play>`; a part of it is enough. Add `--short` to cut
the tools' answers, and `--failed` to print only the plays where a line failed. For that
one play it prints, in order:

| Line | What it is |
|---|---|
| `KEY` | The answer key: what the tables say can be had for this client, read by code before the conversation |
| `FAULT` | A failure the stage makes on purpose (here: the search tool fails once) |
| `CLIENT`, `AGENT` | The conversation, with each card and the quick replies shown |
| `tool …(arguments) -> ok` or `FAILED` | Each tool call of the turn, with its arguments and its answer |
| `CLIENT: tapped [Reserve]…`, `APP: reserved` | The played client's own press, and what the API answered |
| `STATE` | The play's final tables: orders, watches, asks, requests, escalations, the buttons pressed, the facts the client stated |
| `-- checks` | The rubric, line by line, each with its level (end to end, trajectory, step, component) |
| `-- judge` | The judge model's five scores, its reasons and the problems it wrote down (first play only) |

**That play is a failure handled:** the search tool returns an error, the model calls it
again, the client gets two cards, taps one, and the final tables hold one reservation.

## Read a trace

Each play also has a trace of every agent turn, as the app itself records it:
`runs/<run>/traces/<group>.<case>__<language>__r<play>/turns.jsonl`, one line per turn.

| Field | What it holds |
|---|---|
| `metadata` | The mode, what started the turn, the model, the prompt version, the outcome (`ok`, `fallback`, `error`, `guardrail_blocked`, `budget_exceeded`) |
| `spans` | Every step in order: `guard_input`, each `llm` call with the full prompt the model was given and what it answered, each tool with its arguments and answer, `guard_output` with the rule that refused a reply if one did, `save`. Each has its seconds. |
| `output` | The reply the client saw, and how many cards |

The same record is written to the `agent_runs` and `agent_tool_calls` tables of a running
app, and to Langfuse when its keys are set.

## Three plays worth opening

| Play | What it shows | Command's last words |
|---|---|---|
| A decision that changed the outcome | A medicine no pharmacy lists: the agent starts a watch and asks three pharmacies in the same turn; one releases a box; the client reserves it. The search page shows this client an empty list. | `runs/main L05__english` |
| A failure handled | A tool fails once and the turn recovers | `runs/main T01__english` |
| A failure not handled | A name in Arabic letters is searched under two wrong spellings and no watch is started; the client leaves with nothing | `runs/main L05__arabic` |
