# DawaLink: Running It and Its Settings

How DawaLink runs and how it is configured: the local stack, the containers, the database's logins, every setting the code reads, email and logs. **DawaLink runs locally with Docker Compose and is not deployed.** An AWS deployment is designed and prepared in the code (§3); it has not been carried out.

---

## In short

- **Everything runs in Docker on one machine:** `python setup_env.py` once, then `docker compose up --build`. The stack is PostgreSQL 16, a one-off database step, the API, the worker, the website and a local mailbox (§2).
- **One backend image** runs the API, the worker and the one-off commands; only the command changes (§6).
- **The database has four logins** (master, migrator, app, retention), and `prepare_db` creates the last three, applies the migrations, grants the privileges and loads the reference data, the catalog and the demo data (§7).
- **One module reads every setting** from environment variables: `backend/src/dawalink/config.py`. §8 lists each one, with its default and whether it is a secret.
- **The assistant is off by default** (`LLM_PROVIDER=none`): search, reserving and everything else work without a model key.
- **Emails never leave the machine:** the worker sends them to the local mailbox (§9).
- **Logs** are JSON lines on standard output (§13). Every agent turn is also recorded in the tables `agent_runs` and `agent_tool_calls`.
- **The designed deployment** (§3): AWS ECS Fargate behind a public load balancer that accepts only CloudFront, two CloudFronts, RDS PostgreSQL 16 and SES. The code already refuses, at start, settings that are unsafe there (§8).

---

## 2. Local development

**Starting it** (the same on a Mac, Linux and Windows; on a Mac the command may be `python3`):

1. `python setup_env.py` makes `.env` from `.env.example`. It fills in the one value that must be your own, `APP_SECRET_KEY`, and copies the rest as it is. It never overwrites an existing `.env`, and sends nothing anywhere.
2. Optionally, set the assistant's model and key in `.env` (§8, "The assistant").
3. `docker compose up --build` builds the images and starts everything.

The first start takes a few minutes: it builds the images, creates the tables, loads the medicine catalog (5,628 medicines) and the demo data (60 pharmacies, 40 clients). `docker compose down` stops everything; `docker compose down -v` also deletes the local database.

**The services of `docker-compose.yml`:**

| Service | What it is | Address on this machine |
|---|---|---|
| `postgres` | PostgreSQL 16 | `127.0.0.1:5433` (5433, because a locally installed PostgreSQL often holds 5432) |
| `prepare-db` | The one-off database step (§7). It runs once, before the API and the worker start; they start only if it succeeds | none |
| `api` | The API (FastAPI) | `http://localhost:8000` (health: `/api/v1/health`; interactive docs: `/api/v1/docs`) |
| `worker` | The clock check, the agent's background turns, the email sender and the daily clean-up | none |
| `web` | The website, built and served by nginx with the same security headers as the designed CloudFront (§4.1), except `Strict-Transport-Security`, because the local site has no HTTPS | `http://localhost:5173` |
| `mailpit` | The local mailbox: it catches every email the worker sends | `http://localhost:8025` |

Every port is bound to `127.0.0.1` only.

- **The secret key is required.** `.env.example` leaves `APP_SECRET_KEY` empty, because the file is public. While it is empty, `docker compose up` stops and says so.
- **The demo accounts' password** is published on purpose in `.env.example` and in the root [README](../README.md): the accounts are invented and live only on the local machine. While `DEMO_ACCOUNTS_PASSWORD` is empty, the demo accounts can't log in. [demo_accounts.md](demo_accounts.md) lists them.
- **Demo mode needs the catalog.** With `DEMO_MODE=true` (compose's default), the database step seeds the demo pharmacies, and it stops with a sentence if the catalog files are missing (§7). The built catalog (`backend/data/moph/catalog.csv` and `catalog.json`) is in the repository.
- **Stopping takes up to 2 minutes:** compose gives the API and the worker 120 s, so a running agent turn can finish (§6).
- **Two addresses, two rules.** In the browser, use `localhost`, not `127.0.0.1`: the API accepts browser calls only from the website's exact address (`WEBSITE_URL`). For the database, use `127.0.0.1`, not `localhost`: on Windows `localhost` can try IPv6 first and wait for seconds.
- **The website and the API run on different ports,** so they are separate origins locally too: the same login and CORS code runs here as in the designed deployment (§4.3).
- **On Windows, clone into a short folder** (for example `C:\dev\Dawa_Link`) or run `git config --global core.longpaths true` first: the saved evaluation traces have long file names, and Windows refuses paths over 260 characters.

**The assistant.** `LLM_PROVIDER` chooses the model (§8):

| `LLM_PROVIDER` | What it does |
|---|---|
| `none` (the default) | The assistant is off, so nothing can be spent by accident. The chat says the assistant isn't available; search, reserving, and the pharmacy's and the admin's sides all work |
| `anthropic` | Claude Haiku 5.5 through Anthropic's own API, with `ANTHROPIC_API_KEY` and `LLM_MODEL` (`claude-haiku-5-5`) |
| `openrouter` | The same Claude model through OpenRouter, with `OPENROUTER_API_KEY` and `LLM_MODEL` written OpenRouter's way (`anthropic/claude-haiku-5.5`). It uses OpenRouter's endpoint in Anthropic's own format, so the agent's code is the same |
| `ollama` | A free local model (Ollama running on the machine, outside Docker). It is too small to judge the agent: use it only without a network |

- **Claude Haiku 5.5** is the model DawaLink was built and measured on. A Claude model with no known price in `backend/src/dawalink/agent/llm/base.py` (Claude Haiku 5.5, Sonnet 5.5 and Opus 5.5 have one) is refused at start, because the spend caps would count it as free. Ollama, the local spare, is not priced. A provider without its key or without `LLM_MODEL` is refused at start too.
- `LLM_MONTHLY_BUDGET_USD` is the month's LLM budget; a day may use 10% of it (N-46). Reaching either stops the assistant until the next day or month.
- The tests always use a scripted model and can't reach a paid service.
- **Talking to the agent without the website:** inside `backend/`, `uv run --env-file ../.env python -m dawalink.ops.chat "baddi panadol"` writes as a demo client; `--tap 1` taps a card, `--work` runs the worker's waiting turns, `--steps` prints every step of the turn.
- The worker runs agent turns in their own loop, beside the clock check.

**Traces.** With `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL`, every turn is also sent to Langfuse as one `agent_turn` trace ([agent.md](agent.md) §9). Without them, turns are recorded in the tables `agent_runs` and `agent_tool_calls` only.

**Routing.** With `ORS_API_KEY`, road travel times come from OpenRouteService. Without it, every travel time is the straight-line estimate, marked "about" (R-RT1).

**Settings.** One module, `backend/src/dawalink/config.py`, reads the environment variables. `.env.example` lists them, with no secret (the demo accounts' password in it is public on purpose), and `.env` is ignored by git. With `APP_ENV=aws` the same module refuses what is fine on a laptop but unsafe on the internet (§8).

---

## 3. Designed deployment (not deployed)

An AWS deployment is designed, and the code is prepared for it: the backend image defaults to `APP_ENV=aws`, the website image serves the build as the designed CloudFront would, and the settings and the worker refuse unsafe values at start (§8, §9). It has not been carried out: nothing in this section has run on AWS.

Two of its parts also describe the local stack: §4.3 (the login token in a header, with CORS) and §12 (building the images). Their numbers are the ones the code cites, so they are kept.

### 3.1 Target layout

**Region: Ireland (`eu-west-1`).**

```mermaid
flowchart LR
    U[Browsers]
    U -- "HTTPS" --> CF1[CloudFront: website]
    U -- "HTTPS" --> CF2[CloudFront: API]
    CF1 --> S3[(S3: React build, private)]
    CF2 -- "HTTP" --> ALB[Public ALB]
    subgraph VPC["VPC · Ireland · 2 zones"]
        ALB --> API[ECS: api]
        W[ECS: worker]
        DB[(RDS PostgreSQL 16)]
        API & W --> DB
    end
    API & W -- "HTTPS out" --> EXT[(LLM · Langfuse · OpenRouteService · AWS APIs)]
    W --> SES[(SES)]
```

| Service | Use |
|---|---|
| **ECR** | Holds the backend image |
| **ECS Fargate** | Runs `api` and `worker` (regular Fargate, no Spot), plus one-off tasks for the commands of §6 |
| **ALB** | Sends API traffic to the `api` task |
| **RDS** | PostgreSQL 16, in isolated subnets, encrypted at rest, TLS required |
| **CloudFront × 2** | The HTTPS addresses of the website and of the API, on `*.cloudfront.net` (no domain, no certificate) |
| **S3** | Holds the website's build (private) |
| **SES** | Sends notification emails (§9) |
| **Secrets Manager** | Holds the passwords and keys of §8 |
| **CloudWatch Logs** | Holds the JSON logs (§13), 30 days |

The tasks are designed as: `api` (exactly one task, behind the ALB, with a stop timeout of 120 s), `worker` (one task, stop timeout 120 s, the heartbeat health check of §6), and `ops` (one-off, `python -m dawalink.ops.<command>`). **Exactly one API task,** because the counts of failed logins, the limits per network address and the password-hashing slots live in the API process's memory: with two tasks each would count alone, and the answers could tell a known email from an unknown one ([threat_model.md](threat_model.md) TH-3).

### 4. The two CloudFronts

#### 4.1 The website's CloudFront

- The origin is the private S3 bucket. HTTP is redirected to HTTPS.
- **Pages of the app are answered with `index.html`:** a CloudFront Function on the viewer request rewrites a path whose last part has no dot (`/requests/Q-4HX9TM`) to `/index.html`; a path with one (`/favicon.svg`) is a file. The app's own addresses never have a dot in their last part. There is no custom error page: one would answer a missing script under `/assets/` with the page and status `200`.
- **Compression is on.** The website's script and styles are about three times smaller compressed ([ui_design.md](ui_design.md) §10). File names under `/assets/` carry a hash of their content and are cached a year; `index.html` is never cached without asking.
- **CloudFront's standard logs stay off,** because the links to confirm an email and to set a new password carry their token in the page's address until the page reads it (TH-66).
- **Security headers.** The same list is served locally by nginx (`frontend/nginx.conf.template`, tested by `backend/tests/security/test_website_headers.py`):

| Header | Value |
|---|---|
| `Content-Security-Policy` | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://tile.openstreetmap.org; font-src 'self'; connect-src 'self' https://<api-cloudfront>; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'` |
| `Strict-Transport-Security` | `max-age=31536000` (not sent locally: the local site has no HTTPS) |
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` (OpenStreetMap's tile policy forbids blocking the referrer) |
| `Permissions-Policy` | `geolocation=(self), camera=(), microphone=(), payment=()` |

Scripts run only from the website's own address, which matters because the login token is readable by scripts (§4.3). Readex Pro is self-hosted, so no request goes to Google Fonts.

#### 4.2 The API's CloudFront

| Setting | Value | Why |
|---|---|---|
| Origin | The ALB, HTTP only | The ALB has no certificate |
| Response timeout | 60 s | The chat stream sends a heartbeat every 15 s |
| Cache | Disabled | Nothing from the API may be cached |
| Origin request policy | All viewer headers and CloudFront headers | CloudFront would otherwise remove `Authorization` from `GET` requests; this forwards it, with `Origin` and `CloudFront-Viewer-Address` (R-AU8) |

- **The visitor's address** is read from `CloudFront-Viewer-Address` only when the API runs with `APP_ENV=aws` (`backend/src/dawalink/api/deps.py`). `X-Forwarded-For` is never read. If CloudFront's header arrives while `APP_ENV` is not `aws`, the API logs `cloudfront_in_front_but_app_env_is_not_aws` once and still does not believe the header; with `APP_ENV=aws` and the header missing, it logs `visitor_address_not_stated` and counts nobody for that request, rather than everybody as one address.
- **A request body sent in pieces, without its length, is refused** as too large ([failure_matrix.md](failure_matrix.md) FS-23).

#### 4.3 Login across two sites

`cloudfront.net` is on the public suffix list, so the browser treats the two addresses as **two separate sites**, and Safari blocks third-party cookies. So the login works without a cookie, locally and in the design alike:

- `POST /auth/login` returns the session token **in the response body**.
- The website keeps it in `localStorage` and sends `Authorization: Bearer <token>` on every call, the chat stream included.
- **The server side:** a random token, only its hash stored in `sessions`, 7 days (admins 12 hours); logging out or a suspension revokes it at once.
- **CORS:** the API allows only the website's address (`WEBSITE_URL`), with the headers `Authorization`, `Content-Type` and `Idempotency-Key`, and exposes `X-Request-ID`. Preflight answers are cached for 2 hours.
- **The `Origin` check stays** ([api.md](api.md) §2.1). Without a cookie, the browser never attaches the login by itself, so cross-site request forgery does not apply.

#### 4.4 Risks of this design

| Risk | Why it is there |
|---|---|
| **The CloudFront → ALB hop is plain HTTP:** passwords, login tokens and medicine searches are unencrypted on it | HTTPS there needs a certificate, which needs a domain ([threat_model.md](threat_model.md) RR-12) |
| **Scripts can read the login token:** an XSS bug could steal it | Needed for two separate sites. React escaping, plain-text agent replies and the content policy remain (RR-13) |
| **The ALB is public** | Its security group accepts only CloudFront's addresses, so visitors can't call it directly. Someone's own CloudFront could still reach it and dodge the sign-up limit (TH-41, RR-14) |
| **Viewers can connect to CloudFront with old TLS versions** | Fixed on `*.cloudfront.net` addresses; modern browsers don't use them (RR-15) |
| **The database's certificate is not checked** | Connections are encrypted (`sslmode=require`), but checking the certificate needs AWS's certificate bundle in the image (RR-28) |

### 5. Network

- **One VPC, two zones, no NAT gateway.** Public subnets hold the ALB and the tasks (with a public IP for outbound calls); isolated subnets hold RDS, with no route to the internet.

| Security group | Accepts | Can send to |
|---|---|---|
| `dawalink-alb` | Port 80 from CloudFront's managed prefix list only | The tasks, port 8000 |
| `dawalink-tasks` | Port 8000 from `dawalink-alb` only | HTTPS anywhere · port 587 (SES's mail server, §9) · the database |
| `dawalink-db` | Port 5432 from `dawalink-tasks` only | Nothing |

- Accepting only CloudFront's addresses stops anyone from calling the ALB directly, which would let them fake the address that the limits per address read (R-AU8).
- **Idle connections:** the ALB's idle timeout is 60 s (AWS's default). The API keeps an idle connection open for 75 s (`--timeout-keep-alive 75` in the image's command, `backend/Dockerfile`), so the ALB is always the one to close it. The other way round, the ALB could send a request on a connection the API is closing, and answer `502`. A test holds the API's value above the ALB's (`backend/tests/unit/test_deployment_files.py`).

### 12. Building the images

The images carry what differs between builds, so that a running system says which build it is:

- **The backend image** takes the commit as a build argument: `docker build --build-arg APP_VERSION=<git sha> backend`. `/api/v1/health` then shows it as `version`; without it the version is `dev`. Compose passes `APP_VERSION` from `.env` (`dev`). Do not set `APP_VERSION` at run time in place of the build argument, or `/health` stops telling builds apart.
- **The backend image carries the catalog files** (`backend/data/moph/catalog.csv` and `catalog.json`): a database prepared from an image without them has no medicines, and in demo mode `prepare_db` stops (§7).
- **The website image** takes the API's address as a build argument, `VITE_API_URL` (compose passes it from `.env`, `http://localhost:8000` by default). The build stops with a sentence if it is missing: built without it, every call would go to the website's own address. The address is built into the website for good, and nginx fills it into the content policy's `connect-src` when the container starts.
- **The designed rollback** is the previous ECS task definition revision (FO-2). A rollback restores code, not the database (§7).

---

## 6. Containers

**One backend image** (`backend/Dockerfile`) for the API, the worker and the one-off commands; only the command changes. It runs as a non-root user, its base image is pinned to an exact digest, and its default `APP_ENV` is `aws`: a deployment that forgets the setting is still safe, because only then is CloudFront's statement of the visitor's address believed and the interactive API docs left out. Compose sets `APP_ENV=local`.

| Process | Command | Stop |
|---|---|---|
| `api` | the image's own: `uvicorn dawalink.api.main:create_app --factory … --timeout-keep-alive 75 --timeout-graceful-shutdown 30` | 120 s: open answers get 30 s to finish, then the chat turns still running finish and save their reply (up to N-37's 60 s) |
| `worker` | `python -m dawalink.worker` | 120 s: it starts nothing new and waits up to 100 s for the agent turns it is running (`WORKER_STOP_WAIT_S`). A shorter stop would kill a turn in the middle, and the turn would run, and be paid, again |
| one-off commands | `python -m dawalink.ops.<command>` | |

**The one-off commands** (`backend/src/dawalink/ops/`): `prepare_db` (§7), `create_admin` (an admin account, the only way one exists), `seed_demo`, `import_catalog`, `fetch_moph`, `fetch_otc_list`, `build_catalog` (the catalog from the Ministry's lists), `fetch_osm_places`, `build_areas` (the places from OpenStreetMap), `export_openapi` (the API's description, [openapi.json](openapi.json)) and `chat` (§2). `fetch_moph`, `fetch_otc_list` and `build_catalog` run on a laptop, inside `backend/` with `uv run`: the libraries that read the Ministry's files are development dependencies, and the image is built without them. Locally an admin is made with `docker compose exec api python -m dawalink.ops.create_admin --email you@example.org --name "Your Name"`: it asks for the password twice and prints once the key for an authenticator app. Without a terminal, `ADMIN_PASSWORD` may hold the password, and the command refuses to print the key unless `--print-key-without-terminal` says so, because the output would then stay in a log.

- **The API's health check:** `/api/v1/health` **always answers `200` while the process runs,** with `db: "ok"` or `"down"` in the body and the image's `version`. It waits at most 1 s for the database. If it answered `503` during a database outage, a load balancer would keep killing healthy API processes instead of letting them answer "try again" (FX-10). Compose checks it every 10 s.
- **The worker's health check:** each clock-check pass (every 5 s, N-26) writes a heartbeat file (`WORKER_HEARTBEAT_FILE`), and `python -m dawalink.worker.alive` fails if the heartbeat is older than 2 minutes (N-21). A stuck worker, not only a crashed one, is then restarted (FX-13, FX-14). The first heartbeat is written after the first pass, so the check has a start period of 60 s. **A worker whose loop died exits by itself** (code 1), so it is restarted too. Not checked: the agent turns' own loop, if it hangs without dying.
- **The worker runs up to 4 agent turns at once.**
- **Two workers overlapping** (during an update) is safe: the clock check handles each row in its own transaction and checks its state again, and the email sender takes its rows with `SKIP LOCKED` ([database.md](database.md) §6).

---

## 7. Database

**Four logins,** each with its own fixed name and its own address:

| Login | Setting | Used by |
|---|---|---|
| master (`POSTGRES_USER` locally) | `DATABASE_ADMIN_URL` | `prepare_db` only: it creates the other three |
| `dawalink_migrator` | `DATABASE_MIGRATOR_URL` | `prepare_db`: the migrations, then the reference data, the catalog and the demo data |
| `dawalink_app` | `DATABASE_URL` | the API, the worker and the commands: every read and write of the app |
| `dawalink_retention` | `DATABASE_RETENTION_URL` | the worker: the daily clean-up and the deletion of what has passed its retention time |

- Each address has the shape `postgresql+psycopg://<login>:<password>@<host>:<port>/dawalink`. In the designed deployment it ends with `?sslmode=require`, so every connection is encrypted.
- The last three login names are fixed: a trigger and the grants name them, and `prepare_db` refuses another name. It creates them with the passwords written in their addresses. Locally those passwords come from `.env` (`MIGRATOR_DB_PASSWORD`, `APP_DB_PASSWORD`, `RETENTION_DB_PASSWORD`), and compose writes the addresses for the containers itself.
- The API gets only `DATABASE_URL`; the worker also gets the retention address; the database step gets all four. What each login may do is in `backend/src/dawalink/db/roles.py` ([database.md](database.md) §7, DB-D10).
- **A refused login fails at once,** naming the setting and the login, never the password.

**`python -m dawalink.ops.prepare_db`** runs before the API and the worker start (compose's `prepare-db` service; in the design, a one-off task before each update). Running it twice is safe. It:

1. waits for the database;
2. creates or updates the three logins, and sets the app login's 5 s statement timeout (N-40);
3. applies the migrations (`alembic upgrade head`), as the migrator login;
4. gives the app and retention logins exactly their privileges;
5. writes the reference data: the discount tiers, the districts, the areas;
6. **if there are no products yet,** imports the catalog from `backend/data/moph/catalog.csv` and `catalog.json` (built from the Ministry of Public Health's price list of 2026-11-11, with its no-prescription list). **If there are,** it only sets each product's prescription mark from the file, both ways, and logs how many marks changed (`prescription_marks_refreshed`); nothing else about a product changes. To build the catalog again from a newer list: `fetch_moph`, then `fetch_otc_list`, then `build_catalog` ([database.md](database.md) §9). A catalog built without `fetch_otc_list` puts the prescription notice back on every product (FO-12);
7. **in demo mode, if there are no pharmacies yet,** seeds the demo data, with the password `DEMO_ACCOUNTS_PASSWORD`. **Without a catalog it stops instead, with a failed exit:** demo pharmacies seeded then would stay without stock for good, because every later run sees pharmacies and skips the seed.

- **If it fails, the services are not started or updated;** the old version keeps running (FO-1). Locally, compose starts the API and the worker only after it succeeds.
- **A rollback restores code, not the database,** so a migration keeps the previous version working: add first, remove later. Renaming or dropping a column takes two releases.

---

## 8. Secrets and settings

Every setting the code reads, by its environment-variable name (`backend/src/dawalink/config.py`, plus `ADMIN_PASSWORD`, which `create_admin` reads itself). **Default** is the code's own default; where `.env.example`, `docker-compose.yml` or the image set another value, the note says so. A **secret** stays out of git (`.env` is ignored). Keys and passwords never appear in a log line or an error message, and a database address is never logged with its password (§7).

- An empty value of a key (`ORS_API_KEY=`) means "not set", not a key of no characters.
- A missing or invalid setting stops the process with `ConfigError`, naming the settings and never their values (FX-17).
- **Compose forwards to the containers only the variables it lists.** The settings marked "not forwarded by compose" keep their default under `docker compose up`, whatever `.env` says; they apply when the backend runs outside Docker with `uv run --env-file ../.env`.

**The app**

| Setting | What it is for | Default | Secret |
|---|---|---|---|
| `APP_ENV` | `local`, `test` or `aws`. With `aws`: the start-up checks below, CloudFront's visitor address believed. The interactive API docs are served only with `local` | `local` (the backend image: `aws`; compose: `local`) | no |
| `APP_VERSION` | The version `/api/v1/health` shows; set as a build argument (§12) | `dev` | no |
| `WEBSITE_URL` | The website's origin: the only site the API accepts browser calls from (CORS), and the address in email links. Must be a bare origin (`http://localhost:5173`), with no path | none: required | no |
| `DEMO_MODE` | Allows the demo clock (R-DEMO), and makes `prepare_db` seed the demo data | `false` (compose and `.env.example`: `true`) | no |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING` or `ERROR` | `INFO` | no |
| `APP_SECRET_KEY` | The app's own secret: the admins' two-factor secrets are encrypted with it, and the network address of a sign-up is hashed with it (R-AU5, R-AU6). The API and the commands that create accounts refuse to start without it; compose refuses to start while it is empty. `setup_env.py` makes it | none | **yes** |
| `DEMO_ACCOUNTS_PASSWORD` | The one password of the demo accounts, set by `prepare_db` in demo mode. Empty: they can't log in. `.env.example` publishes one value on purpose (§2) | none | **yes** (the published value is for local use only) |
| `WORKER_HEARTBEAT_FILE` | The file the worker touches after every clock-check pass, read by its health check (§6). Not forwarded by compose | a file in the system's temporary folder | no |

**The database** (§7)

| Setting | What it is for | Default | Secret |
|---|---|---|---|
| `DATABASE_URL` | The app login's address: the API, the worker and the commands | none: required | **yes** |
| `DATABASE_ADMIN_URL` | The master login's address: `prepare_db` only | none | **yes** |
| `DATABASE_MIGRATOR_URL` | The migrator login's address: `prepare_db` only | none | **yes** |
| `DATABASE_RETENTION_URL` | The retention login's address: the worker and `prepare_db` | none | **yes** |

**The assistant** (§2)

| Setting | What it is for | Default | Secret |
|---|---|---|---|
| `LLM_PROVIDER` | `none` (the assistant is off; everything else works), `anthropic`, `openrouter` or `ollama` | `none` | no |
| `LLM_MODEL` | The model. A Claude model is always named (`claude-haiku-5-5`, or `anthropic/claude-haiku-5.5` through OpenRouter); a Claude model with no known price is refused at start, because the spend caps would count it as free (Ollama is not priced). Empty with `ollama`: the local default | empty (`.env.example`: `claude-haiku-5-5`) | no |
| `LLM_EFFORT` | How hard a Claude model thinks: `low`, `medium` or `high` | `medium` | no |
| `LLM_MONTHLY_BUDGET_USD` | The month's LLM budget in USD; a day may use 10% of it (N-46) | `20` | no |
| `ANTHROPIC_API_KEY` | The key of Anthropic's API, with `LLM_PROVIDER=anthropic` | none | **yes** |
| `OPENROUTER_API_KEY` | The OpenRouter key, with `LLM_PROVIDER=openrouter` | none | **yes** |
| `OPENROUTER_URL` | OpenRouter's endpoint in Anthropic's format. Not forwarded by compose | `https://openrouter.ai/api` | no |
| `OLLAMA_URL` | The local model's address, with `LLM_PROVIDER=ollama` | `http://127.0.0.1:11434` (compose: `http://host.docker.internal:11434`) | no |

**Routing and traces**

| Setting | What it is for | Default | Secret |
|---|---|---|---|
| `ORS_API_KEY` | OpenRouteService's key for road travel times. Optional: without it every travel time is the straight-line estimate (R-RT1) | none | **yes** |
| `ORS_URL` | OpenRouteService's address. Not forwarded by compose | `https://api.heigit.org/openrouteservice` | no |
| `LANGFUSE_PUBLIC_KEY` | Langfuse's public key. Optional: without the keys, turns are recorded in `agent_runs` and `agent_tool_calls` only | none | **yes** |
| `LANGFUSE_SECRET_KEY` | Langfuse's secret key | none | **yes** |
| `LANGFUSE_BASE_URL` | The address Langfuse gives with the keys (EU or US). The code also accepts the older name `LANGFUSE_HOST` | `https://cloud.langfuse.com` | no |

**Email** (§9; read by the worker)

| Setting | What it is for | Default | Secret |
|---|---|---|---|
| `SMTP_HOST` | The mail server. Without it, an email is only written to the log; in-app notifications are unaffected | none (compose's worker: `mailpit`) | no |
| `SMTP_PORT` | The mail server's port | `1025` (compose's worker: `1025`) | no |
| `SMTP_USER` | The mail server's user name. With it the worker logs in, and asks for TLS first. Not forwarded by compose | none | **yes** |
| `SMTP_PASSWORD` | The mail server's password. Not forwarded by compose | none | **yes** |
| `SMTP_STARTTLS` | Whether to ask for TLS before logging in. Unset: on whenever `SMTP_USER` is set. Not forwarded by compose | unset | no |
| `EMAIL_FROM` | The sender of every email. Not forwarded by compose | `DawaLink <no-reply@dawalink.invalid>` | no |

**Read outside `config.py`**

| Setting | Read by | What it is for | Secret |
|---|---|---|---|
| `ADMIN_PASSWORD` | `python -m dawalink.ops.create_admin` | The new admin's password, for a run with no terminal to type it in | **yes** |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `docker-compose.yml` | The local database container's master login and database name; compose builds the master address from them | `POSTGRES_PASSWORD`: yes (local value in `.env.example`) |
| `MIGRATOR_DB_PASSWORD`, `APP_DB_PASSWORD`, `RETENTION_DB_PASSWORD` | `docker-compose.yml` | The passwords of the three logins `prepare_db` creates; compose builds their addresses | yes (local values in `.env.example`) |
| `VITE_API_URL` | the website's build | The API's address, built into the website (§12) | no |

### Start-up checks in AWS

With `APP_ENV=aws`, every process refuses to start on a setting that is fine on a laptop but unsafe on the internet, naming the setting and never its value (`config.py`, `_safe_for_aws`):

- `APP_SECRET_KEY` missing, shorter than 32 characters, or a value `.env.example` has ever published (the code keeps the SHA-256 hashes of those values, not the values);
- in demo mode, `DEMO_ACCOUNTS_PASSWORD` missing or a value `.env.example` has ever published, the local demo password included ([threat_model.md](threat_model.md) RR-17);
- a `WEBSITE_URL` that is not `https`: over `http` the login token would cross the internet in clear.

The worker also refuses an incomplete mail setting there (§9). In the design, secrets come from AWS Secrets Manager and are passed to the containers as environment variables at start; the API's role has no AWS permissions.

---

## 9. Email

- **Locally,** the worker sends every email to `mailpit` (`SMTP_HOST=mailpit`, `SMTP_PORT=1025`, set by compose for the worker), with no login and no TLS. Read them at `http://localhost:8025`, the links to confirm an email (CN-1) and to set a new password (CN-19) included. Nothing leaves the machine.
- **Without `SMTP_HOST`** (the tests, a worker run by hand), an email is only written to the log, and the worker logs `email_not_configured` when it starts. In-app notifications work either way.
- **With `SMTP_USER`,** the worker asks for TLS (STARTTLS) and checks the server's certificate, then logs in. The password never appears in a log or an error; a refused login is logged as `email_login_refused`, with the host and the code.
- An email is sent **at least once:** if the database fails just after the server accepted it, it goes again on the next pass. A failed email is retried, then marked DEAD with an alert (FX-7). An email queued for a client who deleted their account is dropped, never sent.
- **In the designed deployment,** the worker sends through Amazon SES's SMTP interface (`email-smtp.eu-west-1.amazonaws.com`, port 587 or 2587), with SES's SMTP credentials, from one address verified in SES, in SES's sandbox (it then sends only to verified addresses). With `APP_ENV=aws` **the worker refuses to start without a complete mail setting:** `SMTP_HOST`, a port other than 1025, 465 or 2465 (use 587 or 2587), `SMTP_USER` and `SMTP_PASSWORD`, STARTTLS not switched off, and an `EMAIL_FROM` with a real domain. An email only written to the log would be recorded as sent, and a new client would never get their link. Bounces are left to SES's suppression list; there is no bounce endpoint.

---

## 13. Logs

- **The API, the worker and the commands write JSON logs on standard output,** one object per line (`backend/src/dawalink/observability/logging.py`). Locally: `docker compose logs api worker`. In the design they go to CloudWatch Logs, one group per service, kept 30 days.
- **No personal data is logged.** An error of the database or of a schema is logged by its kind and place, never with its message, because the message repeats the values. The one secret a log can hold is an admin's authenticator key, when `create_admin` runs with `--print-key-without-terminal`: delete that log right after.
- **Alerts** are the app's own (R-AL), shown on the admin console's Health page. Nothing is sent to an outside alerting service.
- **Agent metrics:** every turn and tool call is recorded in `agent_runs` and `agent_tool_calls`, and in Langfuse when its keys are set.

---

## 15. Design choices

| ID | Choice | Reason |
|---|---|---|
| INF-D1 | **The system runs locally in Docker Compose;** there is no staging. The AWS deployment is designed, not carried out | Simple; one machine runs the whole system |
| INF-D2 | **The designed region is Ireland** (`eu-west-1`) | As fast as Frankfurt in a latency test from the development machine, and cheaper |
| INF-D3 | **The designed AWS setup is made by hand in the console;** there is no infrastructure as code and no pipeline | Simple |
| INF-D4 | **No domain:** the designed addresses are `*.cloudfront.net` | No cost or DNS work; the cross-site login and old TLS versions follow (§4.4) |
| INF-D5 | **Two CloudFronts and a public ALB** that accepts only CloudFront's addresses | No certificate needed, and visitors can't skip CloudFront |
| INF-D6 | **The login token travels in the `Authorization` header,** kept in `localStorage`; CORS for the website only; the server-side session is unchanged | Two sites: Safari blocks third-party cookies |
| INF-D7 | **Network:** public subnets for the ALB and the tasks, isolated subnets for the database, no NAT | The cheapest safe option |
| INF-D8 | **One image, two services, one-off commands;** a worker heartbeat check; `/health` always `200` with the database's status | A stuck worker restarts; a database outage doesn't kill the API |
| INF-D9 | **`prepare_db` runs before the services start or update;** migrations keep the previous version working | A failed migration changes nothing |
| INF-D10 | **Secrets in environment variables:** `.env` locally (ignored by git), Secrets Manager in the design; the API has no AWS permissions | Least privilege in a public repository |
| INF-D11 | **Email locally to a mailbox that keeps it on the machine;** in the design, SES from one verified address, in its sandbox, with no bounce endpoint | No email leaves the machine; no new public endpoint |
| INF-D13 | **Rollback is the previous task definition** in the design | Matches FO-2 |
| INF-D14 | **No CI pipeline:** the tests and the free checks run by hand; the repository is public | Simple; nothing secret goes into tracked files |
| INF-D15 | **Logs are JSON on standard output,** kept 30 days in the design; the app's own alerts on the admin's Health page, no outside alerting service | One place to read the logs and the alerts, with nothing more to run |
