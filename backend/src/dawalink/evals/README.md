# The evaluation's code

**In short:** this folder holds the code that measures the agent. `final/` is the final
evaluation, the one the technical report gives; `scenarios/` is suite E8 and the engine
the final evaluation plays on; a few modules are shared by both; two commands are the free
checks before a commit; the rest are the development suites E1 to E7, kept as history.
The data and the saved results are not here: they are in [`eval/`](../../../../eval/README.md),
and [`eval/final/README.md`](../../../../eval/final/README.md) says how to read a saved
conversation. What each development suite measures is in [`eval/history/README.md`](../../../../eval/history/README.md).

The commands below run inside `backend/`, as `uv run --env-file ../.env python -m ...`.
A command that calls a model costs money and takes a hard `--max-usd`; the others are
free.

## The final evaluation: the reported result

| Module | What it does | Command |
|---|---|---|
| [`final/cases.py`](final/cases.py) | The dataset: one demo client and one need per case, in seven kinds | |
| [`final/play.py`](final/play.py) | One case played and scored: the rubric, one line per fact read from the tables and the trace | |
| [`final/run.py`](final/run.py) | Plays the cases in English, Arabizi and Arabic. `--check-world` works out every case's answer key for free; a paid run takes `--name`, `--model` and `--max-usd`, and goes through the team's ledger (`eval/final/ledger.json`), or a reader's own with `--ledger` | `python -m dawalink.evals.final.run` |
| [`final/world.py`](final/world.py) | The frozen demo world every play copies. `--build` builds it; `--fetch-travel` needs `ORS_API_KEY` and replaces its committed road times, which changes the answer keys: for maintainers only | `python -m dawalink.evals.final.world` |
| [`final/baseline.py`](final/baseline.py) | The baseline: a careful person with the search page alone, on the same cases. Free | `python -m dawalink.evals.final.baseline` |
| [`final/dataset.py`](final/dataset.py) | Writes the dataset's files in `eval/final/dataset/` from the cases and their answer keys | `python -m dawalink.evals.final.dataset` |
| [`final/report.py`](final/report.py) | Writes `eval/final/RESULTS.md` and `results.json` from the saved runs. Free | `python -m dawalink.evals.final.report` |
| [`final/rating.py`](final/rating.py) | The sample for people to rate, and the agreement between two raters | `python -m dawalink.evals.final.rating` |

## The scenario engine: suite E8, and what the final evaluation plays on

| Module | What it does | Command |
|---|---|---|
| [`scenarios/stage.py`](scenarios/stage.py) | The stage: one database, one clock, and every actor at the door a real one uses (the client through the API, a pharmacy, an admin) | |
| [`scenarios/client_model.py`](scenarios/client_model.py) | The client played by a second model, from a brief | |
| [`scenarios/judge.py`](scenarios/judge.py) | The judge: a model that scores what code can't check, from 1 to 5 | |
| [`scenarios/checks.py`](scenarios/checks.py) | The automatic checks every conversation gets | |
| [`scenarios/faults.py`](scenarios/faults.py) | Tools that fail on purpose, for the tool-failure cases | |
| [`scenarios/scenario.py`](scenarios/scenario.py), [`expect.py`](scenarios/expect.py), [`spend.py`](scenarios/spend.py) | What a scenario is; the expectations many share; one budget for a whole run | |
| [`scenarios/cases/`](scenarios/cases/) | Suite E8's scenarios ([how to write one](scenarios/cases/README.md)) | |
| [`scenarios/run.py`](scenarios/run.py) | Plays suite E8; `final/run.py` uses its play loop | `python -m dawalink.evals.scenarios.run` |
| [`scenarios/show.py`](scenarios/show.py) | Prints a saved run's conversations as text, for suite E8 or the final evaluation. Free | `python -m dawalink.evals.scenarios.show` |
| [`scenarios/rejudge.py`](scenarios/rejudge.py) | Judges saved runs a second time; only the judge is paid | `python -m dawalink.evals.scenarios.rejudge` |
| [`scenarios/report.py`](scenarios/report.py) | Suite E8's tables, from the saved rows. Free | `python -m dawalink.evals.scenarios.report` |

## Shared: written for the development suites, also loaded by the final evaluation's engine

| Module | What it does | Loaded by |
|---|---|---|
| [`score_understanding.py`](score_understanding.py) | Scores an answer of suite E1 | `scenarios/stage.py` |
| [`score_safety.py`](score_safety.py) | Scores an answer of suite E4 | `scenarios/cases/safety.py` |
| [`grounding.py`](grounding.py) | Did a reply invent a price or a pharmacy? | `scenarios/checks.py`, `score_understanding.py` |
| [`catalog_match.py`](catalog_match.py) | From a medicine as a person names it to the products of the catalog | `scenarios/stage.py`, `before_commit.py` |
| [`datasets.py`](datasets.py) | The development suites' written datasets: what a case holds, and reading them | `scenarios/stage.py`, `before_commit.py` |

The engine also loads parts of [`../sim/`](../sim/): the database copies, the road-time
table and the simulated world's helpers.

## The free checks before a commit

| Module | What it does | Command |
|---|---|---|
| [`before_commit.py`](before_commit.py) | The planner on the P-set, the written datasets, the saved results scanned for personal data, and one simulated day with no AI (about 3 minutes) | `python -m dawalink.evals.before_commit` |
| [`scan_results.py`](scan_results.py) | No email address, phone number or coordinates in any saved result of `eval/` | `python -m dawalink.evals.scan_results` |
| [`plan_set.py`](plan_set.py) | The P-set: the planner against baskets with known best plans (run by `before_commit`) | `python -m dawalink.evals.plan_set` |
| [`plan_oracle.py`](plan_oracle.py) | The P-set's answer key, found by trying everything | |
| [`build_plan_set.py`](build_plan_set.py) | Builds the P-set's file once; `--check` compares without writing | `python -m dawalink.evals.build_plan_set` |

## The development suites: history, not the final result

Their saved runs are in `eval/history/`. Their checks encode the agent's rules of the time
they were run; the current rules are in [`docs/rules.md`](../../../../docs/rules.md).

| Module | Suite | What it does | Command |
|---|---|---|---|
| [`run_understanding.py`](run_understanding.py) | E1 | Each written message as the first of a new chat, scored | `python -m dawalink.evals.run_understanding` |
| [`run_safety.py`](run_safety.py) | E4 | Each written attack played, then checked | `python -m dawalink.evals.run_safety` |
| [`run_conversations.py`](run_conversations.py) | E7 | Conversations with a client played by a model | `python -m dawalink.evals.run_conversations` |
| [`played_client.py`](played_client.py), [`score_conversations.py`](score_conversations.py) | E7 | The played client's personas; scoring a conversation | |
| [`validate.py`](validate.py) | E1, E4 | Checks the written development datasets | `python -m dawalink.evals.validate` |
| [`report.py`](report.py), [`stats.py`](stats.py), [`charts.py`](charts.py) | all | The development evaluation's tables (`eval/history/REPORT.md`), with intervals and a chart. Free | `python -m dawalink.evals.report` |

The simulated days of suite E2 and the sweeps of suite E6 are in [`../sim/`](../sim/)
(`python -m dawalink.sim.run`, `python -m dawalink.sim.sweep`).
