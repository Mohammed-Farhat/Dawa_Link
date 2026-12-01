# DawaLink: Database Design

**Version:** v3.15 · **Date:** 2026-12-01
**Builds on:** `04_domain_rules.md` v4.1 (every rule ID referenced here is defined there) · `02` v3.0 · ADR-001–004 · [design review #2](reviews/design_review_02.md) · the professor's guidance (decision log §S)
**Database:** PostgreSQL 16 · SQLAlchemy 2.0 · Alembic
**Status:** ✅ v1.0 validated (DB-D1–DB-D10). **v3.15 (2026-12-01):** no schema change; the demo seed gives a demo world in all 26 districts (§9, BLD-D61). **v3.14, round A (2026-11-20 to 2026-11-22):** the ninth migration, `password_reset_tokens`, the 37th table ("Forgot my password", BLD-D47); the tenth, a client account can be DELETED and a queued email DROPPED ("Delete my account", BLD-D48); the retention login empties a deleted account (§7, §8); the catalog reads the Ministry's no-prescription list (§9, BLD-D50); the lock order names the user row and the escalation (§6). **v3.14, round B (2026-11-22 to 2026-11-23):** no schema change; an escalation's notes remember each team reply, which is what holds a chat for the team (§3.7, BLD-D52). **v3.8 adds the fifth migration** (§12, decision log BLD-D17): nothing waits for another brand, so `include_equivalents` leaves `claims` and `early_release_requests`; a new card kind, `other_brand`. **v3.7 fills the `areas` table from two files** (§9, decision log BLD-D15): our hand-written list and the places of OpenStreetMap; no schema change. **v3.6 adds the fourth migration** (§12, decision log BLD-D14): the `areas` table, the 35th, and the area a conversation's location comes from. **v3.4 adds the second migration** (build step 4, §12): where a claim came from, the pickup reminder's mark, and one open early-release request per claim. **v3.3 is the schema as built** (build step 3): §12 lists what changed while building and why (DB-D19–DB-D23). **v3.2 applies step 12** (`12`, decision log §V): the roles and migrations run through `prepare_db`, by hand, before each service update; no CI. **v3.1 applies the threat model** (`10`, decision log §T): random order and request numbers (DB-D1 amended) and the admins' TOTP secret (DB-D18).

**v3.0 applies the professor's guidance** (decision log §S):
- **locations:** a map pin on pharmacies, a reference point on districts, and the client's rounded location on conversations, requests and claims (kept out of the LLM context);
- **expiry fit:** `pickup_day` and `days_of_use` on orders, `days_of_use` on request items and claims, and a `fits()` function;
- a **travel-time cache**;
- no fixed minimum before expiry in `visible_listings`.

**v2.0 applied design review #2** (decision log §N):
- **no jobs table:** one clock check loop reads the deadlines on the rows;
- instant reservations, with no pickup code;
- the claim is the single "need";
- server-side **sessions** instead of refresh tokens;
- a **proposals** table so that cards come only from tools;
- a turn lease on conversations;
- ~~districts without coordinates~~ (reference points added back in v3.0).

---

## In short

- **37 tables in 7 areas:**
  - identity;
  - catalog;
  - inventory;
  - orders;
  - **agent** (requests, claims, early release, conversations, proposals, agent metrics);
  - admin;
  - operations (outbox, notifications, audit, app state).
- **Rules live in three layers.**
  1. **Database constraints and triggers** guard what must never break: no negative stock, terminal orders never change, a deadline never changes, one offer per path per claim, the audit log is append-only.
  2. **Services** enforce cross-row rules inside one transaction.
  3. **Tests** check everything, including reconciliation queries.
- **Time comes from the app clock.**
  - The zone and the policy price are computed from `expiry_date` and a **`today` passed in by the app**, never `CURRENT_DATE`.
  - Every deadline is computed from the app's `now` and **stored on its row**.
  - The clock check finds overdue rows with `WHERE deadline <= :now`.
- **Concurrency:**
  - row locks in a fixed order;
  - an advisory lock per medicine group for matching;
  - a **lease** for agent turns;
  - `SKIP LOCKED` in the clock check;
  - one idempotency key per order.
- **Privacy:**
  - PII lives in 3 user columns (`users.email`, `full_name`, `phone`), plus the client's **rounded location** on conversations, requests and claims, which is never sent to the LLM; a client who deletes their account has all of it erased at once (`04` R-AU10);
  - chats are stored redacted;
  - the audit log stores IDs, never PII values;
  - three database roles with least privilege.

---

## 1. Conventions

| Topic | Convention | Why |
|---|---|---|
| Primary keys | `uuid` (`gen_random_uuid()`) for business entities; `bigint identity` for high-volume logs (audit, messages, notifications, tool calls, outbox); `smallint` for districts | IDs can't be guessed in URLs; logs stay compact |
| Human references | `orders.ref` = `R-7K3Q2F`, `sourcing_requests.ref` = `Q-4HX9TM`: the prefix + **6 random characters** from an alphabet without look-alikes (`23456789ABCDEFGHJKLMNPQRSTUVWXYZ`: no 0/O or 1/I), generated by the app and regenerated on a unique-index collision (`10` TM-D4) | Readable and **unguessable**: the order number is what the client shows at the counter, so nobody can guess someone else's |
| Time | `timestamptz` stored in UTC; dates as `date`. **Business times are written from the app clock**; `created_at` may default to the database time, because it only orders "who came first" (`04` R-T11) | The simulated and demo clocks work |
| Money | `bigint` LBP (integers) | `04` R-C3 |
| Quantities | `int` units (`04` R-C4) | Box splitting needs no migration later |
| Enumerations | `text` + `CHECK (col IN (...))` | Easier to evolve than native enums in Alembic |
| Deletes | No hard deletes in normal flows (states instead). FKs are `ON DELETE RESTRICT` unless noted. Only retention jobs delete. | History and audit stay intact |
| Extensions | `pg_trgm` (fuzzy search), `citext` (case-insensitive email) | Search and unique emails |
| Open orders | `state IN ('OFFERED','RESERVED')`, used everywhere as "open" | `04` SM-5 |

---

## 2. Entity-relationship diagram (main relations)

```mermaid
erDiagram
    USERS ||--o| CLIENT_PROFILES : "is a client"
    USERS ||--o| PHARMACIES : "owns (pharmacist)"
    USERS ||--o{ SESSIONS : "logs in"
    DISTRICTS ||--o{ PHARMACIES : located_in
    DISTRICTS ||--o{ CLIENT_PROFILES : default_district
    PHARMACIES ||--o{ PHARMACY_HOURS : opens
    CATALOG_IMPORTS ||--o{ PRODUCTS : imported
    PRODUCTS ||--o{ PRODUCT_INGREDIENTS : contains
    PHARMACIES ||--o{ INVENTORY_UPLOADS : uploads
    INVENTORY_UPLOADS ||--o{ INVENTORY_UPLOAD_ROWS : stages
    PHARMACIES ||--o{ INVENTORY_ITEMS : holds
    PRODUCTS ||--o{ INVENTORY_ITEMS : of
    INVENTORY_ITEMS ||--o{ ORDERS : locks
    USERS ||--o{ ORDERS : places
    USERS ||--o{ SOURCING_REQUESTS : submits
    SOURCING_REQUESTS ||--|{ REQUEST_ITEMS : has
    REQUEST_ITEMS ||--o| CLAIMS : "waits with"
    USERS ||--o{ CLAIMS : "watches (kind=WATCH)"
    CLAIMS ||--o{ ORDERS : "offered / reserved for"
    CLAIMS ||--o{ EARLY_RELEASE_REQUESTS : "asks for"
    EARLY_RELEASE_REQUESTS ||--|{ EARLY_RELEASE_ASKS : asks
    PHARMACIES ||--o{ EARLY_RELEASE_ASKS : answers
    EARLY_RELEASE_ASKS ||--o| ORDERS : becomes_offer
    USERS ||--o{ CONVERSATIONS : has
    SOURCING_REQUESTS ||--|| CONVERSATIONS : thread
    CONVERSATIONS ||--o{ CHAT_MESSAGES : contains
    CONVERSATIONS ||--o{ PROPOSALS : "cards from tools"
    CONVERSATIONS ||--o{ AGENT_RUNS : runs
    AGENT_RUNS ||--o{ AGENT_TOOL_CALLS : calls
    CHAT_MESSAGES ||--o{ ANSWER_REPORTS : reported
    USERS ||--o{ ESCALATIONS : about
```

*Operations tables (`email_outbox`, `notifications`, `audit_events`, `abuse_flags`, `app_state`, verification tokens) reference users and entities by ID and are left out of the diagram for readability.*

---

## 3. Tables

Notation: **PK** primary key · **FK** foreign key · **U** unique · **NN** not null · *PII* personal data.

### 3.1 Identity and access

**`users`**
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| email | citext | NN, U · *PII*. A deleted account's becomes a placeholder that nobody can type or mail, unique by the account's ID (`04` R-AU10) |
| password_hash | text | NN (argon2id, `04` R-AU1). A deleted account's is a value no password matches |
| role | text | NN · `IN ('client','pharmacist','admin')` |
| full_name | text | NN · length 2–80 · *PII* · **never sent to the LLM**. A deleted account's is a fixed placeholder |
| phone | text | nullable · *PII* |
| email_verified_at | timestamptz | nullable |
| failed_logins / locked_until | smallint / timestamptz | `04` R-AU2 |
| totp_secret | bytea | Admins only: the TOTP secret, **encrypted** with a key from Secrets Manager (`04` R-AU6). `CHECK (role <> 'admin' OR totp_secret IS NOT NULL)` |
| totp_last_step | bigint | The last accepted 30-second step, so a code can't be used twice |
| signup_ip_hash | bytea | HMAC of the sign-up IP (not reversible), for `04` R-AU5. NULL when the address isn't known (in AWS, CloudFront's header missing, `04` R-AU8) and after the account is deleted |
| created_at / updated_at | timestamptz | NN |

**`client_profiles`** (1:1 with client users)
| Column | Type | Rules |
|---|---|---|
| user_id | uuid | PK, FK users |
| status | text | `IN ('UNVERIFIED','ACTIVE','PAUSED','SUSPENDED','DELETED')` (`04` SM-2; DELETED since the tenth migration, R-AU10) |
| deleted_at / emptied_at | timestamptz / timestamptz | When the client deleted the account (real time), and when the clean-up emptied what was left. `CHECK ((status = 'DELETED') = (deleted_at IS NOT NULL))` and `CHECK (emptied_at IS NULL OR deleted_at IS NOT NULL)`; a partial index on the accounts deleted and not yet emptied, for the clean-up |
| paused_until | timestamptz | `CHECK (status <> 'PAUSED' OR paused_until IS NOT NULL)` |
| district_id | smallint | FK districts |
| alternatives_ok_default | boolean | default false. "Tell me about other brands" (R-C10) |
| status_reason | text | admin reason for suspend or lift |
| first_name, middle_name, last_name | text | The name in parts (BLD-D40). `users.full_name` is the same name in one line, written by the one function that changes a client's name |
| birth_date | date | Read by no rule; never sent to the LLM, a pharmacy or an admin |
| home_area_id | smallint | FK areas: the home town, always inside `district_id` (checked by the service) |
| home_lat, home_lon | numeric(7,3) | A place the client saved on a map, rounded to about 100 m. `CHECK ((home_lat IS NULL) = (home_lon IS NULL))` |

**`search_history`** (BLD-D42): id bigint PK · client_id FK users · `query` text, `CHECK (length(query) BETWEEN 2 AND 60)` · searched_at (the app clock). Index (client_id, searched_at). A client's last searches, to search one again in a tap: read only by its client, never by the agent, a pharmacy or an admin's screen. The service keeps a name only if the catalog knows a medicine by it, so nothing else a client types in the box is stored. The same name again replaces its row; 20 rows per client at most (`04` N-53).

**`sessions`** (`04` R-AU3): id uuid PK · user_id FK · `token_hash` bytea U (the browser holds only the random token) · created_at · expires_at (7 days; admins 12 h) · last_seen_at · revoked_at.
- Index `(user_id) WHERE revoked_at IS NULL`, so logout, a password change or a suspension can revoke all of a user's sessions at once.
- Every API request looks up the session by hash: one indexed query.

**`email_verification_tokens`**: id uuid PK · user_id FK · `token_hash` bytea U · expires_at (24 h) · used_at.

**`password_reset_tokens`** (the ninth migration, 2026-11-20, BLD-D47): the same shape. id uuid PK · user_id FK (`ON DELETE RESTRICT`, indexed) · `token_hash` bytea U (the email holds the token; only its hash is stored) · expires_at (N-56, real time) · used_at. A link works once; a newer one ends the older ones when its email is written (`04` R-AU9).

**`districts`**: id smallint PK · name U · `governorate` text NN · `ref_lat`, `ref_lon` numeric(8,5): the point used when a client picks a district instead of sharing their location (`04` R-S2).

**`areas`** (added 2026-11-14, BLD-D14): id smallint PK · name NN · district_id FK · `other_names` text[] (other spellings, Arabic script) · `whole_district` boolean · `ref_lat`, `ref_lon` numeric(8,5): the area's centre. U (name, district_id). The places a client can name in chat instead of sharing a location (`04` R-S2): the 26 districts as a whole (same ids), the well-known neighbourhoods and towns written by hand (ids 101 to 999), then the towns and villages of OpenStreetMap (ids from 1000; BLD-D15). Reference data: the app only reads it.

**`pharmacies`**
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| owner_user_id | uuid | FK users, U (one account per pharmacy, P-D5) |
| name / address | text | NN |
| license_number | text | NN, U |
| phone | text | NN, U |
| district_id | smallint | FK |
| **lat / lon** | numeric(8,5) | NN: the **map pin** set at registration (`04` R-S2) |
| location_checked_at / _by | timestamptz / uuid | set by the admin at approval; emptied when the approved pharmacy moves its own address or pin, and set again when an admin confirms or corrects it ("pin to check", `04` SM-1, BLD-D33) |
| **pickup_days** | smallint | NN, default 1, `CHECK (pickup_days BETWEEN 1 AND 3)` (`04` N-6) |
| **auto_list_days** | smallint | NN, default 180, `CHECK (auto_list_days BETWEEN 0 AND 180)`. The pharmacy's own listing rule: its boxes are listed by themselves at this many days left or fewer; 0: never (`04` N-54, BLD-D44) |
| status | text | `IN ('PENDING','APPROVED','REJECTED','SUSPENDED')` (`04` SM-1) |
| info_requested | boolean | default false |
| status_reason | text | reject or suspend reason |
| approved_at, created_at, updated_at | timestamptz | |

**`pharmacy_hours`**: PK (pharmacy_id, weekday, seq).
- `weekday` 0–6 (0 = Monday); `seq` 1–2.
- `open_minute` 0–1439, `close_minute` 1–1440 (1440 = 24:00).
- `CHECK (open_minute < close_minute)`. Overlaps are checked in the service.

### 3.2 Catalog

**`catalog_imports`**: id uuid PK · file_name · `source_date` date · `lbp_per_usd` numeric(12,2) (the rate stated on the list, `04` R-C3) · rows_total · rows_imported · imported_at.

**`products`**
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| moph_code | int | NN, U: **the Ministry's own code**; what a new list is matched on |
| import_id | uuid | FK catalog_imports: the last import that contained the product (`04` R-C1) |
| registration_number, presentation_text, manufacturer | text | As in the source. The presentation is the pack: "30", "100ml". |
| moph_name | text | NN |
| search_name | text | NN, normalized (lowercase, no punctuation) · **GIN trigram index** |
| brand_generic | text | `IN ('B','G','BioTech','BioHuman')`, as the Ministry classes products; nullable |
| ingredients_raw, dosage_text, form_text | text | As in the source |
| form_group | text | e.g. `tablet`, `capsule`, `tablet_mr` (`04` R-C5) |
| atc_code | text | indexed |
| public_price_lbp | bigint | NN, ≥ 0 |
| units_per_pack | int | NN, default 1, ≥ 1 (INV-19) |
| prescription_required | boolean | NN, default **true** (`04` R-C7; drives the notice R-P1 only) |
| controlled | boolean | NN, default false (`04` R-C6) |
| equivalence_key | text | nullable (null = no equivalents); indexed. The ingredients with their strengths, the form group and the ATC code (`04` R-C5). |

**`product_ingredients`**: PK (product_id, position) · name · `name_normalized` (**GIN trigram**, so clients can search by ingredient) · strength_value numeric · strength_unit text.

**`pricing_tiers`**: min_days · max_days · discount_pct. Seeded from config (`04` N-4); read by the price function. This keeps a single source for the tiers. **Tiers can't overlap** (an exclusion constraint), so a number of days left has at most one discount.

### 3.3 Inventory

**`inventory_uploads`**
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| pharmacy_id | uuid | FK |
| status | text | `IN ('VALIDATED','APPLIED','DISCARDED','FAILED')` (`04` SM-4) |
| file_name | text | the file itself is **not stored** |
| rows_total / rows_ok / rows_error | int | |
| summary | jsonb | counts: new, changed, zeroed, warnings |
| errors | jsonb | first 500 row errors with "did you mean…" suggestions |
| created_by, created_at, applied_at | | |

**Partial unique index:** one VALIDATED upload per pharmacy:
`UNIQUE (pharmacy_id) WHERE status = 'VALIDATED'`.

**`inventory_upload_rows`** (staging): PK (upload_id, row_no) · product_id FK · batch · expiry_date · quantity int ≥ 0. Rows are kept only between VALIDATED and APPLIED/DISCARDED, then deleted (`ON DELETE CASCADE` from the upload).

**`inventory_items`**
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| pharmacy_id, product_id | uuid | FK, NN |
| batch | text | NN |
| expiry_date | date | NN |
| qty_on_hand | int | NN, ≥ 0 |
| qty_reserved | int | NN, ≥ 0, **`CHECK (qty_reserved <= qty_on_hand)`** (INV-1) |
| splittable | boolean | default false (`04` R-C4) |
| listing_control | text | `IN ('LIVE','LISTED','PAUSED')`, default `'LIVE'`. LIVE: follows the pharmacy's rule · LISTED: listed by hand · PAUSED (`04` SM-3) |
| price_override_lbp | bigint | nullable, ≥ 0; ≤ public price enforced by a **trigger** (INV-5) |
| last_edited_at | timestamptz | the last upload or manual edit (stale-inventory reminder, N-16) |
| created_at / updated_at | | |

**Unique:** (pharmacy_id, product_id, batch, expiry_date) (`04` R-U1).
**Indexes:** (product_id, expiry_date) for search; (pharmacy_id, expiry_date) for the pharmacy views.
**Zone and price are never stored** (R-T9); see §5.

### 3.4 Orders (the order covers the reservation)

**`orders`**
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| ref | text | U (`R-7K3Q2F`, random, §1): the order number the client shows at the counter |
| client_id | uuid | FK users |
| pharmacy_id, inventory_item_id, product_id | uuid | FK. product_id is copied in for limit queries. |
| equivalence_key | text | Copied at creation, for the per-group cap (R-L2) |
| source | text | `IN ('search','assistant','request','watch','early_release')` |
| claim_id / request_item_id / early_release_ask_id | uuid | nullable FKs |
| group_id | uuid | nullable; shared by the orders of one **group reserve** (R-RQ6) |
| state | text | the 10 states of `04` SM-5 |
| qty_requested | int | > 0 |
| qty_locked | int | NN, ≥ 0. **`CHECK (state IN ('OFFERED','RESERVED') OR qty_locked = 0)`**: terminal orders hold no stock. |
| qty_picked_up | int | nullable; set at PICKED_UP |
| **pickup_day / days_of_use** | date / smallint | chosen by the client (`04` R-F3, R-F2); the box fits them (INV-25) |
| price_snapshot_lbp | bigint | NN, ≥ 0; **can't change (trigger)** (INV-5) |
| offer_expires_at | timestamptz | **`CHECK (state <> 'OFFERED' OR offer_expires_at IS NOT NULL)`** |
| deadline | timestamptz | **`CHECK (state <> 'RESERVED' OR deadline IS NOT NULL)`**; **never changes once set (trigger)** (INV-15) |
| counts_as_no_show | boolean | set at O4; an admin may clear it after a contest (`04` R-N3) |
| contested_at | timestamptz | when the client pressed [I picked it up]: one contest per missed trip, set on every box of it (`04` R-N3). A trip is the orders of one `group_id`, or one order alone (`04` R-N1) |
| close_reason | text | `IN ('not_available','client_cancel','declined','expired','withdrawn','system')` |
| idempotency_key | text | NN; **`UNIQUE (client_id, idempotency_key)`**: one key per order: the client sends one `Idempotency-Key` per tap, and a group reserve stores `<key>:<position>` for each of its orders (DR2-A12, `06` API-D5) |
| created_at, reserved_at, closed_at, updated_at | timestamptz | |

**Indexes and constraints:**
- **`UNIQUE (claim_id, source) WHERE state = 'OFFERED'`**: at most one offer per path per claim (INV-20). The path is `source`: `watch` or `request` for matching, `early_release` for early release.
- `(client_id) WHERE state IN open`, for the 5-open-orders limit (R-L1).
- `(pharmacy_id, state)`, for the pharmacy's reservations list.
- `(inventory_item_id) WHERE state IN open`, for reconciliation (INV-2).
- **Clock check:** `(deadline) WHERE state = 'RESERVED'` and `(offer_expires_at) WHERE state = 'OFFERED'`.
- `(request_item_id)`, `(claim_id)` and `(group_id)`.

**Trigger `orders_guard`** (BEFORE UPDATE): rejects any change to a **terminal** order (INV-4), any change to `price_snapshot_lbp`, and any change to a `deadline` that is already set. **The one exception** on an `EXPIRED_NO_SHOW` order: setting `contested_at` once, and changing `counts_as_no_show` from true to false (`04` R-N3).

### 3.5 Agent: sourcing requests, claims, early release

**`sourcing_requests`** (`04` SM-8)
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| ref | text | U (`Q-4HX9TM`, random, §1) |
| client_id | uuid | FK |
| state | text | `IN ('OPEN','CLOSED')` |
| outcome | text | `IN ('FULFILLED','PARTIAL','UNFULFILLED','CANCELLED')`; `CHECK ((state='CLOSED') = (outcome IS NOT NULL))` |
| district_id | smallint | FK (the client's district, for display) |
| **loc_lat / loc_lon / loc_source** | numeric(7,3) ×2 / text | the client's location for this request, **rounded to ~100 m** (N-43); `loc_source IN ('shared','district','area')`; never sent to the LLM; purged with the request |
| alternatives_ok | boolean | NN |
| **ends_at** | timestamptz | NN: creation + the search window (`04` N-11), from the app clock |
| window_checked_at | timestamptz | set when the window check (N-24) has run, so it runs once |
| escalated | boolean | default false |
| idempotency_key | text | `UNIQUE (client_id, idempotency_key)` |
| created_at / closed_at | timestamptz | |

**Indexes:**
- `(client_id) WHERE state = 'OPEN'`, for the 2-open-requests limit;
- `(ends_at) WHERE state = 'OPEN'`, for the clock check.

**`request_items`**: id uuid PK · request_id FK · `position` 1–5 (U with request_id) · product_id FK · `qty` 1–3 · **`qty_secured`** 0–qty (units in its RESERVED or PICKED_UP orders; checked by reconciliation, INV-18) · **`days_of_use`** smallint NN default 1 (`04` R-F2) · max_price_lbp nullable · `state IN ('SEARCHING','PROPOSED','WAITING','SECURED','UNAVAILABLE','CANCELLED')` · updated_at.

**`claims`**: the **single "need" object**, one table for **watches** and **waiting request items** (`04` SM-7, R-PRI)
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| kind | text | `IN ('WATCH','REQUEST_ITEM')` |
| client_id | uuid | FK |
| request_item_id | uuid | U, nullable; `CHECK ((kind='REQUEST_ITEM') = (request_item_id IS NOT NULL))` |
| product_id | uuid | FK |
| equivalence_key | text | copied in: one allocator per medicine group, and the per-group cap (R-L2). A claim is only ever offered its own `product_id` (R-C10) |
| district_id | smallint | for display |
| **loc_lat / loc_lon** | numeric(7,3) | the client's rounded location; the reach is travel time from here (N-23) |
| **days_of_use** | smallint | NN, default 1; only boxes that fit are offered (`04` R-F1) |
| max_price_lbp | bigint | nullable |
| qty / qty_missing | int / int | qty 1–3; `qty_missing` 0–qty (R-W4) |
| ends_at | timestamptz | NN (the search window) |
| state | text | `IN ('ACTIVE','OFFER_PENDING','FULFILLED','EXPIRED','CANCELLED')` |
| created_at / closed_at | timestamptz | **`created_at` + `id` is the priority order** (first come, first served) |

**Constraints and indexes:**
- `UNIQUE (client_id, product_id) WHERE kind='WATCH' AND state IN ('ACTIVE','OFFER_PENDING')`: one live watch per product (R-W2).
- **Matching:** `(equivalence_key, created_at, id) WHERE state = 'ACTIVE'`.
- **Clock check:** `(ends_at) WHERE state IN ('ACTIVE','OFFER_PENDING')`.

**`claim_skips`**: PK (claim_id, inventory_item_id) · skip_until. A claim that declined an offer or let it expire skips that item for 24 h (`04` O10).

**`early_release_requests`**: id uuid PK · client_id · **claim_id FK NN** (the need; DR2-A7) · product_id · qty · `state IN ('OPEN','FULFILLED','UNFULFILLED','CANCELLED')` · idempotency_key (U with client) · created_at · closed_at. Index `(client_id) WHERE state='OPEN'` (≤ 5).

**`early_release_asks`**
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| er_request_id | uuid | FK; `UNIQUE (er_request_id, pharmacy_id)` |
| pharmacy_id | uuid | FK |
| inventory_item_id | uuid | FK: the **private** item. **Never returned to the client or agent** (INV-8). |
| product_id | uuid | copied in, for the 7-day decline memory |
| state | text | `IN ('ASKED','ACCEPTED','DECLINED','EXPIRED','WITHDRAWN')` |
| respond_by | timestamptz | NN: now + the answer time (N-13), from the app clock |
| accepted_qty / accepted_price_lbp | int / bigint | set on ACCEPTED; price ≤ public price |
| decline_reason | text | a code (no free text reaches the agent, R-AG8) |
| created_at / answered_at | | |

**Indexes:**
- `(pharmacy_id, created_at)`, for the 10-asks-per-day limit (R-E3);
- `(pharmacy_id, product_id, answered_at) WHERE state='DECLINED'`, for the 7-day decline memory;
- `(respond_by) WHERE state='ASKED'`, for the clock check.

### 3.6 Conversations and agent operations

**`conversations`** (ADR-001)
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK |
| client_id | uuid | FK |
| kind | text | `IN ('chat','request')` |
| request_id | uuid | U, nullable; `CHECK ((kind='request') = (request_id IS NOT NULL))` |
| status | text | `IN ('ACTIVE','ARCHIVED')` |
| case_state | jsonb | NN, default `{}`: the agent's working memory (items in focus, constraints, plans shown, pending proposals) |
| **loc_lat / loc_lon / loc_source / loc_set_at** | numeric(7,3) ×2 / text / timestamptz | the location shared in this chat, rounded. **Kept out of `case_state`**, so it's never loaded into the LLM context (INV-24). |
| **loc_area_id** | smallint | FK areas: the area the client named, when the location is its centre. Set exactly when `loc_source = 'area'` (a check), so the name the agent is told is never stale. |
| **turn_lease_until / turn_owner** | timestamptz / text | the turn lease (`04` R-AG2, N-27) |
| **pending_turn_at / turn_attempts** | timestamptz / smallint | a decision event waiting for a turn (`04` R-AG4); retries (SM-12) |
| **followup_at** | timestamptz | one follow-up scheduled by the agent (`07` AG-D11, `04` N-39); cleared when the turn runs |
| last_activity_at / created_at | timestamptz | |

- `UNIQUE (client_id) WHERE kind='chat' AND status='ACTIVE'` gives one active chat per client (D9).
- Indexes `(pending_turn_at) WHERE pending_turn_at IS NOT NULL` and `(followup_at) WHERE followup_at IS NOT NULL`, for the clock check.

**`chat_messages`**: id bigint PK · conversation_id FK (`ON DELETE CASCADE`) · `seq` (U with conversation) · `author IN ('client','agent','system','admin')` · `kind IN ('text','card','timeline','event')` · `text_redacted` (**PII removed before insert**, INV-10) · `cards` jsonb (**proposal IDs** for agent cards; template data for system cards) · agent_run_id FK nullable · created_at.
- Decision events are stored as `kind='event'` system messages, so the next turn reads them from the history (R-AG4).

**`proposals`**: cards come only from tools (`04` R-AG7, INV-21)
| Column | Type | Rules |
|---|---|---|
| id | uuid | PK (sent by the tap) |
| conversation_id | uuid | FK (`ON DELETE CASCADE`) |
| client_id | uuid | FK: only this client can use it |
| kind | text | `IN ('reserve','reserve_group','accept_offer','cancel','request_summary','constraint_change','remove_item','other_brand')`. `other_brand` is the one kind a tap can't execute: it shows where another brand is (R-C10) |
| payload | jsonb | NN: the exact content shown (items, quantities, prices, pharmacy); the card is rendered from it |
| agent_run_id | uuid | FK: which turn created it (traceability) |
| expires_at | timestamptz | NN: 2 h (`04` N-30), or the offer's own expiry for `accept_offer` |
| used_at | timestamptz | one use |
| created_at | timestamptz | |

When a tap arrives, the API checks the owner, `used_at IS NULL`, `expires_at > now` and that the tap matches the payload (a group tap may untick items, but never add any), then **re-validates the action** as if it were new.

**`agent_runs`**: one row per agent turn. It holds **no PII** and is **kept after the conversation is purged** (metrics).
| Column | Type |
|---|---|
| id | uuid PK |
| conversation_id | uuid FK `ON DELETE SET NULL` |
| request_id | uuid FK nullable |
| mode | `IN ('assistant','sourcing')` |
| trigger | `IN ('client_message','request_submitted','decision_event','followup','window_check')` |
| model, prompt_version | text |
| started_at, ended_at, latency_ms | |
| tokens_in, tokens_out, cost_usd numeric(10,6) | |
| tool_calls, tool_errors, retries | smallint |
| outcome | `IN ('ok','fallback','error','guardrail_blocked','budget_exceeded')` |
| langfuse_trace_id | text |

**`agent_tool_calls`**: id bigint · agent_run_id FK · tool · ok · error_code · latency_ms · created_at. **This gives tool failure rates without depending on Langfuse retention.**

**`answer_reports`** (👎): id uuid · message_id FK `ON DELETE SET NULL` · client_id · reason · comment (≤ 500) · **`snapshot` jsonb**: a redacted copy of the reported reply and its context, so a regression case survives the 30-day chat purge · `state IN ('NEW','DISMISSED','CONFIRMED')` · category · reviewed_by · exported_at · created_at.

### 3.7 Admin

**`escalations`**: id uuid · client_id · conversation_id (`ON DELETE SET NULL`, so the 30-day chat purge isn't blocked) · request_id nullable · `reason IN ('client_asked_human','emergency_claim','cannot_resolve','window_ending','suspicious','complaint')` · `summary` (≤ 300) · `notes` jsonb (later escalations appended while this one is open) · `state IN ('OPEN','IN_PROGRESS','RESOLVED')` · resolution_note · resolved_by · created_at · resolved_at.
- `UNIQUE (client_id) WHERE state <> 'RESOLVED'` gives one open escalation per client; a new one is **appended** to `notes` (`04` SM-9).
- `notes` (jsonb, appended to, never rewritten) also holds, since 2026-11-22 to 2026-11-23, notes of the app's own kinds: `replied` (one per team reply: the conversation, the message's `seq`, and `at` on the app clock), `answered_in` (a reply went to a chat the case did not come from) and `contested_order` (the reservation of a contested missed pickup). **Whether a chat is held for the team** (`04` SM-9, N-55) is worked out from the case's state and its `replied` notes, never stored (BLD-D52). No migration: the column was already there. A case answered before replies were remembered holds nothing.
- Admin replies are stored as `chat_messages` with `author='admin'`.
- **There is no priority column anywhere:** priority can't be changed (`04` R-PRI4).

**`abuse_flags`**: id uuid · `subject_type IN ('client','pharmacy')` · subject_id · `rule IN ('no_show_pause','guardrail_repeat')` · `severity IN ('low','high')` · evidence jsonb (IDs only) · `state IN ('OPEN','DISMISSED','ACTIONED')` · action · resolved_by · created_at · resolved_at.
`UNIQUE (subject_type, subject_id, rule) WHERE state='OPEN'` merges duplicate open flags.

### 3.8 Operations

**There is no jobs table** (DR2-A10). The clock check (§6) reads the deadlines on the rows: `orders.offer_expires_at`, `orders.deadline`, `sourcing_requests.ends_at`, `claims.ends_at`, `early_release_asks.respond_by`, `conversations.pending_turn_at`, `conversations.followup_at`, `email_outbox.next_attempt_at`.

**`email_outbox`**: id bigint · user_id FK · template · params jsonb (**no email address stored**; it's resolved at send time) · `dedupe_key` U · `state IN ('QUEUED','SENT','FAILED','DEAD','DROPPED')` (DROPPED since the tenth migration: not sent on purpose, its recipient deleted the account, `04` SM-12) · attempts · next_attempt_at · last_error · created_at · sent_at.
Index `(next_attempt_at) WHERE state IN ('QUEUED','FAILED')`.

**`notifications`**: id bigint · user_id · type · payload jsonb · `dedupe_key` U (one per event per recipient, R-NT) · read_at · created_at. Index `(user_id, created_at DESC)`.

**`audit_events`** (append-only)
| Column | Type |
|---|---|
| id | bigint PK |
| occurred_at | timestamptz |
| actor_type | `IN ('CLIENT','PHARMACY','ADMIN','AGENT','SYSTEM')`: the rules' own list of actors |
| actor_id | uuid nullable |
| entity_type, entity_id | text, uuid |
| action | text (e.g. `order.reserve`, `order.not_available`, `claim.allocate`, `pii.view`, `clock.advance`) |
| before / after | jsonb (**IDs and states only, never PII values**) |
| reason | text |

Indexes: (entity_type, entity_id, occurred_at) and (occurred_at).
**Append-only:** the app login has `INSERT, SELECT` only. A trigger rejects every UPDATE and TRUNCATE, from anyone, and every DELETE except by the retention login. The retention task deletes rows older than 1 year, with the cutoff taken from the app clock (§12).

**`travel_time_cache`**: PK (pharmacy_id, origin_cell, mode) · `origin_cell` text (the client's rounded location) · `mode IN ('car','walk')` · minutes int · km numeric(6,2) · `source IN ('road','straight')` · computed_at. Entries older than 24 h (N-43) are ignored and purged daily (`04` R-RT1).

**`app_state`**: key text PK · value jsonb · updated_at. Small system values:
- `daily_tasks_last_run`, so the once-a-day tasks run once even across restarts;
- `demo_clock_offset_seconds`, read only in demo mode (`04` R-DEMO).

---

## 4. Where each invariant is enforced

| Invariant (`04` §6) | Database | Service | Test |
|---|---|---|---|
| INV-1 `0 ≤ reserved ≤ on_hand` | **CHECK** | | constraint test |
| INV-2 `reserved` = sum of open locks | | Same transaction as every lock change | **Reconciliation query** (below) + race tests |
| INV-3 client limits (offers of one claim count once) | | Under a client row lock (§6) | concurrent-create tests |
| INV-4 terminal orders frozen | **Trigger** `orders_guard` | | trigger test |
| INV-5 price bounds, snapshot frozen | CHECK ≥ 0 + **triggers** | | |
| INV-6 controlled never listed | | Filtered in every query; rejected at creation | property test |
| INV-7 picked up once, own pharmacy, before the deadline | State CHECKs + terminal trigger | Ownership + deadline check | API test |
| INV-8/9 privacy | | API and tool schemas never expose those columns | contract tests |
| INV-10 no PII in LLM traffic | | Redaction before insert and before every LLM call. A message written to the team while it holds the chat is stored redacted like any client message | trace scan test |
| INV-11 agent never creates orders | | No code path from tools to order creation | architecture test |
| INV-12 one hold per unit | `qty_locked` accounting | Matching under an advisory lock | |
| INV-13 audit for every change | | Written in the same transaction | |
| INV-14 timed states have deadlines | **CHECKs** on `offer_expires_at`, `deadline`; NN on `ends_at`, `respond_by` | | constraint test |
| INV-15 deadline never changes | **Trigger** | | |
| INV-16 visibility | **One SQL function** (§5) used everywhere | | |
| INV-17 deterministic allocation (first come, first served) | `ORDER BY created_at, id` | Advisory lock per equivalence key | repeat-run test |
| INV-18 secured ⇔ units reserved or picked up | | Same transaction as O1/O2/O3/O9 | reconciliation query |
| INV-19 units | **CHECK** | | |
| INV-20 one offer per path per claim | **Partial unique** `(claim_id, source) WHERE OFFERED` | Withdraw the others on accept (O9) | race test: accept two offers at once |
| INV-21 cards from proposals | FK from the tap to `proposals` | Owner, expiry, one use, re-validation | API test with a forged payload |
| INV-22 request hours | | Checked at creation with the app clock | boundary tests (07:59, 08:00, 20:00) |
| INV-23 no pharmacy text to the LLM (except the approved name) | | Tool output schemas carry codes, numbers, IDs and the pharmacy name only | schema test |
| INV-24 no coordinates to the LLM | Location columns live outside `case_state` | Tools return minutes, km and area names only. Areas to look in (`04` R-S2) go to the tools as names and are turned into districts by code | trace scan test |
| INV-25 only boxes that fit | `fits()` function | Checked in search, tools, taps, matching and offer acceptance | boundary tests |

**Example reconciliation query (INV-2):** run in tests and once a day by the clock check, which raises an alert on any row.
```sql
SELECT ii.id, ii.qty_reserved, COALESCE(SUM(o.qty_locked), 0) AS locked
FROM inventory_items ii
LEFT JOIN orders o ON o.inventory_item_id = ii.id
     AND o.state IN ('OFFERED','RESERVED')
GROUP BY ii.id
HAVING ii.qty_reserved <> COALESCE(SUM(o.qty_locked), 0);
```

---

## 5. Derived values: visibility, price, area (never stored)

`today` is **always a parameter supplied by the app clock**, never `CURRENT_DATE`. The evaluation's simulated clock, the demo clock and the tests can then control time.

```sql
-- Policy price (04 SM-3), tiers from the pricing_tiers table (04 N-4)
-- As built: whole-number maths only, and never above the public price (INV-5).
-- NULL when no tier covers the days left: the box is outside the published window.
CREATE FUNCTION effective_price_lbp(public_price bigint, override bigint, days_left int)
RETURNS bigint LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN override IS NOT NULL THEN LEAST(GREATEST(override, 0), public_price)
    ELSE (SELECT public_price * (100 - t.discount_pct) / 100 / 1000 * 1000
          FROM pricing_tiers t
          WHERE days_left BETWEEN t.min_days AND t.max_days)
  END
$$;

-- The only definition of "visible to clients" (INV-16)
CREATE FUNCTION visible_listings(p_today date) RETURNS TABLE (...) LANGUAGE sql STABLE AS $$
  SELECT ii.id, ii.pharmacy_id, ii.product_id, ii.expiry_date,
         ii.qty_on_hand - ii.qty_reserved AS qty_available,
         effective_price_lbp(p.public_price_lbp, ii.price_override_lbp, ii.expiry_date - p_today) AS price_lbp
  FROM inventory_items ii
  JOIN products p    ON p.id = ii.product_id
  JOIN pharmacies ph ON ph.id = ii.pharmacy_id
  WHERE ph.status = 'APPROVED'
    AND NOT p.controlled
    AND ii.qty_on_hand - ii.qty_reserved >= 1
    AND ii.expiry_date BETWEEN p_today AND p_today + 180        -- NEAR_EXPIRY (04 N-1): no fixed minimum
    AND (ii.listing_control = 'LISTED'                          -- by hand, or by the pharmacy's own rule
         OR (ii.listing_control = 'LIVE' AND ph.auto_list_days > 0
             AND ii.expiry_date <= p_today + ph.auto_list_days)) -- (04 SM-3, N-54; the eighth migration)
$$;

-- Expiry fit (04 R-F1): the box is still valid on the last day of use
CREATE FUNCTION fits(expiry date, pickup_day date, days_of_use int)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT expiry >= pickup_day + (days_of_use - 1)
$$;

-- Area label (district / governorate), for display only; ranking uses travel time (04 R-S3)
CREATE FUNCTION area_rank(client_district smallint, pharmacy_district smallint)
RETURNS smallint LANGUAGE sql STABLE AS $$
  SELECT CASE WHEN client_district = pharmacy_district THEN 0
              WHEN c.governorate = p.governorate THEN 1 ELSE 2 END
  FROM districts c, districts p
  WHERE c.id = client_district AND p.id = pharmacy_district
$$;
```

Travel times aren't computed in SQL: the routing service is called from Python (`04` R-RT1). The window bounds (0, 180) and the early-release zone (181–270) are literals in the migration, which must stay a fixed record. Tests compare every function with the Python rules over all boundaries, so a changed number can't go unnoticed (§12). A fifth function, `expiry_zone(days_left)`, gives the zone itself.

---

## 6. Concurrency and the clock check

**Global lock order** (prevents deadlocks): `client_profiles` → `users` → a user's links (`email_verification_tokens`, `password_reset_tokens`) → `inventory_items` (sorted by id) → `orders` → request rows (`sourcing_requests`, `request_items`, `claims`, `early_release_*`) → `escalations` → `conversations`. **The client's profile is the first lock of a flow that changes what a client has**, and since 2026-11-20 of the client's own account actions too; the conversation is the last. A flow may skip a step.

| Operation | Pattern |
|---|---|
| **Reserve / group reserve** (O1, R-RQ6) | 1. `SELECT … FROM client_profiles WHERE user_id = :client FOR UPDATE`. This serializes one client's creations, so the limits (R-L1, R-L2) can't be raced.<br>2. `SELECT … FROM inventory_items WHERE id = ANY(:ids) ORDER BY id FOR UPDATE`.<br>3. Check availability for **every** ticked item. If any fails → roll back (**all or none**).<br>4. `UPDATE qty_reserved`; `INSERT orders` (state RESERVED, deadline from the app clock, shared `group_id`, one idempotency key each); update linked items and claims; `INSERT audit_events`; queue PN-4 and CN-3.<br>5. `COMMIT`.<br>A duplicate `idempotency_key` → return the existing order. |
| **Accept an offer** (O9) | Lock the client → the items held by **all** of the claim's open offers (sorted) → those orders → the claim. Reserve the accepted one; withdraw the others (INV-20); commit. |
| **Pharmacy [Picked up] / [Not available]** (O2, O3) | Lock the item, then the order; re-check that the state is RESERVED and the pharmacy is the owner; update both; update the linked item and claim; for a decision event, add an `event` message and set `pending_turn_at` on the conversation; audit; commit. Two clicks at once → the second finds a terminal order and returns "already done". |
| **Matching / allocation** (R-PRI) | 1. `pg_advisory_xact_lock(hashtext('match:' || equivalence_key))`: one allocator per medicine group.<br>2. Load the candidate ACTIVE claims `ORDER BY created_at, id` (deterministic, INV-17) and the available items within reach.<br>3. Lock the candidates' `client_profiles` (sorted by id), then the items (sorted by id), following the global order.<br>4. Allocate in order: **skip** clients who aren't ACTIVE or are at a limit (R-PRI3); create OFFERED orders while stock remains; update the claims; audit with the reason. |
| **Agent turn** (R-AG2) | **Lease:** `UPDATE conversations SET turn_lease_until = :now + interval '2 min', turn_owner = :me WHERE id = :id AND (turn_lease_until IS NULL OR turn_lease_until < :now) RETURNING id`. No row → busy. The lease is renewed during long turns and cleared at the end. **No database connection is held while the LLM thinks.** After a crash, the lease simply expires. |
| **Clock check** (`04` R-T10) | Every pass (N-26) runs a few small queries, each selecting due rows, for example `SELECT id FROM orders WHERE state='OFFERED' AND offer_expires_at <= :now ORDER BY offer_expires_at LIMIT 50 FOR UPDATE SKIP LOCKED`. Each row is handled in **its own transaction** with a state re-check, so two workers or a restart never process a row twice. The steps, in order (as built, `services/clock_check.py`):<br>1. expire offers;<br>2. expire reservations;<br>3. expire asks;<br>4. end early-release requests whose asks all ended;<br>5. pickup reminders (N-8);<br>6. lift pauses that ran out;<br>7. the window check;<br>8. end windows;<br>9. end watches;<br>10. matching sweep;<br>11. emails;<br>12. empty the accounts their clients deleted (retention login, since 2026-11-20);<br>13. the daily tasks (via `app_state`).<br>Pending agent turns run in the worker's own loop (`07` §14). |
| **Upload apply / manual edit** (SM-4, R-U3) | Lock the upload and every affected item (sorted); apply R-U1–R-U5; delete the staging rows; commit; run matching for the affected equivalence keys. |
| **An account's own action** (`04` R-AU4, R-AU7, R-AU10) | **Delete my account:** the client's profile, then the user's row (the password check), then what they have going in the global order (items, orders, request rows); in the same transaction the conversations are archived, the open escalations closed and the queued emails dropped. **A confirmation link, a sign-up again for an unconfirmed email:** the profile, the user's row, then the link. **A reset link** (R-AU9): the user's row, then the link (a reset touches no client row). A change of the client's own details, saved place or last searches takes the profile first and finds a deleted account refused, so nothing is written back onto the emptied rows. Race tests: `tests/races/test_account_races.py`. |
| **Reply to or close an escalation** (`04` SM-9) | The escalation, then each conversation it posts in (a reply, the `team_closed` card), then the client's notification. No profile lock. |
| **Empty a deleted account** (`04` R-AU10, the clean-up) | A task of the clock check under the retention login: the profile row `FOR UPDATE SKIP LOCKED`, one account per transaction, then its chats, notifications, emails, sessions, links and last searches are deleted and `emptied_at` is set. |

---

## 7. Privacy and security

| Topic | Design |
|---|---|
| **Where PII lives** | `users.email`, `users.full_name`, `users.phone`, plus the client's **location**: rounded to ~100 m, stored only on conversations, requests and claims, purged with them, and **never sent to the LLM** (INV-24). Pharmacy pins are business addresses, not PII. |
| Chats | Stored **redacted** (`text_redacted`): known account identifiers and phone/email patterns removed before insert and before any LLM call |
| Pharmacy text | Decline reasons are codes; nothing typed by a pharmacy is passed to the agent except its admin-approved name (`04` R-AG8) |
| Audit log | IDs and states only. Admin views of personal data are logged as `pii.view` events. |
| Email | The address is resolved at send time, not copied into the outbox |
| Secrets | Password hashes (argon2id), session and token hashes, and the admins' TOTP secrets encrypted with a key from Secrets Manager. No plain-text secrets in tables. |
| **Database logins** | `dawalink_migrator` owns the tables and runs migrations and imports; nothing else uses it.<br>`dawalink_app` (the API and the worker): reads and writes rows; **read-only on the catalog and reference data; INSERT and SELECT only on `audit_events`**; no schema changes; no deletes except staged upload rows, opening hours, claim skips and a client's own search history.<br>`dawalink_retention`: deletes what has passed its retention time, and erases the location on kept requests and claims. **Since 2026-11-17 (the owner's Q49)** it also deletes a pharmacy registration whose email was never confirmed: for that it may delete rows of `users`, `pharmacies`, `pharmacy_hours` and `email_outbox`, and read **only the columns that find such a registration**, never an email, a name, a phone, a password hash or a licence. A client, or a pharmacy with stock or reservations, can't be deleted by it: the rows that hang on them are in tables it may not touch. **Since 2026-11-20** (`04` R-AU10) it also empties an account its client deleted: it deletes `password_reset_tokens` rows like the other links, may read only `user_id`, `status` and `emptied_at` of `client_profiles` (never a name, a date of birth or a place) and may set only `emptied_at`, which also lets it lock the row; the chats, notifications, emails, sessions, links and last searches it deletes are tables it could already delete from. Nothing else.<br>`prepare_db` creates them with the master login and rebuilds their privileges from the lists in `db/roles.py` on every run (`12` §7). |
| At rest / in transit | RDS encryption at rest; TLS required for connections; credentials in Secrets Manager |

---

## 8. Retention (run by the clock check's daily tasks, `04` R-RET)

| Data | Rule |
|---|---|
| Conversations, messages, proposals | Delete 30 days after `last_activity_at` (chat) or the request's `closed_at` |
| `agent_runs`, `agent_tool_calls` | Kept (no PII); `conversation_id` set to NULL when the conversation is deleted |
| `answer_reports.snapshot` | Kept while the report is open or exported to regression (redacted) |
| Notifications | 90 days |
| Sessions, verification tokens and reset tokens | Deleted after expiry, use or revocation |
| An account its client deleted (`04` R-AU10) | **At once, by the app in the deletion's transaction:** the name, phone, date of birth, district, town, saved place and settings; the email and password become placeholders; the sign-up address hash; the last searches; the locations on the client's requests and claims; conversations archived, open proposals expired, queued emails DROPPED. **Within seconds, by the clean-up** (a clock-check task with the retention login): the conversations with their messages and proposals, notifications, every outbox row of the user, sessions, verification and reset tokens, search history; then `emptied_at`. **Kept, naming nobody:** the user and profile rows (DELETED), orders, requests and claims without a location, the audit log, `agent_runs` and `agent_tool_calls`, answer reports, escalations (their conversation set to NULL) |
| A pharmacy registration whose email was never confirmed | Deleted with its login once it is older than 24 real hours and no confirmation link is still good or still waiting to be sent (the owner, 2026-11-17, Q49) |
| Client location | Deleted with its conversation, request or claim |
| `search_history` | Rows older than 30 days (N-53); a client's [Clear] deletes theirs at once |
| `travel_time_cache` | Rows older than 24 h (N-43) |
| Audit events | 1 year (retention role) |
| Upload staging rows | Deleted at apply or discard (inline) |

---

## 9. Seeding, import and migrations

| What | How |
|---|---|
| **Catalog** | Four commands, run inside `backend/`:<br>1. `python -m dawalink.ops.fetch_moph --date <list date>` downloads the Ministry's price list (.xls) and its drug database pages into `backend/data/moph/`. The Ministry's own files there are **never committed** (decision log O5); the catalog built from them (`catalog.csv`, `catalog.json`) **is committed since 2026-12-01** (BLD-D60), so these four commands are only for building it again from a newer list;<br>2. `python -m dawalink.ops.fetch_otc_list` downloads the Ministry's no-prescription list (a PDF) into the same folder and writes the products it names to `otc_list.csv` beside it (since 2026-11-22, BLD-D50);<br>3. `python -m dawalink.ops.build_catalog` joins them into `catalog.csv` (the date and exchange rate are read from the list) and marks the products the no-prescription list names by their code **and** registration number (`04` R-C7);<br>4. `python -m dawalink.ops.import_catalog` creates a `catalog_imports` row, then inserts or updates products (matched on the Ministry's code) and their ingredients.<br>The import applies the team file `backend/data/catalog_overrides.toml` (controlled medicines, optional no-prescription ingredient words, empty on purpose, and corrections for single products).<br>**A database that already has a catalog:** `prepare_db` imports only into an empty catalog, so on one that has a catalog it sets the prescription marks again from `catalog.csv`, both ways (`catalog/importer.py`, `refresh_prescription_marks`). The notice is put back by the code alone; it is taken away only when the code, the registration number and the name all match. Running it again changes nothing. Tested in `tests/db/test_catalog_import.py`. |
| Districts | `backend/data/districts.csv` (26 districts, 9 governorates, a reference point each; written by `prepare_db`) |
| Areas | Two files, written by `prepare_db` after the districts (1,853 places in all):<br>• `backend/data/areas.csv`, **written by hand:** the 26 districts as a whole and 94 well-known neighbourhoods and towns, each with the ways people spell it. A row here wins over the map's row for the same place;<br>• `backend/data/areas_osm.csv`, **generated from OpenStreetMap** (© OpenStreetMap contributors, Open Database License): 1,733 towns, villages and neighbourhoods with their centres and their English, French and Arabic names. Do not edit it by hand.<br>**To build it again**, inside `backend/`: `python -m dawalink.ops.fetch_osm_places` (one small download, kept outside git), then `python -m dawalink.ops.build_areas`. A place keeps its id; a place the map dropped stays listed.<br>**The join rules** (`dawalink/osm_places.py`): a place in no district we know is left out; inside a district a name means one place; names are plain Latin or Arabic letters only (`10` TH-58).<br>The hand-written centres are the map's own since 2026-11-14 (Beirut as a whole and 9 places the map has no point for are still by hand). |
| Pricing tiers | Seeded from config (`04` N-4) |
| Admins | A `create_admin` command (the only way to create an admin, A-D1). Built with logins, in build step 7. |
| **Demo and simulation data** | `python -m dawalink.ops.seed_demo --seed 42`: invented pharmacies, stock and clients (BLD-D61, 2026-12-01). **Same seed → same data** (reproducibility); the expiry dates are counted from the day of the seed. **60 pharmacies and 40 clients, in each of the 26 districts,** written as two lists in `ops/seed_demo.py` (`DEMO_PHARMACIES`, `DEMO_CLIENTS`) and listed for a person in [`demo_accounts.md`](demo_accounts.md), which the command writes with `--list`. **Each pharmacy stands at the centre of a named town or neighbourhood of its district** (BLD-D43): the place its entry names, or the named place nearest to the district's centre; a random point put some in the sea. A place we don't list fails a test. **Stock:** 120 to 420 medicines per pharmacy by its size; about 85 well-known names on most shelves; one medicine in one to three batches with different expiry dates, from 2 days to 3 years; no controlled medicine, no hospital injectable. Each pharmacy has its own listing rule (N-54), opening hours and pickup days. Names, phone numbers and licence numbers are invented; the phones start with `+961 2` (no Lebanese area or mobile code we know of starts with 2). A client's home is a district, a town, or a place on the map, never both. The accounts get one password from the `DEMO_ACCOUNTS_PASSWORD` setting. |
| **Migrations** | Alembic; one reviewed revision per change to the schema; functions and triggers live in migrations. `upgrade` and `downgrade` are run on a real Postgres before committing. A migration keeps the previous version working (add first, remove later). In AWS, `prepare_db` runs `upgrade head` as a one-off ECS task before each service update, and downgrades are never run there (`12` §7). |

---

## 10. Database tests

*Built in step 3 (`backend/tests/db/`): the constraint, trigger, function, login and migration tests. The concurrency and clock-check tests come with the services, in step 4.*

- **Constraints and triggers:** each CHECK, partial unique index and trigger has a test that tries to break it. A test fails if a constraint is added without one.
- **Concurrency:** two connections race:
  - for the last unit;
  - on a group reserve against a single reserve;
  - two pharmacists pressing [Picked up] on the same order;
  - the client accepting two offers of the same claim;
  - two matching runs on the same group.

  Exactly one wins, and the invariants hold.
- **Clock check:**
  - two workers at once → no row is processed twice;
  - killed mid-pass → the next pass finishes the work.
- **Reconciliation queries** (INV-2, INV-18) run after every integration test.
- **Time,** with the injected clock:
  - visibility and price at d = −1, 0, 180, 181;
  - the expiry fit at its boundaries (expiry = last day of use, and one day before it);
  - request hours at 07:59, 08:00 and 20:00;
  - pickup days across closed days, "today" near closing time (N-42), and the deadline never after the expiry date.

---

## 11. Decisions

| ID | Decision | Choice | Why | Validated |
|---|---|---|---|---|
| DB-D1 | Keys | **UUID** for business entities + readable refs (`R-…`, `Q-…`), **random** (amended by §T, TM-D4); `bigint` for logs | Unguessable IDs and refs; readable codes; compact logs | ✅ 2026-10-13 (refs amended 2026-10-22, §T) |
| DB-D2 | Enumerations | **text + CHECK** (not native enums) | Easy to evolve with migrations | ✅ 2026-10-13 |
| DB-D3 | Watches and waiting request items | **One `claims` table** | One matching and priority implementation (R-PRI) | ✅ 2026-10-13 |
| DB-D4 | Upload processing | **Staging table** until Apply, then deleted; the file itself is not stored | Clear "summary before apply"; nothing sensitive kept | ✅ 2026-10-13 |
| DB-D5 | Where invariants live | **Triggers only for "must never break"**; everything else in services + tests | Strong guarantees without hiding business logic in the database | ✅ 2026-10-13 |
| DB-D6 | Time | **`today` and `now` always passed by the app** (never `CURRENT_DATE`) | The simulated and demo clocks work | ✅ 2026-10-13 |
| DB-D7 | Pricing tiers | **A table seeded from config** | One source for tiers; SQL can sort by price | ✅ 2026-10-13 |
| DB-D8 | Agent metrics | **Own tables (`agent_runs`, `agent_tool_calls`)** besides Langfuse | Survive Langfuse's 30-day retention; join with outcomes (cost per fulfilled request) | ✅ 2026-10-13 |
| DB-D9 | Reported answers | **Keep a redacted snapshot** | Regression cases survive the chat purge | ✅ 2026-10-13 |
| DB-D10 | Database roles | **migrator / app / retention** with least privilege | Security requirement; the audit log can't be tampered with by the app | ✅ 2026-10-13 |
| DB-D11 | Timers | **No jobs table:** a clock check reads the deadlines on the rows | Simpler; nothing can get stuck; the simulation just advances the clock | ✅ 2026-10-13 (review #2) |
| DB-D12 | The need | **The claim is the single need**; early release points to a claim; one offer per path (partial unique) | No double offers; limits stay correct | ✅ 2026-10-13 (review #2) |
| DB-D13 | Cards | **`proposals` table**; a tap sends a proposal ID | What the client sees is what the button does | ✅ 2026-10-13 (review #2) |
| DB-D14 | Login | **`sessions` table** (opaque token) instead of refresh tokens | Less code; instant revocation | ✅ 2026-10-13 (review #2) |
| DB-D15 | Agent turn lock | **A lease on `conversations`** instead of a session advisory lock | No connection held during LLM calls; expires after a crash | ✅ 2026-10-13 (review #2) |
| DB-D16 | Locations | **Pharmacy pin; district reference points; the client's location rounded to ~100 m** on conversations, requests and claims, outside `case_state` | The routes the professor asked for, with the least personal data and none of it reaching the LLM | ✅ 2026-10-20 (§S) |
| DB-D17 | Expiry fit and travel times | **`pickup_day` / `days_of_use` columns + a `fits()` function; a 24 h travel-time cache** | One definition of "fits"; fewer calls to the routing service | ✅ 2026-10-20 (§S) |
| DB-D18 | Admin two-factor login | **`users.totp_secret` (encrypted) + `totp_last_step`** | The admin is the most powerful account (`10` TM-D8) | ✅ 2026-10-22 (§T) |
| DB-D19 | Catalog source | **The Ministry's price list joined with its drug database pages;** products keyed by the Ministry's code | The price list alone has no ingredients | ✅ 2026-11-12 (build; decision log BLD-D3) |
| DB-D20 | SQL functions | **Whole-number maths; frozen literals compared with the Python rules by tests;** `expiry_zone()`; tiers can't overlap | One behavior in SQL and Python; a migration stays a fixed record | ✅ 2026-11-12 (build, Claude) |
| DB-D21 | Logins | **Four addresses, fixed login names, grants rebuilt from lists** | Least privilege that can't drift | ✅ 2026-11-12 (build, Claude) |
| DB-D22 | Audit log | **Append-only for everyone; only the retention login deletes** | No rule depends on the database's clock | ✅ 2026-11-12 (build, Claude) |
| DB-D23 | Commands and files | **`python -m dawalink.ops.…`; `catalog_overrides.toml`; `districts.csv`** | One image; no extra library | ✅ 2026-11-12 (build, Claude) |

---

## 12. As built (build step 3, 2026-11-12)

The schema is the first migration, `backend/migrations/versions/20261112_1816_initial_schema.py`; the models are in `backend/src/dawalink/db/models/`. What changed from v3.2, and why:

| Change | Why |
|---|---|
| **The catalog comes from two Ministry sources, joined** (DB-D19) | The price list (.xls) has no ATC code, no brand/generic and no ingredients. Those are on the Lebanon National Drugs Database web pages. Without ingredients there is no "same medicine, another brand". |
| **The "same medicine" key includes the ATC code** | Found in the real list: 4 groups mixed different uses, because a form doesn't always say what a product is for (eye and ear drops, a mouth gel and a skin gel, two kinds of insulin). With the ATC code in the key, none do. |
| `products` gains `moph_code` (unique), `registration_number`, `presentation_text`, `manufacturer` | The Ministry's code is the key a new list is matched on, so a product keeps its ID. The presentation is the pack ("30", "100ml"), which the price list does have. |
| `brand_generic` has four values: `B`, `G`, `BioTech`, `BioHuman` | That is what the Ministry uses |
| **The price function uses whole numbers and caps at the public price;** tiers can't overlap (an exclusion constraint) (DB-D20) | The v3.2 formula used decimals, had no cap, and returned two rows if tiers overlapped |
| A new function `expiry_zone(days_left)` | One SQL definition of the zones, for early release too |
| **Frozen numbers, guarded by tests** (DB-D20) | A migration can't import the app's numbers, or changing a number would silently change old migrations. `tests/db/test_functions.py` compares every SQL function with the Python rule over all boundaries. |
| **The audit log's delete rule is by login, not by age** (DB-D22) | A trigger can't ask "older than 1 year" without the database's own clock (DB-D6). Only the retention login may delete; its task passes the cutoff from the app clock. Nobody can update or truncate. |
| `audit_events.actor_type` uses the rules' own list: `CLIENT`, `PHARMACY`, `ADMIN`, `AGENT`, `SYSTEM` | One list instead of two spellings |
| `escalations.conversation_id` is `ON DELETE SET NULL` | With the default it would have blocked the 30-day chat purge |
| **Four database addresses, fixed login names, grants rebuilt from lists on every run** (DB-D21) | `prepare_db` needs the master and migrator logins; the API and worker get only the app login. The app login can't write the catalog, the reference data or the schema. `tests/db/test_roles.py` connects as each login. |
| **Commands are modules in the one image** (`python -m dawalink.ops.…`), and the catalog rules file is TOML (DB-D23) | One image for everything (`12` §6); TOML needs no extra library |
| Checks added: order and request numbers must have the right shape; a reservation needs a pickup day; an accepted early-release ask needs its quantity and price | Cheap guards for rules that already existed |

**The catalog on 2026-11-12** (the Ministry's list of 11 November 2026, rate 89,500 LBP per USD):

| Step | Products |
|---|---|
| On the price list | 5,739 |
| With a price | 5,725 |
| Matched to the drug database, and imported | **5,628** (98.3%) |
| Left out: not clear which database row it is / not in the database | 95 / 2 |
| With an equivalence key | 5,467 |
| With at least one equivalent (another product with the same key) | 3,405 |
| Flagged as controlled | 168 |

**Added by the services (build step 4, the second migration):**

| Change | Why |
|---|---|
| `claims.source` (`search`, `assistant` or `request`) | An offer's card must be posted where the need was created: the chat, the request's thread, or nowhere for a watch made from the search page. The claim is the only row that knows. |
| `orders.reminder_sent_at`; since the seventh migration `orders.next_reminder_at`, with an index on the reservations that still have a reminder due | The pickup reminders (N-8). The next moment is on the row, and the clock check finds what is due from it, as for every other deadline (R-T10). `reminder_sent_at` is the last one sent. |
| A unique index: one OPEN early-release request per claim | Two agent turns, or one turn retried, can't ask the same pharmacies twice for one need (R-AG6). |

**How the services use the database** (`backend/src/dawalink/services/`):
- a service never commits: the caller opens one transaction per tap or per clock-check row, and follow-up work (matching, closing a request) runs after the commit, each in its own transaction;
- rows are locked in one order everywhere: the client, the inventory items (sorted), the orders, the request's rows and claims, then the conversation;
- matching takes an advisory lock per medicine group, so two runs never allocate the same box;
- the daily purge runs with the retention login, and every cutoff comes from the app clock.

**Tested in step 4:** the races of §10 with two real connections (`tests/races/`: the last box, a double tap, two tabs at a limit, two [Picked up] clicks, two offers for one need, two matching runs, two workers and one email; and the clock check against a tap: a no-show against [Picked up], a no-show against a new reservation of the same box, an offer expiring against accept), the clock-check tasks, the reconciliation of INV-2 and INV-18 after **every** service test and every race, cancelling open orders when a product becomes controlled, and the retention task with its real login.

**Added by the agent (build step 5, the third migration):**

| Table | Column | Why |
|---|---|---|
| `agent_runs` | `llm_calls` smallint, `tokens_cached` int | How many times the model was asked in the turn, and how many input tokens came from its prompt cache: the cost of a turn depends on both |
| `agent_runs` | `guardrails` jsonb, `redactions` smallint | What the guards caught in the turn (a list of types: `injection`, `clinical`, `card`, `pii`, `language`, `recommended`, `internals`, `no_reply`, `model_refusal`), and how many personal details were removed from the client's message. §3.6 said these come from "outcome, events"; a turn has one outcome, so they needed columns. |
| `chat_messages` | `client_message_id` uuid, unique with the conversation | The website chooses it for each message a client sends; the same message sent twice is stored once (`06` §6.6) |
| `chat_messages` | `quick_replies` jsonb | The chips under an agent reply |

**Stored in existing columns:**
- `proposals.payload` also holds `card`: the title and lines the card shows, written by code when the tool creates it, plus `recommended` and `prescription_notice`. A card is rendered from this and nothing else (R-AG7).
- `conversations.case_state` also holds `read_up_to` (the last message the previous turn read) and `followups_used`. Code writes them; the model is not shown them.
- `agent_runs` gets its row **when a turn starts**, with `outcome` empty, because cards and tool calls point at it. The save completes it.
- `conversations.turn_owner` is the turn's own run ID: the save is refused unless that turn still holds the lease.

**Tested in step 5:** the new unique rule (`tests/db/test_more_constraints.py`); two turns taking one lease, an event at the moment a turn is saved, and a double tap on a card, each with two real connections (`tests/races/test_agent_races.py`).

**Changed for other brands (2026-11-14, the fifth migration, decision log BLD-D17):**

| Table | Change | Why |
|---|---|---|
| `claims`, `early_release_requests` | `include_equivalents` dropped | Nothing waits for another brand any more (R-C10): matching and early release use the claim's own product. A column that could say "yes" would contradict the rule |
| `proposals` | `kind` also accepts `other_brand` | The "another brand" card. Its payload holds the pharmacy's id; the phone number is read when the card is displayed and is never stored in the card's text, which the model sees |

Going back restores the two columns as false for every row and deletes the `other_brand` cards. `sourcing_requests.alternatives_ok` and `client_profiles.alternatives_ok_default` stay: they now mean "tell me about other brands".

**Tested:** `tests/services/test_matching.py`, `test_early_release.py`, `test_requests.py` (new stock of another brand makes no offer; no pharmacy is asked about one; a request that allows other brands still waits for its own medicine), `tests/agent/test_other_brand.py`.

**Added for named areas (2026-11-14, the fourth migration, decision log BLD-D14):**

| Table | Column | Why |
|---|---|---|
| `areas` (new) | see §3.1 | Our own list of places a client can name in chat. A table, like `districts`: a conversation points at the area it uses, and the app login can only read it |
| `conversations` | `loc_area_id` smallint, FK `areas` | Which area the location is the centre of. With it, code tells the agent "the area the client named, Hamra (Beirut)" without a coordinate |
| `conversations` | check `area_only_for_its_source` | `loc_source = 'area'` and `loc_area_id` go together. When the client later shares their phone's location, the area must be cleared in the same write |
| `conversations`, `sourcing_requests` | `loc_source` also allows `'area'` | A request started from the chat keeps where its location came from |

A request copies the point and its source; its thread also copies `loc_area_id`. Claims copy the point only, as before.

**Tested:** the two new rules (`tests/db/test_more_constraints.py`); the areas file (`tests/db/test_seed_and_prepare.py`): every district can be named as a whole from the same point as picking it, every centre lies within 6 km (Beirut) or 25 km of its district's reference point, and no two hand-written areas are written alike. Since BLD-D15 also the generated file: every place is in Lebanon and in a district we know, its names are plain letters, its ids start at 1000, the file carries the map's credit, and across both files a name means one place inside a district. The join itself is tested with invented places (`tests/unit/test_osm_places.py`); the test database holds the hand-written areas only, so no test depends on what the map says today.

**Slice 7a (2026-11-16): no table changed.** Logins use `users` (`failed_logins`, `locked_until`, `totp_secret`, `totp_last_step`, `signup_ip_hash`), `sessions` and `email_verification_tokens` as designed. Their times are real time, not the app clock's (`04` R-T11): they are compared with `created_at` columns, which are real time too (DB-D6).

**The sixth migration (2026-11-18, decision log BLD-D40):** `client_profiles` gets `first_name`, `middle_name`, `last_name`, `birth_date`, `home_area_id` (FK `areas`) and `home_lat` / `home_lon` with the check `home_place_is_whole`. Existing clients get their one name split at its first space. Going back drops the columns. No table is added (35). The clean-up's database login reads none of the new columns (§7).

**Tested:** the new check (`tests/db/test_constraints.py`); the profile's rules through the API (`tests/api/test_client_profile.py`).

**The seventh migration (2026-11-18, decision log BLD-D42):** `orders` gets `next_reminder_at`, and the index of reservations waiting for a reminder is now on it; the reservations open at that moment get one last reminder, 2 hours before their deadline. A new table, `search_history` (§3.1), the 36th; the app's login may delete its rows (a client clears their own list), and the clean-up's login deletes the old ones. `client_profiles.district_id` was already optional: a client who gives only a place on the map has none. Going back drops the column and the table.

**Tested:** the table's check and the 36 tables (`tests/db/test_constraints.py`, `tests/db/test_schema.py`); the reminders' moments (`tests/unit/domain/test_reminders.py`, `tests/services/test_clock_check.py`); the last searches through the API, the purge included (`tests/api/test_search_by_name.py`).

**The eighth migration (2026-11-19, decision log BLD-D44):** `pharmacies` gets `auto_list_days` (every pharmacy starts at 180, which is what happened before); `inventory_items.listing_control` may also be `LISTED`; `visible_listings` is replaced, with the same columns, so everything that reads it reads it as before. Going back turns the boxes listed by hand into ordinary ones and drops the column.

**Tested:** the function against `domain/inventory.py` on every edge: the day a box reaches the pharmacy's number and the day before, 180 and 181 days, and "never" with a box that expires today (`tests/db/test_functions.py`); the new check (`tests/db/test_constraints.py`).

**The ninth migration (2026-11-20, `e5b0c3a9d417`, decision log BLD-D47):** a new table, `password_reset_tokens` (§3.1), the 37th, shaped like `email_verification_tokens`. The app login reads and writes it; the retention login deletes its used and expired rows (§7, §8). Going back drops the table, and the links still good stop working.

**The tenth migration (2026-11-20, `f3c8a1d6b920`, decision log BLD-D48):** `client_profiles.status` may be `DELETED`, with `deleted_at` and `emptied_at` and their two checks, and a partial index on the accounts deleted and not yet emptied (§3.1); `email_outbox.state` may be `DROPPED` (§3.8). The retention login gets the few columns it needs on `client_profiles` (§7). **Going back is refused while a deleted account exists:** its row would fit none of the statuses left. Otherwise DROPPED emails become DEAD and the columns go. The head of the chain is now `f3c8a1d6b920`; `prepare_db` must run (migrations and grants) before a worker that empties deleted accounts.

**Stored in existing columns (round A):** `proposals.payload.card` may also hold `box` (the card's price, saving, expiry, days of use, the pharmacy's hours on the pickup day and the travel time, shown by the website as search shows a box) and `screen_lines` (the card's lines as the screen shows them); the model reads the card's `lines` only, as before. Cards stored earlier have neither. `users.signup_ip_hash` may be NULL when the address isn't known (the column was already nullable).

**Tested:** the 37 tables (`tests/db/test_schema.py`); the new unique token, the DELETED checks (`tests/db/test_more_constraints.py`); what the retention login may read and set on `client_profiles` (`tests/db/test_roles.py`); the clean-up of a deleted account and of reset tokens (`tests/services/test_daily.py`); the deletion and the reset through the API (`tests/api/test_account_deletion.py`, `tests/api/test_password_reset.py`); a deletion against a case being opened, a confirmation link, a sign-up again, and two resets at once, with two real connections (`tests/races/test_account_races.py`).

**Round B (2026-11-22 to 2026-11-23, decision log BLD-D51, BLD-D52): no schema change, no migration.** An escalation's `notes` gain the `replied` kind, one per team reply, and whether a chat is held for the team is worked out from them (§3.7). The numbered pages of the website count each list's rows with the very statement that reads the page (`services/paging.py`). **Tested:** `tests/api/test_escalation_holds.py`, `tests/api/test_counted_pages.py`.
