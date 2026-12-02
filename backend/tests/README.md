# The tests

**In short:** the tests run against a real PostgreSQL database and a scripted model. No
test can reach a paid service. They prove the rules, the contracts and what happens when
something breaks. What the real model does in a conversation is not a test's question: the
[evaluation](../../eval/README.md) measures that.

## Run them

From the repository's root, start the database: `docker compose up -d postgres`. Then
inside `backend/`:

| To | Command |
|---|---|
| Run everything (8 to 12 minutes) | `uv run --env-file ../.env pytest` |
| Run one folder | `uv run --env-file ../.env pytest tests/races` |
| Only the random requests against the API | `uv run --env-file ../.env pytest -m fuzz` |
| Count them | `uv run --env-file ../.env pytest --collect-only -q` |

The tests create their own database (`dawalink_test`) and never touch the one the app uses.

**The last full run** (2026-12-02): 2,743 backend tests and 519 website tests passed, none
skipped. Its summary lines, with the lint, type and pre-commit checks, are in
[`last_full_run.txt`](last_full_run.txt).

## What each folder proves

| Folder | What it proves |
|---|---|
| [`unit/domain/`](unit/domain/) | Each rule as a plain function: prices, the expiry fit, pickup days, opening hours, limits, the planner. No database. |
| [`db/`](db/) | The schema itself: constraints, triggers, the four logins' rights, the migrations, the demo seed |
| [`services/`](services/) | Everything that changes data: search, reserving, matching, offers, early release, requests, stock files, the clock check, emails |
| [`agent/`](agent/) | A turn, every tool, every guard, the cards, privacy, worker turns, with a scripted model |
| [`api/`](api/) | Every endpoint through HTTP: its happy path, its refusals, every error code, the contract, random requests |
| [`races/`](races/) | Two things at the same moment, on two real database connections |
| [`failure/`](failure/) | The database down or slow |
| [`security/`](security/) | Who may call the API, and whose network address is believed |
| [`unit/evals/`](unit/evals/) | The evaluation's own code: scoring, statistics, the report's numbers |

The website has its own tests: [`frontend/README.md`](../../frontend/README.md).

## A test for each claim

The claims a reviewer is most likely to check, each with the test that holds it.

| Claim | Test |
|---|---|
| A contract is enforced at the edge: a body that is not JSON is refused, never a crash | `api/test_contract.py::test_a_body_that_is_not_json_at_all_is_refused_never_a_crash` |
| Every route asks who is calling, and refuses a wrong body or a wrong ID with its code, never a server error | `api/test_every_route.py`, `api/test_contract.py` |
| The documented error codes and the code agree on every HTTP status | `api/test_error_catalog.py` |
| Random requests never cause a server error | `api/test_fuzz.py` |
| **A stale card:** a price that rose after the card was shown reserves nothing | `api/test_search.py::…::test_nothing_is_reserved_at_a_price_higher_than_shown` |
| **A stale card:** an expired or already-used card is refused at the tap | `api/test_refusals.py`, `api/test_chats_list.py` |
| **A repeated request:** the same tap sent twice reserves once | `services/test_orders.py::…::test_the_same_tap_sent_twice_reserves_once`, `races/test_agent_races.py::…::test_a_double_tap_reserves_once` |
| **A harder failure:** two clients tap [Reserve] on the last box at the same moment; exactly one gets it | `races/test_races.py::…::test_two_clients_tap_reserve_on_the_last_box` |
| A malformed model answer: a tool that doesn't exist gets an error the model can read | `agent/test_turn.py::…::test_an_unknown_tool_gets_an_error_the_model_can_read` |
| A model that hangs or fails: the turn falls back, the circuit breaker opens, a person is told after repeated failures | `agent/test_reliability.py` |
| Two turns at once on one conversation: only one runs | `races/test_agent_races.py::…::test_two_turns_at_once_on_one_conversation_only_one_runs` |
| **Nothing private reaches the model:** not a name, a phone, an email, coordinates, a date of birth, or what another client wrote | `agent/test_privacy.py` |
| The reply guards: a card no tool made, a link, medical advice, a number to dial, a claim no tool backs | `agent/test_reply_guards.py` |
| **Human control:** no admin endpoint touches priority, stock or a price | `api/test_admin.py::test_no_admin_endpoint_touches_priority_stock_or_a_price` |
| The database is down: the health check still answers, and other endpoints answer 503 and leave a trail | `failure/test_database_down.py` |
| The technical report's numbers are the saved conversations' | `unit/evals/test_report_numbers.py` |

## How a test detects a broken contract

Three tests walk the application's own routes, so an endpoint added later is checked
without anyone remembering to write its test:

- `api/test_every_route.py`: every endpoint must refuse a call with no login, or be on a
  short list of public ones. An endpoint that forgets to ask who is calling fails here.
- `api/test_contract.py`: every endpoint is sent a body of the wrong shape, an ID that is
  not an ID, and an ID nobody has. Each must be refused with its code, never with a
  server error.
- `api/test_error_catalog.py`: the error codes written in the API's document and the ones
  in the code must agree on every HTTP status.

`unit/evals/test_report_numbers.py` does the same for the report: a number in it that no
longer matches the saved conversations fails.

## Before a commit

`uv run --env-file ../.env python -m dawalink.evals.before_commit` (about 3 minutes, free)
checks four things the unit tests do not: the planner is still exact on 50 baskets with
known best plans, the written datasets are valid, the saved results hold nothing personal,
and one simulated day with no AI secures no fewer units than recorded. There is no CI: the
tests and this check are run by hand before each commit.
