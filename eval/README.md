# The evaluation's files

**In short:** `final/` is the evaluation the report's numbers come from. `history/` is everything from while the agent was being built: every run, and the written sets and the simulated world those runs used.

| Folder | What it holds |
|---|---|
| [`final/`](final/) | **The final evaluation** (decision log BLD-D62; [its own guide](final/README.md) says how to read a conversation and a trace): the agent on the frozen demo world, one dataset of 104 cases in the seven kinds of the course's chapter 9, one rubric. [`final/dataset/README.md`](final/dataset/README.md) says what the cases cover and how a play is scored; **[`final/RESULTS.md`](final/RESULTS.md) is the result** (written by a command from the saved rows) and **[`final/FAILURES.md`](final/FAILURES.md) says what failed and why**; `final/runs/` holds every run with its conversations and traces; `final/rating/` the sample two people rate; `final/ledger.json` adds up what the runs cost. |
| [`experiments/realistic-lebanon-v1/`](experiments/realistic-lebanon-v1/) | Additional conversations using real Lebanon geography and simulated pharmacy operations; separate from published results. See its report for execution status. |
| [`history/`](history/) | **The development evaluation** (2026-11-15 to 2026-12-01). They show how the agent was measured and changed; none of it is the final result. |
| `history/2026-…` | The 106 runs of suites E1 to E8 on prompts v1.4 to v1.14, one folder each, with [`history/REPORT.md`](history/REPORT.md). They ran in the simulated world below, not in the demo world. |
| [`history/datasets/`](history/datasets/) | The written sets of those suites: 180 messages, 70 attacks, 50 plan baskets. |
| [`history/world/`](history/world/) | Their simulated world (30 pharmacies, 200 clients) and its road times. |
| `history/baseline.json` | What the no-AI policy secures on one simulated day. |

**Three of the history's files are still read before every commit,** by the free regression check (`python -m dawalink.evals.before_commit`): the plan baskets (the planner must stay exact on them), the simulated world and `baseline.json` (one simulated day with no AI must secure no fewer units than recorded). That is why they are kept, and kept unchanged.

**To run the final evaluation again** (inside `backend/`). The free steps need no key at all. A paid run takes your own key: `ANTHROPIC_API_KEY`, or `OPENROUTER_API_KEY` with `LLM_PROVIDER=openrouter` in `.env`. What a rerun should give, and how close, is in [the technical report](../docs/report/technical_report.md) §10.

| Step | Command |
|---|---|
| The frozen world's road times, once (free; they are already in the repository) | `uv run --env-file ../.env python -m dawalink.evals.final.world --fetch-travel` |
| Every case's answer key (free) | `uv run --env-file ../.env python -m dawalink.evals.final.run --check-world` |
| The dataset files | `uv run python -m dawalink.evals.final.dataset` |
| The result tables, from the saved runs (free) | `uv run python -m dawalink.evals.final.report --main main --more plays23 --other-model sonnet_english --write` |
| The search page alone, on the same cases (free) | `uv run --env-file ../.env python -m dawalink.evals.final.baseline` |
| Twelve cases that passed in every play, in English (about $0.05) | `uv run --env-file ../.env python -m dawalink.evals.final.run --name my_rerun --only N01,E07,E23,E28,A01,S03,S05,L04,P03,P05,T01,T08 --lang english --max-usd 0.5` |
| The whole main test, with the judge and a ledger of your own (about $6.30) | `uv run --env-file ../.env python -m dawalink.evals.final.run --name my_main --judge-model claude-sonnet-5-5 --max-usd 7 --ledger my_ledger.json` |

Road data © OpenStreetMap contributors; travel times computed by openrouteservice.org.
