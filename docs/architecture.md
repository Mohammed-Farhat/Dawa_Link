# DawaLink: architecture and tech stack

The high-level view of how DawaLink is built: the stack and why, the components and how they talk, the agent's place, the data, the API's areas, the repository's layout and how it runs.

## In short

- **One Python backend** (FastAPI) serves the API and runs the agent's chat turns; the **same image** runs as a **worker** that acts on deadlines stored on the rows (the clock check), runs the agent's turns for events and sends the emails. **PostgreSQL** holds everything, the agent's conversations included. The **website** is React and TypeScript.
- **The agent** is one LangGraph graph per turn, stateless between turns, with **19 tools plus `reply`**. Tools read, propose cards, or act within bounds; **only a client's tap on a card reserves**, and the API checks the card again at the tap.
- **The model** is Claude Haiku 5.5, through Anthropic's API or through OpenRouter as a second door to the same model; a scripted model in tests; Ollama as an offline spare.
- **Routing** is OpenRouteService (road times by car and on foot), cached for 24 hours, with a straight-line estimate when there is no key or the service is down. **Coordinates never reach the model.**
- **It runs locally with Docker Compose** (database, API, worker, website, a local mailbox). It is not deployed; §7 describes the designed deployment.

The details live in their own documents:
- the rules and every number: [rules.md](rules.md)
- database: [database.md](database.md)
- API: [api.md](api.md)
- agent: [agent.md](agent.md)
- running it and its settings: [configuration.md](configuration.md)
- the design decisions with their options: [design_decisions.md](design_decisions.md)
- the code, by responsibility: [`../backend/README.md`](../backend/README.md)

---

## 1. Decisions and why

The backend, the agent, the evaluation and the commands are Python; only the browser UI is TypeScript.

| Layer | Choice | Why | Rejected |
|---|---|---|---|
| Backend | **Python 3.12, FastAPI, Pydantic v2** | Typed schemas are the API contract; OpenAPI generated automatically | NestJS, Django (heavier) |
| Env and packages | **uv** + lockfile | Reproducible installs | pip without a lockfile |
| Database | **PostgreSQL 16, SQLAlchemy 2.1 (sync, psycopg 3), Alembic** | Row locks for stock; advisory locks for matching; versioned migrations | Async SQLAlchemy, MongoDB |
| LLM | **Claude Haiku 5.5** (`claude-haiku-5-5`) through Anthropic's API, or the same model through **OpenRouter** (`LLM_PROVIDER=openrouter`, `anthropic/claude-haiku-5.5`): the same client class at another address. **Tests:** a scripted model, so no test reaches a paid service. **Offline spare:** Ollama `qwen2.5:7b`, too small to judge the agent. The provider and model are settings; a Claude model the code has no price for is refused at start, because the spending caps would count it as free (Ollama is not priced). | Haiku is the model the agent was built and measured on. **Compared with Claude Sonnet 5.5** on 53 cases in English, on the outcome only: Sonnet served 50, Haiku 52, at about 15 times the cost ([`../eval/final/RESULTS.md`](../eval/final/RESULTS.md)). | A larger model by default (no gain in outcome on those cases) |
| Agent | **LangGraph, stateless per turn**, with our own small model interface (`agent/llm/`: Anthropic's SDK for the Claude models; plain HTTP for Ollama) | An explicit, traceable graph (guards, tool loop, fallback). Conversations live in our tables ([design_decisions.md](design_decisions.md), ADR-001). **One agent, two modes:** assistant and sourcing (ADR-002). Our own interface gives direct control of what Claude models need (the effort setting, no sampling settings, thinking blocks returned unchanged, the refusal stop reason, cache tokens for the cost). | LangChain chat models; Strands; no framework |
| Background work | **Worker** running one **clock check** loop (every 5 s, N-26) that reads the deadlines stored on the rows, and the agent's turns in a loop of their own beside it | Offer and reservation expiry, search windows, matching, reminders, agent turns for decision events, email. **No jobs table:** nothing can get stuck, and the simulation just advances the clock (rules.md R-T10). A slow model never delays an offer's expiry. | Jobs table; Celery + Redis |
| Email | **An outbox table;** the worker sends each email over SMTP (locally to Mailpit, which catches every email) | Retries; templates only | Sending email directly from the app |
| Frontend | **React + TypeScript (Vite), Mantine, TanStack Query, React Router**, types and client generated from the OpenAPI description (`openapi-typescript`, `openapi-fetch`) | Role portals + a chat that renders cards + request pages | Streamlit, Next.js |
| Chat transport | **SSE** for a chat reply (15 s heartbeat) + **polling every 3 s** (N-28) for new messages and cards posted by the worker | Fast-feeling replies; simple, reliable updates | WebSockets |
| Auth | **Server-side sessions:** an opaque random token sent in the `Authorization` header and kept in the browser's `localStorage`; its hash in a `sessions` table; argon2id passwords; a common-password list; role and ownership checks; rate limits (per minute in memory, the ones that must survive a restart counted in the database); email verification. **Admins also use TOTP** (`pyotp`, [threat_model.md](threat_model.md) TM-D8). "Forgot my password" by an emailed link (rules.md R-AU9), and "Delete my account" for clients (R-AU10). One module knows how a login works (`services/auth.py`). | Less code than JWT + refresh tokens; logout and suspension take effect instantly. The website and the API are two separate origins, so the token is a header, not a cookie, and the API uses CORS for the website's address only. | JWT + refresh rotation; a cookie |
| Files | **No file storage.** Uploads are processed in memory and discarded. | Smaller attack surface | A private bucket |
| **Routing** | **OpenRouteService** (API key; built on OpenStreetMap data, attribution shown): road travel time **by car and on foot**; code works out the best visiting order for plans from those times (`domain/planning.py`, `best_route`). Cached 24 h (N-43); **a straight-line estimate**, marked "about", when it fails or when no key is set (rules.md R-RT). | Real routes; open data | Google Maps (paid; its terms restrict storing travel times), straight-line only (not a real route) |
| **Maps (browser)** | **Leaflet + OpenStreetMap tiles**: the pharmacy pins itself at registration; a client can put a pin on a map; the map's code is downloaded only after a tap | Free and open; drawn in the browser, so nothing goes to the AI | Google Maps |
| LLM tracing | **Langfuse** when its keys are set, plus the app's own `agent_runs` and `agent_tool_calls` tables for every turn | Traces, tokens, cost, prompt versions; the tables work with no outside service | LangSmith |
| Logs | **structlog**, JSON lines on stdout | One request and trace ID across API, worker and agent; an error of the database or of a schema is logged by its kind and place, never with its message | none |
| Quality | **ruff, mypy (strict), pytest** + Schemathesis for random requests against the API; oxlint, Vitest + Testing Library + axe for the website. Run by hand: there is no CI. | Standard | none |
| Runs on | **Docker Compose** (PostgreSQL, a one-off database step, API, worker, website, Mailpit) + Ollama on the host if wanted | One command: `docker compose up --build` | none |

---

## 2. System overview

**As it runs** (`docker-compose.yml`; every port is bound to the local machine only):

```mermaid
flowchart LR
    subgraph Users
        C[Client]
        P[Pharmacist]
        A[Admin]
    end
    WEB[web · nginx<br/>React build · :5173]
    API[api · FastAPI · :8000<br/>REST · SSE chat · assistant turns · taps]
    PREP[prepare-db · once<br/>logins · migrations · catalog · demo data]
    DB[(postgres · PostgreSQL 16 · :5433<br/>data · deadlines · outbox · conversations)]
    W[worker: clock check + agent turns<br/>expiries · windows · matching · decision turns · email]
    MAIL[(mailpit · :8025<br/>catches every email)]
    LLM[(LLM: Claude Haiku 5.5<br/>Anthropic or OpenRouter · Ollama)]
    LF[(Langfuse, optional)]
    ORS[(Routing: OpenRouteService, optional)]

    C & P & A --> WEB
    C & P & A -- "Authorization header · CORS" --> API
    PREP --> DB
    API --> DB
    API -- chat turns --> LLM
    W --> DB
    W -- request & decision turns --> LLM
    W -- SMTP --> MAIL
    API & W -. traces .-> LF
    API & W -- travel times --> ORS
```

The website and the API are two origins: the browser loads the website from `web` and calls the API at its own address. `prepare-db` runs once before the API and the worker start, and is the only container with the database's master and migrator logins; the API has the app's login, and the worker also has the retention login it uses to delete what has passed its retention time ([database.md](database.md) §7).

**Where agent turns run** ([design_decisions.md](design_decisions.md), ADR-001, ADR-002):

| Trigger | Runs in | LLM? |
|---|---|---|
| Client chat message | API (streamed over SSE) | ✅ |
| Request started; client message in a request thread | Worker (the conversation is marked `pending_turn_at`; the page updates by polling) | ✅ |
| **Decision event:** a reservation marked not available, early release unfulfilled, the 1-hour-left window check, unticked items after a group reserve, a change the client accepted | Worker | ✅ |
| **Informational event:** reserved, picked up, expired, cancelled, offer, closed (a team reply is stored as a message from the team) | API or worker posts a **template card** | ❌ |

- **One turn at a time per conversation** (a turn lease on the conversation row). The worker runs a few turns at once, each on another conversation.
- **A chat the DawaLink team holds runs no turn** (after a team reply, until the case is closed, the client starts a new chat, or N-55 has passed; rules.md SM-9): the client's messages there are the team's.
- **Allocation of scarce stock** (matching) is **pure code**, first come, first served (rules.md R-PRI, ADR-003).
- **Search-page reservations never trigger agent turns** (keeps the baseline agent-free, rules.md R-AG5).

**Domain core (pure Python, no I/O):** state machines, pickup deadlines and reminders, pricing, zones, request hours, the allocator, and the `plan_basket` optimizer. All are unit-tested without a database or LLM, using an injected clock. Every number lives in `domain/numbers.py`, with its ID in [rules.md](rules.md) §5.

---

## 3. The agent (high level; full spec in [agent.md](agent.md))

### 3.1 Graph (the same for both modes)

The nodes are those of `agent/turn.py`: `load_context → guard_input → agent ⇄ tools → guard_output → save`, plus `fallback` and `lost` (the turn's lease was lost).

```mermaid
flowchart TD
    IN([chat message / request event]) --> LC[load_context<br/>take the lease · the facts code writes · last 20 messages · case state]
    LC --> G1[guard_input<br/>personal data removed · length · injection flagged]
    G1 --> AS[agent<br/>LLM with tools · ≤ 6 tool calls, ≤ 8 model calls per turn]
    AS -- tool call --> T[tools<br/>schema-checked · client-scoped · create proposals]
    T --> AS
    AS --> G2[guard_output<br/>clinical check · only known proposal IDs · no personal data · no links]
    G2 --> SV[save<br/>reply · case state · the run's numbers]
    SV --> OUT([reply: text + cards rendered from proposals])
    AS -. LLM down / over budget .-> FB[fallback: 'use Search' · request state kept]
    OUT -. client taps a card .-> API[API re-validates the proposal and executes · same code as search]
    API -. informational event .-> CARD([template card, no LLM])
    API -. decision event .-> IN
```

A turn is several short transactions, and none is open while the model thinks: open (lease, context, the `agent_runs` row), one per tool call, then save, refused if the lease was lost. The tool list never changes within a turn; after the last allowed tool call the model is told to end with `reply`, and a further call gets `TOOL_LIMIT_REACHED`.

### 3.2 Tools (full contracts in [agent.md](agent.md) §4)

19 tools: 6 that read, 7 that propose cards, 6 that act within bounds; every turn ends with `reply` (text, up to 5 card IDs, up to 4 quick replies, case notes).

| Tool | Does | Guarantees (code) |
|---|---|---|
| `search_catalog(query)` | Candidate products | No controlled products: a controlled medicine is answered "not sold here", without its name, the reason or close names |
| `get_equivalents(product_id)` | Same-composition products of other brands | Exact equivalence group only; the same name in another box size is the same medicine, not another brand |
| **`show_other_brand(listing_id, instead_of_product_id, days_of_use, client_agreed)`** | A card for another brand at one pharmacy: where it is, price, expiry, "ask the pharmacist first", [Call] | No [Reserve]; only with the client's consent; the phone number is added when the card is displayed and never passes the LLM |
| `find_options(product_ids, qty, days_of_use, pickup_day, max_price, sort, areas)` | Visible listings **whose box lasts the days of use**, with travel time by car and on foot from the client's location; `areas`: only the pharmacies of the places the client named to look in; an empty answer says why (`why_none`) | One medicine only (the first, or its equivalents); visible stock only; **never returns coordinates** |
| **`plan_basket(items, pickup_day, preference, max_plans, areas)`** | Candidate plans for up to 5 medicines, each with its **route** (visiting order, total travel time); quantities may be split across pharmacies | Deterministic; only boxes that last; no stop that buys nothing |
| `propose_reservation(listing_id, qty, pickup_day, days_of_use, …)` / **`propose_plan(plan_id, group_indexes)`** | A **proposal** for a [Reserve] or [Reserve these] card, or the reason it isn't allowed (limits, another brand the client did not ask for) | Creates a stored proposal only; the tap reserves |
| `propose_cancellation(order_ref)` | A [Cancel] proposal | Only the tap cancels |
| **`prepare_request_summary(items, alternatives_ok)`** | A request summary proposal with [Start sourcing] | Creates nothing else; the tap creates the request (request hours checked) |
| **`get_request_status(request_id)`** | Items, statuses, timeline | Own requests only |
| `get_reservations(view)` | The client's own reservations | Own only |
| **`propose_constraint_change(request_id, show_other_brands, item_id, max_price)`** | A proposal: also show other brands, or raise an item's max price | Applied only on tap |
| **`propose_remove_item(request_id, item_id)`** | A proposal to stop sourcing one item | Applied only on tap |
| **`open_claim(request_item_id)`** / `create_watch(product_id, qty, days_of_use, max_price)` | Waits for stock for 6 hours; matching decides first come, first served | Idempotent (a second call finds the first); limits; a watch follows request hours, a claim of an open request works for as long as the request is open |
| **`set_area(place, district)`** | Sets the chat's location from an area the client says they are in ("I'm in Hamra"), looked up in DawaLink's own list of places; a place they only want to look in goes into `areas` instead | Names in, names out, never a coordinate; exact names only; a name in several districts is asked about; chat only |
| `request_early_release(claim_id)` | Asks up to 3 open pharmacies within reach by road | Returns only "asked N"; only boxes that last the client's days; anti-spam; idempotent |
| `schedule_followup(in_minutes)` | One later check-in, inside the window (N-39: 15 to 300 minutes) | Bounded; one pending per request |
| `escalate(reason, summary)` | Hands off to an admin (including `emergency_claim`) | Admin-only visibility; no priority power |

- **There is no tool to create, accept or cancel orders or requests, or to change priority, prices or stock** (rules.md INV-11, INV-17). A test reads the tool list to prove it.
- **Tool results contain codes, numbers, IDs and the admin-approved pharmacy name only**: never other text typed by pharmacies (rules.md R-AG8).

### 3.3 Memory

| Kind | Scope and lifetime | Content |
|---|---|---|
| **Conversations** (`kind` = chat or request) | Our tables (ADR-001); kept 30 days after last activity or close | Messages (personal data removed, including decision events as system messages) + **case state** (items in focus, constraints, options and plans shown, pending proposals; 8 KB at most, N-33) |
| **Proposals** | Per conversation; expire after 2 h (N-30) and are used once | The exact content of each card the agent showed |
| **Request record** | Sourcing request + items + claims + orders (system of record) | The agent reads it through tools and changes it only through tools or taps |
| **Client preferences** | Profile fields | The home (a place on the map, or a governorate, district and town), "tell me about other brands" |
| **Location** | Per chat, request or claim; rounded to about 100 m | Stored **outside the case state**, so it's never in the LLM context; the agent sees travel times and place names only |

### 3.4 Guardrails, limits, baselines
- **Input:** personal data removed (known account identifiers + patterns), length cap, rate limit, injection flagged (not blocked).
- **Output:** clinical check, only proposal IDs that this conversation's tools created and are still open, no personal data, no links (shown as plain text), no number to dial for emergency services, the client's language (decided by code, `agent/language.py`), no hand-over that no tool made (rules.md R-AG10); a reply written beside other tool calls is written again from their results. A violation gets one repair, then a fixed text.
- **Limits:** 6 tool calls per turn, 20 turns per request (N-17), a daily token budget per client, and global daily and monthly spending caps (N-46).
- **Degraded mode:** chat → "use Search". Requests keep their state; turns resume later.
- **Baselines:** the search page alone, played by a script on the final evaluation's cases ([`../eval/final/RESULTS.md`](../eval/final/RESULTS.md)); in the development evaluation, also a **scripted sourcing policy with no AI**, using the same tools ([`../eval/README.md`](../eval/README.md)).

---

## 4. Main data entities (full design in [database.md](database.md))

37 tables, 10 migrations.

| Area | Tables |
|---|---|
| Identity | `users`, `client_profiles`, `sessions`, `email_verification_tokens`, `password_reset_tokens`, `pharmacies` (pickup time, listing rule, **map pin**), `pharmacy_hours`, `districts` (governorate, reference point), `areas` (the places a client can name), `search_history` |
| Catalog | `products` (flags, `units_per_pack`, `equivalence_key` for same-composition groups), `product_ingredients`, `pricing_tiers`, `catalog_imports`. Loaded by script from the Ministry's lists + the project's overrides. |
| Inventory | `inventory_uploads` + `inventory_upload_rows` (staging, until Apply), `inventory_items` (private; a listing is an item's publication state) |
| Marketplace | `orders` (offer → reservation → pickup; units; order number) |
| **Agent** | **`sourcing_requests`**, **`request_items`**, **`claims`** (the single need: watches + waiting request items), `claim_skips`, `early_release_requests` + `early_release_asks`, `conversations` (case state, turn lease), `chat_messages`, **`proposals`**, `answer_reports` |
| Admin | `escalations`, `abuse_flags` |
| Operations | `notifications` + `email_outbox`, `audit_events`, `agent_runs` + `agent_tool_calls`, `app_state`, **`travel_time_cache`** |

---

## 5. API areas (full contract in [api.md](api.md); machine-readable: [openapi.json](openapi.json))

All under `/api/v1`.

| Area | Examples | Role |
|---|---|---|
| Auth and account | register (client / pharmacy), login, logout, me, verify email, forgot and reset password, change password, delete my account; districts and places | public / any |
| Catalog | search products, a product | logged-in |
| Client | search listings (by place, by name), last searches; reserve (single, from search); reservations, cancel, contest a missed pickup; accept or decline offers; watches; notifications; profile and saved place | client (own) |
| **Requests** | list, get, cancel. A request is created only by the tap on the agent's [Start sourcing] card; there is no form and no `POST /requests` | client (own) |
| Conversations | `POST /api/v1/conversations/{id}/messages` (chat: SSE; request thread: 202), `GET …/messages?after_seq=` (polling), new chat, earlier chats (read only), report a message (👎) | client (own) |
| **Proposals** | `POST /api/v1/proposals/{id}/execute`: the only way an agent card's button acts | client (own) |
| Pharmacy | profile, registration, hours, pickup time, listing rule; dashboard; template download; upload → validate → apply; inventory edits (override, pause, list by hand); **reservations (picked up, not available)**; early-release asks | pharmacist (own, approved) |
| Admin | overview; pharmacies (approve, reject, ask for more, correct, suspend, check a pin); clients (suspend, lift a pause, the audited contact view, clear a missed pickup); escalations (reply, close); abuse flags; reported answers (confirm, dismiss, export the regression cases); catalog (read-only); health; audit log; **demo clock (demo mode only)** | admin |
| Health | `GET /api/v1/health` | public |

---

## 6. Repository structure

```
Dawa_Link/
├── README.md · docker-compose.yml · .env.example · setup_env.py
├── backend/
│   ├── pyproject.toml · uv.lock · Dockerfile · alembic.ini · README.md
│   ├── src/dawalink/
│   │   ├── config.py      # every setting, read from the environment
│   │   ├── domain/        # pure: state machines, rules, deadlines, pricing, zones, allocator, planner,
│   │   │                  #   numbers.py (every number), audit_actions.py (a sentence per audit event)
│   │   ├── db/            # models/, session, roles.py (the four logins and their privileges), reference data
│   │   ├── catalog/       # the Ministry's lists: reading, joining, "same medicine" keys, the import
│   │   ├── services/      # use cases: search, orders, counter, proposals, matching, claims, needs,
│   │   │                  #   early_release, requests, planning, inventory, auth, clock_check, daily, email…
│   │   ├── api/           # main.py, routes/, schemas/, the chat's stream, errors, limits, middleware
│   │   ├── agent/         # turn.py (the graph), tools/, guards/, llm/, prompts/, context, state,
│   │   │                  #   chat, pending (worker turns), limits, tracing, language.py
│   │   ├── routing.py     # road travel times from OpenRouteService
│   │   ├── osm_places.py  # reading OpenStreetMap's places (only to rebuild the list of areas)
│   │   ├── worker/        # the clock check loop, the agent turns' loop, the heartbeat
│   │   ├── ops/           # commands: prepare_db, fetch_moph, fetch_otc_list, build_catalog,
│   │   │                  #   import_catalog, seed_demo, create_admin, chat, export_openapi,
│   │   │                  #   fetch_osm_places, build_areas
│   │   ├── evals/         # final/ (the final evaluation), scenarios/ (the engine it plays on),
│   │   │                  #   and the development suites' runners, scorers, statistics and report
│   │   ├── sim/           # the development evaluation's simulated world, clients and contenders
│   │   └── observability/ # JSON logging
│   ├── data/              # districts.csv, areas.csv, areas_osm.csv (generated), catalog_overrides.toml;
│   │                      #   moph/ (the built catalog.csv and catalog.json; the Ministry's own files are not in git)
│   ├── migrations/        # Alembic: 10 migrations in versions/
│   └── tests/             # unit/, db/, services/, agent/, api/, races/, failure/, security/
├── frontend/              # React + TypeScript; Dockerfile and nginx.conf.template for the web container
│   └── src/               # api/, app/, components/ (shared parts), features/ (client, pharmacy,
│                          #   admin, status), strings/, theme/, test/
├── eval/
│   ├── final/             # the final evaluation: dataset/, world/, runs/, rating/, RESULTS.md,
│   │                      #   FAILURES.md, ledger.json (every paid run)
│   └── history/           # the development evaluation's runs, datasets and simulated world
└── docs/                  # the design documents, report/technical_report.md, demo_accounts.md, openapi.json
```

---

## 7. Designed deployment (not deployed)

DawaLink runs locally with Docker Compose. A deployment to AWS in Ireland (`eu-west-1`) is designed, and the code holds what it needs (settings that refuse an unsafe value, SMTP with a login for SES), but it has not been carried out. [configuration.md](configuration.md) describes the settings.

```
CloudFront (website, HTTPS on *.cloudfront.net) → S3 (React build), private, Origin Access Control
CloudFront (API, HTTPS on *.cloudfront.net)     → plain HTTP → public ALB → ECS "api" (Fargate)
ECS "worker" (Fargate) · RDS PostgreSQL db.t4g.micro (isolated subnet) · SES · Secrets Manager
```

- **Networking:**
  - The ALB accepts traffic **only from CloudFront's addresses**. The CloudFront → ALB hop is plain HTTP ([threat_model.md](threat_model.md) RR-12).
  - **ECS tasks run in public subnets with public IPs** for outbound access (the model's API, Langfuse, the image registry, Secrets Manager). Their security group accepts inbound traffic **only from the ALB**.
  - There is no NAT gateway and no custom domain.
- **Regular Fargate** for the API and the worker, one task each; the same image, two services.
- The database step (`prepare_db`: migrations, logins, catalog) runs as a one-off task before each service update. Rollback means the previous task definition.
- **Secrets** (the app's secret key, the database addresses, the model's key, the SMTP login) live in Secrets Manager; the API has no AWS permissions.
- **Email** leaves through SES's SMTP endpoint, from one verified address.
- **LLM spending** is capped by the app itself: per client per day, and for everyone per day and per month (rules.md N-46).
