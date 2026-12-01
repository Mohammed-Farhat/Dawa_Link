# The evaluation's files

**In short:** `final/` is the evaluation the report's numbers come from. `history/` is every run made while the agent was being built. The rest is what the free regression checks read.

| Folder | What it holds |
|---|---|
| [`final/`](final/) | **The final evaluation** (decision log BLD-D62): the agent on the frozen demo world, one dataset of 104 cases in the seven kinds of the course's chapter 9, one rubric. [`final/dataset/README.md`](final/dataset/README.md) says what the cases cover and how a play is scored; `final/runs/` holds every run with its conversations and traces; `final/ledger.json` adds up what the runs cost. |
| [`history/`](history/) | **The development runs** (2026-11-15 to 2026-12-01): 107 runs of suites E1 to E8 on prompts v1.4 to v1.14, with [`history/REPORT.md`](history/REPORT.md). They show how the agent was measured and changed; none of them is the final result. They ran in the simulated world of `world/`, not in the demo world. |
| `datasets/` | The written sets of the development suites: 180 messages, 70 attacks, 50 plan baskets. The planner is still checked against the baskets before every commit. |
| `world/` | The simulated world of the development suites (30 pharmacies, 200 clients) and its road times. |
| `baseline.json` | What the no-AI policy secures on one simulated day: the free check that a change broke nothing. |

**To run the final evaluation again** (inside `backend/`, with your own `ANTHROPIC_API_KEY` in `.env`):

| Step | Command |
|---|---|
| The frozen world's road times, once (free; they are already in the repository) | `uv run --env-file ../.env python -m dawalink.evals.final.world --fetch-travel` |
| Every case's answer key (free) | `uv run --env-file ../.env python -m dawalink.evals.final.run --check-world` |
| The dataset files | `uv run python -m dawalink.evals.final.dataset` |
| A paid run, with a hard limit | `uv run --env-file ../.env python -m dawalink.evals.final.run --name <name> --model claude-haiku-5-5 --judge-model claude-sonnet-5-5 --max-usd 6` |

Road data © OpenStreetMap contributors; travel times computed by openrouteservice.org.
