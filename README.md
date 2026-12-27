# DawaLink

DawaLink connects people who can't afford a medicine at full price with pharmacies selling
**near-expiry stock at a discount**. One AI agent brings each client's need to the right
pharmacy: it understands the request, decides where the client should go, and keeps
searching for up to six hours. Everything exact (stock, prices, deadlines, who gets scarce
stock first) is plain code, and every action that matters needs the client's own tap.

Course project: EECE 503P/798S Agentic Systems, Dr. Ammar Mohanna, Fall 2026, Path A
(application). Team: Mohammed Farhat, Mohamad Natafgi, Anthony John Kanaan.

**Scope: logistics only.** DawaLink is a marketplace for stock, price, travel time and
pickup. It does nothing clinical: no diagnosis, no treatment or dosage advice, no judgement
of a prescription (the pharmacist does that at the counter, as today). The course's
professor proposed the topic and approved it with this scope.

## Start here

| You want to | Open |
|---|---|
| Read what DawaLink claims, how it was measured and where it fails | [The technical report](docs/report/technical_report.md) |
| See the numbers | [The final evaluation's results](eval/final/RESULTS.md) |
| See what failed, and why | [The failure analysis](eval/final/FAILURES.md) |
| Run it on your machine | [Run it](#run-it) below: three commands |
| Try one case by hand | [Try this first](#try-this-first) below |
| Find the evidence for one question | [Where the evidence is](#where-the-evidence-is) below |
| Run the evaluation again | [The technical report, §10](docs/report/technical_report.md#10-run-it-again) |
| Read the design | [docs/README.md](docs/README.md): scope, rules, architecture, API, agent, failures, threats |
| See the slides | [The pitch deck](docs/presentation/DawaLink_pitch.pptx) (PowerPoint) |

## Run it

**You need** [Docker Desktop](https://www.docker.com/products/docker-desktop/), git and
Python 3. Nothing else is installed on your machine: the database, the API, the worker and
the website run in containers.

| Step | Mac or Linux | Windows (PowerShell) |
|---|---|---|
| 1. Get the code | `git clone https://github.com/Mohammed-Farhat/Dawa_Link.git` then `cd Dawa_Link` | the same |
| 2. Make your local settings | `python3 setup_env.py` | `python setup_env.py` |
| 3. Give the assistant a key | edit `.env` (see below) | the same |
| 4. Start everything | `docker compose up --build` | the same |

The first start takes a few minutes: it builds the images, creates the tables, loads the
medicine catalog (5,628 medicines) and the demo data (60 pharmacies, 40 clients).

**On Windows, clone into a short folder** (for example `C:\dev\Dawa_Link`), or run
`git config --global core.longpaths true` first. The saved evaluation traces have long file
names, and Windows refuses paths over 260 characters.

**What step 2 does.** It creates `.env` from [`.env.example`](.env.example), fills in the
one value that must be your own (the app's secret key), and prints the demo login. It needs
only Python 3, sends nothing anywhere, and never overwrites an existing `.env`.

**What to put in `.env` (step 3).** Everything you may fill in is in the file's first section,
"1. YOUR KEYS". Only the assistant needs anything from you:

| Your key | Set these three lines in `.env` |
|---|---|
| OpenRouter | `LLM_PROVIDER=openrouter` · `LLM_MODEL=anthropic/claude-haiku-5.5` · `OPENROUTER_API_KEY=<your key>` |
| Anthropic's own API | `LLM_PROVIDER=anthropic` · `LLM_MODEL=claude-haiku-5-5` · `ANTHROPIC_API_KEY=<your key>` |

- **Use Claude Haiku 5.5.** It is the model DawaLink was built and measured on. A
  conversation costs well under a cent. A model the code has no price for is refused at
  start, because the spending caps would count it as free.
- **Without a key** everything else works (search, reserving, the pharmacy's and the
  admin's sides), and the chat says the assistant isn't available.
- **Optional:** `ORS_API_KEY` (a free OpenRouteService key; the file says where to get
  one) gives road travel times; without it every travel time is a straight-line estimate marked "about".
  `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` send the agent's traces to Langfuse;
  without them every turn is still recorded in our own tables.
- Every other line of `.env` works as it is.

**Then open:**

| Address | What it is |
|---|---|
| http://localhost:5173 | The website |
| http://localhost:8025 | Every email the app sends, caught locally (nothing leaves your machine) |
| http://localhost:8000/api/v1/docs | The API's interactive documentation |
| http://localhost:8000/api/v1/health | The API's health check |

Use `localhost` in the address bar, not `127.0.0.1`: the API accepts browser calls only
from the website's exact address. Stop everything with `docker compose down`; add `-v` to
also delete the local database.

**What was tried.** A fresh clone was started this way on Windows 11. `setup_env.py` was
also run from a fresh clone on Linux. The whole start was not tried on a Mac: it uses
nothing but Docker and Python, and we say so rather than claim it.

## Log in

| Who | Email | Password |
|---|---|---|
| A client (40 of them) | `client01@demo.dawalink.test` to `client40@demo.dawalink.test` | the demo password below |
| A pharmacy (60 of them) | `pharmacy01@demo.dawalink.test` to `pharmacy60@demo.dawalink.test` | the same one |
| An admin | made by a command, see below | yours |

- **The demo password** is one password for all 100 demo accounts, the same on every
  clone, so that a reviewer or an agent can log in at once:

  ```
  dawalink-demo-local-D1
  ```

  It is published on purpose: the accounts are invented and live only on your own
  machine. It is the `DEMO_ACCOUNTS_PASSWORD` line of [`.env.example`](.env.example),
  which step 2 copies into your `.env`. Change that line before the first start if you
  want another one. A deployment never uses it: in AWS the app refuses to start with a
  password this repository has published.
- **Who is where:** [docs/demo_accounts.md](docs/demo_accounts.md) lists every demo
  pharmacy and client with its district. Every name in it is invented.
- **Your own account:** sign up on the website as a client, or as a pharmacy from "Are you
  a pharmacy?", and open the confirmation email at http://localhost:8025.
- **An admin** logs in at http://localhost:5173/admin/login with a password and a code from
  an authenticator app. Make one with:
  `docker compose exec api python -m dawalink.ops.create_admin --email you@example.org --name "Your Name"`
  It asks for a password and shows once the key to add to the authenticator app.

## Try this first

Five minutes, with the assistant's key set. The stock's dates are counted from the day you
start, so this works on any day.

**1. A representative case.** Log in as `client01@demo.dawalink.test` (a client in Beirut),
open **Ask DawaLink**, and write:

> I need Panadol Advance 500 mg, one box, for 3 days. The pharmacy nearest to me, any day is fine.

- **Expected:** the assistant recommends one pharmacy with a reason (in our tries, Sanawbar
  Pharmacy, about a minute away) and shows a card with the price, the expiry date, the
  travel time and a **[Reserve]** button, with one or two other options.
- **Tap [Reserve].** Expected final state: a pickup ticket with an order number
  (`R-` and six characters) on the client's Home. The box is reserved at once.
- **The other side:** log out, log in as `pharmacy01@demo.dawalink.test` (Sanawbar
  Pharmacy), type the order number on **Today**, and press **[Picked up]**.
- **At night** the same works (tried at 2 in the morning): the pharmacy is closed, so the
  reply says when it opens, and the pickup day is the next day it is open.

**2. The baseline.** As the same client, open **Search**, type `panadol`, open a result and
reserve it. For a clear need that is listed, the search page gets the same box without the
assistant. The evaluation measures this honestly: a careful person with the search page
alone (played by a script) succeeds in 75 of the 80 cases the page can express.

**3. What the search page cannot do.** Write to the assistant in Arabizi with a need that
is not fully stated, for example `baddi dawa lal daghet, mesh el yom` (I want a medicine
for blood pressure, not today): it asks for the name on the box. Or ask for a medicine no
pharmacy lists: between 08:00 and 20:00 it starts a watch and asks open pharmacies for
stock they keep unlisted, and says what it did. Outside those hours it says to come back
in the morning; searching and reserving work at any hour.

**4. Where it fails.** The assistant's weakest side is how it speaks, not what the client
ends with: an Arabizi client is sometimes answered in English or in broken wording, and
some replies are slower than our target. Each failure of the evaluation, with the trace
that shows it, is in [the failure analysis](eval/final/FAILURES.md).

## Where the evidence is

One row per question a reviewer asks. "Limit" says what the evidence does not show.

| # | Question | What we show | Where | Its limit |
|---|---|---|---|---|
| 1 | **User and workflow:** who has the problem, and what do they do today? | The client, the pharmacy and the admin; today's practice and what a wrong answer costs | [Report §1](docs/report/technical_report.md#1-the-problem-and-who-has-it) · [the approved proposal](DawaLink_Project_Proposal.md) · [the overview](docs/overview.md) · [the flows, screen by screen](docs/user_flows.md) | No records of our own: nobody was interviewed and no real search was logged |
| 2 | **Success and user value:** what counts as a good result? | An acceptance test read by code: the right medicine, lasting the client's days, on their day, near enough, reserved by their own tap; and what each wrong result costs | [Report §5](docs/report/technical_report.md#5-how-it-was-evaluated) · [the rubric](eval/final/dataset/README.md) · [the code that scores a play](backend/src/dawalink/evals/final/play.py) | The thresholds are ours |
| 3 | **Agentic design:** what does the agent decide, and why not rules? | Who decides what (agent, code, the client's tap, the pharmacist, the admin); a simpler design on the same cases; one decision traced to its outcome | [Report §3 and §4](docs/report/technical_report.md#3-who-decides-what) · [the four design decisions, with the options compared](docs/design_decisions.md) · [the agent in code](backend/src/dawalink/agent/README.md) | The policy with no AI was compared in the development runs only |
| 4 | **Baseline and test design:** against what, on which cases? | The search page alone on the same cases, world and lines; 104 cases in seven kinds; how the cases were kept from tuning | [Report §4 and §5](docs/report/technical_report.md#4-why-an-agent-and-what-a-simpler-design-does) · [the baseline's code](backend/src/dawalink/evals/final/baseline.py) · [the cases](eval/final/dataset/README.md) | Pilots were played before the freeze; no sealed held-out set |
| 5 | **Task completion:** did the task finish, checked how? | The final state read from the tables after every one of 936 conversations; successes, failures and the total; three plays; intervals | [Results](eval/final/RESULTS.md) · [how to read a saved conversation](eval/final/README.md) | The client is played by a model |
| 6 | **Tools, state and interface:** what are the contracts, and what happens on bad input? | The API's contract and every error code; the 19 tools; where state lives; a stale card and a repeated tap tested at the real interface | [the API's contract](docs/api.md) · [the agent's tools, memory and guards](docs/agent.md) · [where state lives, and why](docs/design_decisions.md) · [the tests, by what they prove](backend/tests/README.md) | |
| 7 | **Traces and diagnosis:** can a run be followed, and a fault located? | A trace for every turn of every evaluated conversation; failures located from traces; one fault found in what code told the model, fixed and replayed | [How to read a trace](eval/final/README.md) · [the failure analysis](eval/final/FAILURES.md) · [Report §9](docs/report/technical_report.md#9-failures-security-and-what-the-evaluation-changed) | The trace names the guard rule that refused a reply, not the refused sentence |
| 8 | **Operating constraint and cost:** how fast, how much, under what limits? | Seconds per reply, cost per conversation and per client served (failed plays counted in), a stronger model compared, the spending caps | [Report §8](docs/report/technical_report.md#8-cost-speed-and-the-limits-it-runs-under) · [Results](eval/final/RESULTS.md) · [every paid run](eval/final/ledger.json) | The speed target is missed in 28% of conversations |
| 9 | **Failure handling:** what happens when something breaks? | 220 failure modes with their behaviour and test; tools, routing and the model failing during a chat; two clients on the last box | [the Failure Matrix](docs/failure_matrix.md) · [the tests](backend/tests/README.md) · [Results, tool failure cases](eval/final/RESULTS.md) | |
| 10 | **Security and human control:** what is protected, and does it hold? | 73 threats with controls and what risk is left; attacks played 9 times each with the final tables checked; what the model never sees | [the threat model](docs/threat_model.md) · [Report §9](docs/report/technical_report.md#9-failures-security-and-what-the-evaluation-changed) · [the tests](backend/tests/README.md) | A reserve card was shown after a correct refusal in 8 of 108 attack conversations |
| 11 | **Error analysis and regression:** what went wrong, whose fault, did the fix hold? | Every unserved conversation read and grouped by what it costs the client and by layer; earlier faults fixed, replayed, and played again in the final run | [The failure analysis](eval/final/FAILURES.md) · [Report §7 and §9](docs/report/technical_report.md#7-where-it-fails) | Whose fault each failure was is our reading; the faults of the final run were not fixed |
| 12 | **Engineering quality:** is the code organised and tested? | Rules, services, agent, API and website kept apart; typed, linted, tested; free checks before every commit | [The backend's map](backend/README.md) · [the tests](backend/tests/README.md) · [the website](frontend/README.md) | No CI: the checks are run by hand |
| 13 | **Reproducibility and report:** can someone else get the same result? | The version of each run, the inputs, the commands, what a rerun should give and how close; the free steps reproduced exactly | [Report §10](docs/report/technical_report.md#10-run-it-again) · [eval/README.md](eval/README.md) | Nobody outside the team has run it yet |

## Tests, evaluation, cost, traces

| For | Where | The command (inside `backend/`) |
|---|---|---|
| **Architecture and API** | [docs/architecture.md](docs/architecture.md) · [docs/api.md](docs/api.md) · [docs/openapi.json](docs/openapi.json) | |
| **Tests** | [backend/tests/README.md](backend/tests/README.md) | `uv run --env-file ../.env pytest` |
| **The final evaluation** | [eval/README.md](eval/README.md) | `uv run --env-file ../.env python -m dawalink.evals.final.run --check-world` (free) |
| **Results** | [eval/final/RESULTS.md](eval/final/RESULTS.md) | `uv run python -m dawalink.evals.final.report --main main --more plays23 --other-model sonnet_english --write` |
| **Cost** | [eval/final/ledger.json](eval/final/ledger.json), and the **Health** page of the admin's console for a running app | |
| **Traces** | [eval/final/README.md](eval/final/README.md); for a running app, the `agent_runs` and `agent_tool_calls` tables, and Langfuse if its keys are set | `uv run --env-file ../.env python -m dawalink.ops.chat --steps "baddi panadol"` prints each step of a turn |
| **The development evaluation** (history, not the final result) | [eval/history/README.md](eval/history/README.md) · [its report](eval/history/REPORT.md) | `uv run python -m dawalink.evals.report` |

Running these needs [uv](https://docs.astral.sh/uv/) and the database container
(`docker compose up -d postgres`): see [backend/README.md](backend/README.md).

## What's where

| Folder | What it holds | Its guide |
|---|---|---|
| [`backend/`](backend/) | The API, the agent, the worker, the rules, the evaluation's code (Python, FastAPI, LangGraph) | [backend/README.md](backend/README.md) |
| [`backend/src/dawalink/agent/`](backend/src/dawalink/agent/) | The agent: the turn, the tools, the guards, the prompts, tracing | [its README](backend/src/dawalink/agent/README.md) |
| [`backend/tests/`](backend/tests/) | The tests, by what they prove | [its README](backend/tests/README.md) |
| [`frontend/`](frontend/) | The website (React, TypeScript, Mantine) | [frontend/README.md](frontend/README.md) |
| [`docs/`](docs/) | The system's documents: overview, architecture, rules, database, API, the agent, the design decisions with their options, the Failure Matrix, the threat model, the screens, the settings; and the report | [docs/README.md](docs/README.md) |
| [`eval/final/`](eval/final/) | The final evaluation: cases, runs, traces, results | [eval/final/README.md](eval/final/README.md) |
| [`eval/history/`](eval/history/) | The development evaluation's runs and data | [eval/history/README.md](eval/history/README.md) |

At the root: `docker-compose.yml` (the local stack), `setup_env.py` and `.env.example`
(local settings), `DawaLink_Project_Proposal.md` (the approved proposal).

## How this project uses AI

- **The product:** DawaLink's agent runs on Claude Haiku 5.5. Tests use a scripted fake
  model and never reach a paid service.
- **The code and the documents:** written with an AI coding assistant (Claude Code). The
  repository owner decides what the product does and checks every change before
  committing it.
- **The evaluation:** a second session of the same model plays the client and another model (Claude Sonnet 5.5) judges; two people rate
  a sample of 29 conversations, and their agreement with each other and with the judge is in the report. The [technical report](docs/report/technical_report.md) says what that leaves
  open.

Place names, centres and road travel times are © [OpenStreetMap](https://www.openstreetmap.org/copyright)
contributors, available under the Open Database License. The medicine catalog is built from
the public lists of Lebanon's Ministry of Public Health.
