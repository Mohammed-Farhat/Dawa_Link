# DawaLink: Architecture and Tech Stack

**Version:** v3.7 (v3.7: what the build changed by 2026-11-23: "Forgot my password" and a client's "Delete my account" (BLD-D47, BLD-D48); `find_options` and `plan_basket` take areas to look in (BLD-D54); a chat the DawaLink team holds runs no turn (BLD-D52); the repository's layout as it is; v3.6: the `show_other_brand` tool, BLD-D17; v3.5: the `set_area` tool; v3.4: the agent's libraries and the development model as built) · **Date:** 2026-11-23
**Builds on:** `01` v5.1 · `03` v4.1 · `04` v4.1 · `05` v3.1 · ADR-001–ADR-004 · `10` (threat model) · `12` (infrastructure) · [design review #2](reviews/design_review_02.md) · the professor's guidance (decision log §S)
**Repository:** https://github.com/Mohammed-Farhat/Dawa_Link (public)
**Status:** ✅ Stack validated. **v3.2 applies step 12** (`12`, decision log §V): Ireland, AWS set up by hand, two CloudFronts and a public ALB, the login token in a header, no CI/CD; Cognito comes after the project works. **v3.1 applies the threat model** (`10`, decision log §T): admin two-factor login; global LLM spend caps plus the provider's own spend limit; plain-text agent replies.

**v3.0 applies the professor's guidance** (decision log §S, ADR-004):
- a **routing service** (OpenRouteService, OpenStreetMap data) for travel times and routes, with a straight-line fallback and a cache;
- **maps** in the browser (Leaflet + OpenStreetMap tiles) for the pharmacy pin and the listing detail;
- location data kept **out of the LLM context**.

**v2.0 applied design review #2** (decision log §N):
- a **clock check** loop instead of a jobs table;
- **server-side sessions**;
- **cards only from tools** (proposals);
- a turn lease;
- polling for new cards;
- networking: **public-subnet tasks** + a **CloudFront VPC origin** to an internal ALB *(replaced by step 12: two CloudFronts and a public ALB)*;
- regular Fargate (no Spot);
- a demo clock.

**Still open:** which Claude model (§10).

This is the high-level view. The details live in their own documents:
- database: `05_database.md`
- API: `06_api.md`
- agent: `07_agent.md`
- evaluation: `08_evaluation.md`
- deployment: `12_infrastructure.md`

---

## 1. Decisions and why

The team's strongest language is Python, and the team must be able to read, review and defend every line. So **the backend, agent, evaluation and infrastructure are Python**; only the browser UI is TypeScript.

| Layer | Choice | Why | Rejected |
|---|---|---|---|
| Backend | **Python 3.12, FastAPI, Pydantic v2** | Team language; typed schemas are the API contract; OpenAPI generated automatically | NestJS (new to the team), Django (heavier) |
| Env and packages | **uv** + lockfile | Reproducible installs | pip without a lockfile |
| Database | **PostgreSQL 16, SQLAlchemy 2.0 (sync, psycopg 3), Alembic** | Row locks for stock; advisory locks for matching; versioned migrations | Async SQLAlchemy, MongoDB |
| LLM by stage | **Tests:** a scripted model ($0). **Development, evaluation and demo:** Anthropic's Claude API; development uses Claude Haiku 5.5, and the model for the evaluation and the demo is chosen by measurement. **Spare:** Ollama `qwen2.5:7b` (local, free), for when there is no network. The provider and model are config values. | Deterministic tests; a model good enough to judge the agent while building it (decision log BLD-D11) | The local model for development: too small to follow the prompt (`07` §14.4) |
| Agent | **LangGraph, stateless per turn**, with our own small model interface (Anthropic's SDK for Claude; plain HTTP for Ollama) | An explicit, traceable graph (guards, tool loop, fallback). Conversations live in our tables (ADR-001). **One agent, two modes:** assistant and sourcing (ADR-002). | Strands; LangChain chat models (less control of what Claude models need, `07` §14.3); no framework (ADR-001 option C) |
| Background work | **Worker** running one **clock check** loop (every few seconds) that reads the deadlines stored on the rows | Offer and reservation expiry, search windows, matching, agent turns for decision events, email. **No jobs table:** nothing can get stuck, and the simulation just advances the clock (`04` R-T10). | Jobs table; Celery + Redis |
| Email | **AWS SES** via an outbox table | Retries; templates | Sending email directly from the app |
| Frontend | **React + TypeScript (Vite), Mantine, TanStack Query, React Router**, types from OpenAPI | Role portals + a chat that renders cards + request pages | Streamlit, Next.js |
| Chat transport | **SSE** for streaming a reply (15 s heartbeat) + **polling every few seconds** for new messages and cards posted by the worker | Fast-feeling replies; simple, reliable updates | WebSockets |
| Auth | **Server-side sessions:** a random token sent in the `Authorization` header and kept in the browser's `localStorage`; its hash in a `sessions` table; argon2id passwords; role and ownership checks; slowapi rate limits; email verification. **Cognito replaces** password storage, email verification and admin two-factor login after the project works, behind our API (`12` §10). | Less code than JWT + refresh tokens; logout and suspension take effect instantly. The website and the API are two separate sites (two CloudFronts), and Safari blocks third-party cookies, so the token can't be a cookie and the API uses CORS (`12` §4.3). **Admins also use TOTP two-factor login** (`pyotp`, `10` TM-D8). *Since 2026-11-22: "Forgot my password" by an emailed link (`04` R-AU9, BLD-D47), and "Delete my account" for clients (R-AU10, BLD-D48).* | JWT + refresh rotation; a cookie |
| Files | **No file storage.** Uploads are processed in memory and discarded. | Smaller attack surface | A private S3 bucket |
| **Routing** | **OpenRouteService** (free tier, API key; built on OpenStreetMap data, attribution shown): road travel time **by car and on foot**, and the best visiting order for plans. Cached 24 h; **straight-line fallback** when it fails (`04` R-RT). | Real routes, as the professor asked; open data; no cost at our scale | Google Maps (paid), straight-line only (not a real route) |
| **Maps (browser)** | **Leaflet + OpenStreetMap tiles**: the pharmacy pins itself at registration; clients see the pharmacy on a map | Free and open; drawn in the browser, so nothing goes to the AI | Google Maps |
| LLM tracing | **Langfuse Cloud** (free tier) | Traces, tokens, cost, prompt versions | LangSmith |
| Logs | **structlog** JSON → CloudWatch | One request and trace ID across API, worker and agent | none |
| Quality | **ruff, mypy, pytest** + coverage; oxlint, Vitest | Standard | none |
| CI/CD | **None.** The owner and Claude run the tests and check each change on the laptop. | Simple; the owner's choice (`12` INF-D14) | GitHub Actions and automated scanners |
| Infrastructure | **AWS console, by hand,** following the checklist in `12` §11 | Simple; only the owner touches AWS | CDK, CloudFormation, Terraform |
| Hosting | **Ireland (`eu-west-1`): ECS Fargate (regular, no Spot) + public ALB + two CloudFronts (website on S3, API on the ALB) + RDS + SES** | Team has Fargate experience; production-like; no domain or certificate needed | EC2 + Compose |
| Local dev | **Docker Compose** (postgres, api, worker, web, mailpit) + Ollama on the host | One command | none |

---

## 2. System overview

```mermaid
flowchart LR
    subgraph Users
        C[Client]
        P[Pharmacist]
        A[Admin]
    end
    CF1[CloudFront: website · HTTPS]
    CF2[CloudFront: API · HTTPS]
    S3[(S3 · React build)]
    API[FastAPI<br/>REST · SSE chat · assistant turns · taps]
    DB[(PostgreSQL<br/>data · deadlines · outbox · conversations)]
    W[Worker: clock check<br/>expiries · windows · matching · decision turns · email]
    LLM[(LLM: Claude / Ollama)]
    LF[(Langfuse)]
    SES[(SES)]
    ORS[(Routing: OpenRouteService)]

    C & P & A --> CF1 & CF2
    CF1 --> S3
    CF2 -- "plain HTTP through the ALB" --> API --> DB
    API -- chat turns --> LLM
    W --> DB
    W -- request & decision turns --> LLM
    W --> SES
    API & W -. traces .-> LF
    API & W -- travel times --> ORS
```

**Where agent turns run (ADR-001, ADR-002):**

| Trigger | Runs in | LLM? |
|---|---|---|
| Client chat message | API (streamed over SSE) | ✅ |
| Request submitted; client message in a request thread | Worker (the conversation is marked `pending_turn_at`; the page updates by polling) | ✅ |
| **Decision event:** a reservation marked not available, early release unfulfilled, the 1-hour-left window check, unticked items after a group reserve | Worker | ✅ |
| **Informational event:** reserved, picked up, expired, cancelled, offer, admin reply, closed | API or worker posts a **template card** | ❌ |

- **One turn at a time per conversation** (a turn lease on the conversation row). The worker runs a few turns at once, each on another conversation (`07` §8).
- **A chat the DawaLink team holds runs no turn** (after a team reply, until the case is closed or N-55 has passed; `04` SM-9, BLD-D52): the client's messages there are the team's.
- **Allocation of scarce stock** (matching) is **pure code**, first come, first served (R-PRI, ADR-003).
- **Search-page reservations never trigger agent turns** (keeps the baseline agent-free, R-AG5).

**Domain core (pure Python, no I/O):** state machines, pickup deadlines, pricing, zones, request hours, the allocator, and the `plan_basket` optimizer. All are unit-tested without a database or LLM, using an injected clock.

---

## 3. The agent (high level; full spec in `07`)

### 3.1 Graph (the same for both modes)

```mermaid
flowchart TD
    IN([chat message / request event]) --> G1[guard_input<br/>PII redaction · length · rate limit]
    G1 --> AS[agent<br/>LLM with tools · ≤ 6 calls/turn]
    AS -- tool call --> T[tools<br/>validated · client-scoped · create proposals]
    T --> AS
    AS --> G2[guard_output<br/>clinical check · only known proposal IDs · no PII]
    G2 --> OUT([reply: text + cards rendered from proposals])
    AS -. LLM down / over budget .-> FB[fallback: 'use Search' · request state kept]
    OUT -. client taps a card .-> API[API re-validates the proposal and executes · same code as search]
    API -. informational event .-> CARD([template card, no LLM])
    API -. decision event .-> IN
```

### 3.2 Tools (full contracts in [`07`](07_agent.md) §4)

| Tool | Does | Guarantees (code) |
|---|---|---|
| `search_catalog(text)` | Candidate products | No controlled products |
| `get_equivalents(product_id)` | Same-composition products | Exact equivalence group only |
| **`show_other_brand(listing_id, instead_of_product_id)`** (BLD-D17) | A card for another brand at one pharmacy: where it is, price, expiry, "ask the pharmacist first", [Call] | No [Reserve]; only with the client's consent; the phone number never passes the LLM |
| `find_options(product_ids, qty, days_of_use, pickup_day, max_price, sort, areas)` | Visible listings **whose box lasts the days of use**, with travel time by car and on foot from the client's location; `areas`: only the pharmacies of the places the client named to look in (BLD-D54); an empty answer says why (`why_none`) | Visible stock only; **never returns coordinates** |
| **`plan_basket(items, constraints, preference, areas)`** | Candidate plans for several medicines, each with its **route** (visiting order, total travel time); quantities may be split across pharmacies | Deterministic; only boxes that last |
| `propose_reservation(listing_id, qty)` / **`propose_plan(plan_id)`** | A **proposal** for a [Reserve] or [Reserve these] card, or the reason it isn't allowed (limits) | Creates a stored proposal only; the tap reserves |
| `propose_cancellation(order_id)` | A [Cancel] proposal | Only the tap cancels |
| **`prepare_request_summary(items, district, budget)`** | A request summary proposal with [Start sourcing] | Creates nothing else; the tap creates the request (request hours checked) |
| **`get_request_status(request_id)`** | Items, statuses, timeline | Own requests only |
| `get_reservations(view)` | The client's own reservations | Own only |
| **`propose_constraint_change(request_id, change)`** | A proposal: also show other brands, or raise an item's max price | Applied only on tap |
| **`propose_remove_item(request_id, item_id)`** | A proposal to stop sourcing one item | Applied only on tap |
| **`open_claim(request_item_id)`** / `create_watch(product_id, district, max_price, qty)` | Waits for stock for 6 hours; matching decides first come, first served | Idempotent; limits; request hours |
| **`set_area(place)`** (added 2026-11-14) | Sets the chat's location from an area the client says they are in ("I'm in Hamra"), looked up in our own list; never a place they only want to look in, which goes into `areas` | Names in, names out, never a coordinate; exact names only; chat only (`07` §14.6) |
| `request_early_release(claim_id)` | Asks up to 3 open pharmacies | Returns only "asked N"; anti-spam; idempotent |
| `schedule_followup(in_minutes)` | One later check-in, inside the window (`04` N-39) | Bounded; one pending per request |
| `escalate(reason, summary)` | Hands off to an admin (including `emergency_claim`) | Admin-only visibility; no priority power |

- **There is no tool to create, accept or cancel orders or requests, or to change priority, prices or stock** (INV-11, INV-17).
- **Tool results contain codes, numbers, IDs and the admin-approved pharmacy name only**: never other text typed by pharmacies (R-AG8).

### 3.3 Memory

| Kind | Scope and lifetime | Content |
|---|---|---|
| **Conversations** (`kind` = chat or request) | Our tables (ADR-001); kept 30 days after last activity or close | Messages (PII-redacted, including decision events as system messages) + **case state** (items in focus, constraints, options and plans shown, pending proposals) |
| **Proposals** | Per conversation; expire (e.g. 2 h) and are used once | The exact content of each card the agent showed |
| **Request record** | Sourcing request + items + claims + orders (system of record) | The agent reads it through tools and changes it only through tools or taps |
| **Client preferences** | Profile fields | Default district, "tell me about other brands" |
| **Location** | Per chat, request or claim; rounded to ~100 m | Stored **outside the case state**, so it's never in the LLM context; the agent sees travel times only |

### 3.4 Guardrails, limits, baselines
- **Input:** PII redaction (known account identifiers + patterns), length cap, rate limit.
- **Output:** clinical check, only proposal IDs that this conversation's tools created and are still open, no PII, no links (shown as plain text), the client's language (decided by code), no hand-over that no tool made (`04` R-AG10); a reply written beside other tool calls is written again from their results (`07` §3.1, §7.2).
- **Limits:** 6 tool calls per turn, 20 turns per request, a daily token budget per client.
- **Degraded mode:** chat → "use Search". Requests keep their state; turns resume later.
- **Baselines (evaluation, `08`):**
  - search page + [Notify me], driven by a scripted user;
  - a **scripted sourcing policy with no AI**, using the same tools.

---

## 4. Main data entities (full design in `05`)

| Area | Entities |
|---|---|
| Identity | users, sessions, email-verification tokens, password-reset tokens, pharmacies (weekly opening hours, pickup time, **map pin**), districts (governorate, reference point) |
| Catalog | products (flags, `units_per_pack`), equivalence groups. Loaded by script from the MoPH list + team overrides and OTC files. |
| Inventory | inventory_uploads + staging rows (until Apply), inventory_items (private; a listing is an item's publication state) |
| Marketplace | orders (offer → reservation → pickup; units; order number) |
| **Agent** | **sourcing_requests**, **request_items**, **claims** (the single need: watches + waiting request items), early_release_requests + asks, conversations (case state, turn lease), chat_messages, **proposals**, answer_reports |
| Admin | escalations, abuse_flags |
| Operations | notifications + email outbox, audit_events, agent_runs + agent_tool_calls, app_state, **travel_time_cache** |

---

## 5. API areas (full contract in [`06`](06_api.md))

| Area | Examples | Role |
|---|---|---|
| Auth | register (client / pharmacy), login, logout, me, verify email, forgot and reset password | public / any |
| Catalog | search products, equivalents | logged-in |
| Client | search listings; reserve (single, group, from a proposal); accept or decline offers; cancel; watches; notifications; preferences; delete my account | client (own) |
| **Requests** | create (only by the tap on the agent's [Start sourcing] card; there is no form, BLD-D30), get, list, cancel, apply a proposed change (tap), post a message | client (own) |
| Conversations | `POST /api/v1/conversations/{id}/messages` (chat: SSE; request thread: 202), `GET …/messages?after_seq=` (polling), new chat, report a message (👎) | client (own) |
| **Proposals** | `POST /api/v1/proposals/{id}/execute`: the only way an agent card's button acts | client (own) |
| Pharmacy | profile, hours, pickup time; template download; upload → validate → apply; inventory edits; listings (override, pause); **reservations (picked up, not available)**; early-release asks | pharmacist (own, approved) |
| Admin | approvals; pharmacies (edit, suspend); clients; escalations (reply, resolve); abuse flags; reported answers (→ regression); catalog (read-only); health; audit log; **demo clock (demo mode only)** | admin |
| Health | `GET /api/health` | public |

---

## 6. Repository structure

```
dawalink/
├── README.md · docker-compose.yml · .env.example
├── backend/
│   ├── pyproject.toml · uv.lock · Dockerfile · alembic.ini
│   ├── src/dawalink/
│   │   ├── config.py
│   │   ├── domain/        # pure: state machines, rules, deadlines, pricing, zones, allocator, plan_basket,
│   │   │                  #   numbers.py (every number), audit_actions.py (a sentence per audit event)
│   │   ├── db/            # models, session, logins and their privileges, reference data
│   │   ├── catalog/       # the Ministry's lists: reading, joining, "same medicine" keys, import
│   │   ├── services/      # use cases (reservations, requests, matching, uploads…); paging.py (counts
│   │   │                  #   for numbered pages), account_deletion.py (a client deletes their account)
│   │   ├── api/           # routers, auth (sessions), SSE, errors
│   │   ├── agent/         # the turn graph, tools/, guards/, llm/, prompts/, tracing, language.py
│   │   │                  #   (which language a client's message is in)
│   │   ├── routing.py     # road travel times from OpenRouteService
│   │   ├── osm_places.py  # reading OpenStreetMap's places (only to rebuild the list of areas)
│   │   ├── worker/        # the clock check loop, the agent turns' loop, email outbox
│   │   ├── ops/           # one-off commands: prepare_db, fetch_moph, fetch_otc_list, build_catalog,
│   │   │                  #   import_catalog, seed_demo, create_admin, chat, export_openapi,
│   │   │                  #   fetch_osm_places, build_areas
│   │   ├── sim/           # the simulated world, clients and contenders (`08` E2)
│   │   ├── evals/         # the suites' runners and scorers, statistics, report (`08`)
│   │   └── observability/
│   ├── data/              # districts.csv, areas.csv, areas_osm.csv (generated), catalog_overrides.toml;
│   │                      #   moph/ (the built catalog.csv and catalog.json; the Ministry's downloads, not in git)
│   ├── migrations/
│   └── tests/
├── frontend/              # client (search, assistant, requests), pharmacy, admin;
│                          #   components/ holds the shared parts (Pager, usePage: numbered pages)
├── eval/                  # datasets, the frozen world, saved results (`08` §6.2)
├── docs/
```

---

## 7. Deployment (AWS, by hand; full guide in [`12`](12_infrastructure.md))

```
CloudFront (website, HTTPS on *.cloudfront.net) → S3 (React build), private, Origin Access Control
CloudFront (API, HTTPS on *.cloudfront.net)     → plain HTTP → public ALB → ECS "api" (Fargate)
ECS "worker" (Fargate) · RDS PostgreSQL db.t4g.micro (isolated subnet) · SES · Secrets Manager
```

- **We finish everything locally, then deploy once.** Only the owner touches AWS, and images are pushed to ECR from the laptop.
- **Ireland** (`eu-west-1`), set up by hand in the console. There is no CDK or CloudFormation.
- **Networking:**
  - The ALB accepts traffic **only from CloudFront's addresses**. The CloudFront → ALB hop is plain HTTP, an accepted risk (`10` RR-12).
  - **ECS tasks run in public subnets with public IPs** for outbound access (Claude API, Langfuse, ECR, Secrets Manager). Their security group accepts inbound traffic **only from the ALB**.
  - There is no NAT gateway.
- **Regular Fargate** for the API and the worker (no Spot), one task each.
- Migrations run as a one-off task before each service update. Rollback means the previous task definition.
- **SES** stays in its sandbox by default, so it only sends to verified addresses. Cognito sends the sign-up email (`12` §9, §10).
- **Cost:**
  - budget alerts at $50 / $80, excluding credits;
  - about $82 per month while deployed;
  - **LLM spend:** global daily and monthly caps in the app (`04` N-46), plus a spend limit set in the provider's console as a hard backstop.

---

## 8. Bonus engineering practices
The owner chose not to pursue CI/CD, code-quality automation, DevSecOps scanning, branch protection or infrastructure as code (`12` INF-D3, INF-D14). These stay:

| Practice | How |
|---|---|
| Advanced AgentOps | Langfuse (model, prompt version, tokens, cost, latency, mode) |
| Reproducible deployment | Docker Compose, Alembic, uv lockfile |
| Advanced testing | API contract tests, a load test, a red-team suite |
| Controlled evolution | Versioned prompts; model as config; ablations, baselines and model comparison recorded |

---

## 9. Who does what
Claude writes the code. **The owner (Mohammed) and Claude check every change, and the owner commits it and can explain it.**

**The owner and Claude:**
- write and label the client-request set (Arabizi, Arabic, English);
- test and red-team by hand.

**The owner** has the only AWS access and deploys.

**The team:**
- creates realistic inventory files in the template;
- writes the report and runs the demo.

**Build order:** the agent and its evaluation first (the graded core), then the platform screens.

---

## 10. Still open
1. **Which Claude model**, chosen by measurement: the cheapest model that meets the quality bar. The provider is settled: Anthropic's Claude API. Candidates:
   - Claude Haiku 5.5 (`claude-haiku-5-5`, $0.10 / $0.50 per 1M tokens);
   - Claude Sonnet 5.5 (`claude-sonnet-5-5`, $2 / $10);
   - Claude Opus 5.5 (`claude-opus-5-5`, $4 / $20), as an upper reference on a small sample.

**Settled:** the owner's Claude Max plan pays for the real LLM, with $100 of API credits per billing cycle (decision log T15). Unused credit doesn't roll over. If it runs out, API calls stop until the next credit, unless more is bought, and the agent falls back to degraded mode.
