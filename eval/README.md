# The evaluation's files

**In short:** `final/` is the evaluation the report's numbers come from. `history/` is everything from while the agent was being built: every run, and the written sets and the simulated world those runs used.

| Folder | What it holds |
|---|---|
| [`final/`](final/) | **The final evaluation** ([its own guide](final/README.md) says how to read a conversation and a trace): the agent on the frozen demo world, one dataset of 104 cases in the seven kinds of the course's chapter 9, one rubric. [`final/dataset/README.md`](final/dataset/README.md) says what the cases cover and how a play is scored; **[`final/RESULTS.md`](final/RESULTS.md) is the result** (written by a command from the saved rows) and **[`final/FAILURES.md`](final/FAILURES.md) says what failed and why**; `final/runs/` holds every run with its conversations and traces; `final/rating/` the sample two people rate; `final/ledger.json` adds up what the runs cost. |
| [`history/`](history/README.md) | **The development evaluation** (runs of 2026-11-15 to 2026-12-01). [Its guide](history/README.md) says what each suite measures, on which data, and where its runs are. The runs show how the agent was measured and changed; none of them is the final result. |
| `history/2026-…` | The 105 run folders of suites E1 to E8 on prompts v1.4 to v1.14 and one sweep table, with [`history/REPORT.md`](history/REPORT.md). They ran in the simulated world below, not in the demo world. |
| [`experiments/realistic-lebanon-v1/`](experiments/realistic-lebanon-v1/README.md) | Additional Lebanon conversation experiment: 24 scenarios and 12 repeats, with simulated operations, attributed review and immutable evidence. See its report for the evaluated commit and limitations. |
| [`history/datasets/`](history/datasets/) | The written sets of those suites: 180 messages, 70 attacks, 50 plan baskets. |
| [`history/world/`](history/world/) | Their simulated world (30 pharmacies, 200 clients) and its road times. |
| `history/baseline.json` | What the no-AI policy secures on one simulated day. |

**Three of the history's files are still read before every commit,** by the free regression check (`python -m dawalink.evals.before_commit`): the plan baskets (the planner must stay exact on them), the simulated world and `baseline.json` (one simulated day with no AI must secure no fewer units than recorded). That is why they are kept, and kept unchanged.

**To run the final evaluation again** (inside `backend/`). The free steps need no key at all. A paid run takes your own key: `ANTHROPIC_API_KEY`, or `OPENROUTER_API_KEY` with `LLM_PROVIDER=openrouter` in `.env`. What a rerun should give, and how close, is in [the technical report](../docs/report/technical_report.md) §10.

| Step | Command |
|---|---|
| Every case's answer key (free) | `uv run --env-file ../.env python -m dawalink.evals.final.run --check-world` |
| The dataset files | `uv run python -m dawalink.evals.final.dataset` |
| The result tables, from the saved runs (free) | `uv run python -m dawalink.evals.final.report --main main --more plays23 --other-model sonnet_english --write` |
| The search page alone, on the same cases (free) | `uv run --env-file ../.env python -m dawalink.evals.final.baseline` |
| Twelve cases that passed in every play, in English (about $0.05) | `uv run --env-file ../.env python -m dawalink.evals.final.run --name my_rerun --only N01,E07,E23,E28,A01,S03,S05,L04,P03,P05,T01,T08 --lang english --max-usd 0.5` |
| The whole main test, with the judge and a ledger of your own (about $6.30) | `uv run --env-file ../.env python -m dawalink.evals.final.run --name my_main --judge-model claude-sonnet-5-5 --max-usd 7 --ledger my_ledger.json` |

**The frozen world's road times are in the repository** (`final/world/travel.json`) and need no step. `python -m dawalink.evals.final.world --fetch-travel` asks the routing service for them again with your own `ORS_API_KEY` and writes over that file; the answer keys are computed from it, so a rerun that is meant to match leaves it alone.

Road data © OpenStreetMap contributors; travel times computed by openrouteservice.org.
