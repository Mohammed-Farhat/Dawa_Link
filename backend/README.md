# The backend

**In short:** one Python package, `src/dawalink/`, holds the rules, the services, the agent,
the API, the worker and the evaluation's code. The same image runs as the API and as the
worker. Python 3.12, FastAPI, SQLAlchemy 2.0 on PostgreSQL 16, LangGraph for the agent's
turn, [uv](https://docs.astral.sh/uv/) for the dependencies.

The design is in [`docs/02_architecture.md`](../docs/02_architecture.md); this page says
where each part is in the code.

## The code, by responsibility

Each layer only calls the ones below it.

| Package | What it is responsible for | Read first |
|---|---|---|
| [`domain/`](src/dawalink/domain/) | **The rules as plain functions,** with no database and no network: prices, the expiry fit, pickup days, opening hours, limits, state machines, the planner. Every number of the product lives in `numbers.py`. | `numbers.py`, `expiry.py`, `pickup.py`, `planning.py` |
| [`db/`](src/dawalink/db/) | The tables (`models/`), the four database logins (`roles.py`), sessions | `models/` |
| [`services/`](src/dawalink/services/) | **Everything that changes data,** one module per subject: search, reserving, the counter, watches and matching, offers, early release, requests, inventory, accounts, the clock check. A service never commits: its caller owns the transaction. | `search.py`, `orders.py`, `proposals.py`, `matching.py` |
| [`agent/`](src/dawalink/agent/) | **The agent:** the turn, the tools, the guards, the prompts, the models, tracing | [its README](src/dawalink/agent/README.md) |
| [`api/`](src/dawalink/api/) | The HTTP API: routes, schemas, errors, limits, the chat's stream | `main.py`, `routes/` |
| [`worker/`](src/dawalink/worker/) | The background loops: the clock check (deadlines stored on rows; no jobs table), agent turns for events, emails | `loop.py` |
| [`catalog/`](src/dawalink/catalog/) | Building the medicine catalog from the Ministry's lists | `importer.py` |
| [`ops/`](src/dawalink/ops/) | Commands run by hand: prepare the database, seed the demo world, create an admin, talk to the agent from a terminal | `prepare_db.py`, `seed_demo.py`, `chat.py` |
| [`evals/`](src/dawalink/evals/) | The evaluation's code. `final/` is the final evaluation; `scenarios/` is the engine it plays on; the rest are the development suites | [`eval/README.md`](../eval/README.md) |
| [`sim/`](src/dawalink/sim/) | The development evaluation's simulated days | |
| `config.py`, `routing.py`, [`observability/`](src/dawalink/observability/) | Settings read from the environment; road travel times; logging | |

**Configuration is kept apart from code:** every setting is read from the environment in
`config.py` (the file [`.env.example`](../.env.example) lists them), and every product
number is in `domain/numbers.py`, each with the ID it has in
[`docs/04_domain_rules.md`](../docs/04_domain_rules.md) §5.

## A client's route through the code

The main workflow, "a client asks the assistant for a medicine and reserves it":

| Step | What happens | Where |
|---|---|---|
| 1 | The website posts the client's message | `api/routes/conversations.py` |
| 2 | The message is cleaned of personal details and stored; a turn starts | `agent/chat.py`, `agent/guards/redact.py` |
| 3 | The turn runs: load the context, check the input, the model calls tools, check the reply, save | `agent/turn.py` |
| 4 | A tool searches: the boxes that fit the client's days and day, with road times | `agent/tools/read.py` → `services/search.py` → `domain/expiry.py`, `domain/pickup.py` |
| 5 | A tool makes a card: a stored proposal with the facts shown | `agent/tools/propose.py` → `services/proposals.py` |
| 6 | The client taps [Reserve]: the website sends the card's ID, and the API checks everything again (stock, price, limits, the fit) before it reserves | `api/routes/conversations.py` → `services/proposals.py` → `services/orders.py` |
| 7 | The pharmacy types the order number and presses [Picked up] | `api/routes/pharmacy.py` → `services/counter.py` |

**The agent never reserves.** Its tools can search, make cards, start a watch, ask a
pharmacy and hand over to a person; only step 6, the client's tap, creates an order.

## Commands

Start the database first, from the repository's root: `docker compose up -d postgres`.
Then, inside `backend/`:

| Task | Command |
|---|---|
| Install | `uv sync` |
| Tests ([what they prove](tests/README.md)) | `uv run --env-file ../.env pytest` |
| Lint and format | `uv run ruff check .` and `uv run ruff format .` |
| Type check | `uv run mypy` |
| The free checks before a commit (about 3 minutes) | `uv run --env-file ../.env python -m dawalink.evals.before_commit` |
| Run the API | `uv run --env-file ../.env uvicorn dawalink.api.main:create_app --factory --reload` |
| Run the worker | `uv run --env-file ../.env python -m dawalink.worker` |
| Talk to the agent as a demo client (uses the model in `.env`; `--steps` prints every step of the turn) | `uv run --env-file ../.env python -m dawalink.ops.chat "baddi panadol"` |
| Prepare the database (logins, tables, catalog, demo data) | `uv run --env-file ../.env python -m dawalink.ops.prepare_db` |
| Create an admin | `uv run --env-file ../.env python -m dawalink.ops.create_admin --email you@example.org --name "Your Name"` |
| Write the demo accounts' page again | `uv run python -m dawalink.ops.seed_demo --list` |
| Re-export the API's description | `uv run python -m dawalink.ops.export_openapi ../docs/openapi.json` |

The API's contract is [`docs/06_api.md`](../docs/06_api.md); the machine-readable
description is [`docs/openapi.json`](../docs/openapi.json), and a running API shows it at
http://localhost:8000/api/v1/docs.

## The data files

| File | What it is |
|---|---|
| `data/moph/catalog.csv`, `catalog.json` | **The medicine catalog:** 5,628 medicines, built from the public price list of Lebanon's Ministry of Public Health (the list of 2026-11-11), its drug database and its list of medicines sold without a prescription. In the repository, so a clone starts with nothing to download. The Ministry's own files are not. |
| `data/catalog_overrides.toml` | The team's own rules for the catalog: which medicines are controlled (hidden entirely), and corrections |
| `data/districts.csv`, `data/areas.csv` | The 26 districts, and the neighbourhoods and towns a client can name, written by hand with the ways people spell them |
| `data/areas_osm.csv` | 1,733 towns and villages with their centres, generated from OpenStreetMap. Never edited by hand. |

**To build the catalog again from a newer list** (the dates are on the Ministry's
[price list page](https://www.moph.gov.lb/en/DynamicPages/index/3/37424/drugs-public-price-list-)):

| Step | Command |
|---|---|
| 1. Download the price list and the database pages (about 5 minutes) | `uv run python -m dawalink.ops.fetch_moph --date 2026-11-11` |
| 2. Download the list of medicines sold without a prescription | `uv run python -m dawalink.ops.fetch_otc_list` |
| 3. Join them into `data/moph/catalog.csv` | `uv run python -m dawalink.ops.build_catalog` |
| 4. Load them | `uv run --env-file ../.env python -m dawalink.ops.import_catalog` |

**To build the places again:** `uv run python -m dawalink.ops.fetch_osm_places`, then
`uv run python -m dawalink.ops.build_areas`.

Place names and centres are © [OpenStreetMap](https://www.openstreetmap.org/copyright)
contributors, available under the Open Database License.
