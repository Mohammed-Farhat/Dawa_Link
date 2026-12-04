# DawaLink: API

This page is the contract of DawaLink's HTTP API: **every action** the website can ask the server to do, and **every interface between the main components** (the browser, the API, the agent, the worker and the database). For each endpoint it gives:
- who may call it;
- what goes in;
- what comes out;
- which errors are possible.

The exact, machine-readable contract is [openapi.json](openapi.json), **generated from the code** (§9). A test fails when the committed file and the code differ, and the website's TypeScript types are generated from it.

---

## In short

- **REST + JSON** under `/api/v1`, at an address of its own, separate from the website's, so it uses CORS (§2.1).
- **One login token** (a server-side session), sent in the `Authorization` header. Every endpoint checks the **role**, the **account status** (verified, paused, approved…) and **ownership**. Someone else's object always looks like "not found".
- **One error format** with stable codes (`NOT_ENOUGH_STOCK`, `OUTSIDE_REQUEST_HOURS`, …). The frontend and the tests rely on the code, never on the message text.
- **Three kinds of buttons, three paths:**
  1. **search page** → `POST /reservations` (no agent involved, ever);
  2. **agent cards** → `POST /proposals/{id}/execute` (the card was created by a tool; the server re-checks everything);
  3. **system cards** (offers, status) → the object's own endpoint (`/offers/{id}/accept`).
- **The agent doesn't call this HTTP API.** Its tools call the same Python services in-process. The API is for people's taps; the tools are for the agent's work ([agent.md](agent.md)).
- **Chat:** a message returns a short **SSE stream** of progress, then the **complete, already-checked reply**. **Request threads and new cards:** the page **polls** for new messages every few seconds.
- **The taps that create carry an `Idempotency-Key`**, so a double tap or a network retry never creates two things.
- **A client's location never travels in an address (a URL):** every call that takes one is a `POST` with the location in its body.

---

## 1. Conventions

| Topic | Convention |
|---|---|
| Base URL | `http://localhost:8000/api/v1` when run locally ([configuration.md](configuration.md)). The API has an origin of its own, not the website's. |
| Format | JSON (UTF-8) in and out, except the upload (multipart), the template and errors downloads (CSV), and the chat stream (SSE). |
| Field names | `snake_case`. |
| IDs | UUIDs (strings). Human references: `ref` = `R-7K3Q2F` (order, shown at the counter) and `Q-4HX9TM` (sourcing request). They're **random**, so they can't be guessed ([database.md](database.md) §1, [threat_model.md](threat_model.md) TM-D4). Searching a ref ignores case, spaces and the dash (`r7k3q2f` finds `R-7K3Q2F`). |
| Time | ISO 8601 in **UTC** (`2026-10-20T19:00:00Z`). The frontend displays Beirut time. Responses that show time-based state include `server_now` (the **app clock**, so the demo clock works, [rules.md](rules.md) R-DEMO). Dates (`expiry_date`) are `YYYY-MM-DD`. |
| Money out | Integer **LBP** + `usd_approx` (computed on the server with the configured rate, rules.md R-C3), for example `{"lbp": 716000, "usd_approx": 8.0}`. |
| Money in | `{"amount": 10, "currency": "USD"}` or `{"amount": 900000, "currency": "LBP"}`. The server converts to LBP; checks are always done in LBP. A reservation and an early-release answer send a price as `…_lbp` integers. |
| Quantities | Integer units (rules.md R-C4). The UI says "packs". |
| Pagination | Lists that page take `cursor` (the number of rows to skip, 0 to 1,000,000) and `limit` (default 20, at most 50, N-31), and answer `{items, next_cursor, total}` (`POST /listings/search` names its count `total_found`, and the messages of a conversation come 50 at a time by default). `total` is the number of rows the list's filters match, counted by the statement that reads the page (`services/paging.py`): the same on every page, and given with an empty page too. The audit log and the notifications go on "before this ID" (`cursor` is the last ID seen) and also take `offset`, the rows to skip after it. Short lists (offers, watches, requests, early-release asks, chats) answer `{items, server_now}` in one piece. The website shows N-59 rows a page. |
| Idempotency | `POST /reservations`, `POST /offers/{id}/accept` and `POST /proposals/{id}/execute` require the header `Idempotency-Key: <uuid>` (`400 IDEMPOTENCY_KEY_REQUIRED` otherwise). The frontend makes a new one per tap. Repeating a key on `POST /reservations` returns the **original result**. A card creates with a key of its own (`proposal:<id>`), and a group reserve stores one key per order (`<key>:<position>`, database.md §3.4). The other creating calls take no key, because a repeat creates nothing: a second watch on the same medicine is `WATCH_EXISTS`, a new stock file replaces the one waiting, the same box twice is `ITEM_EXISTS`, and a chat message carries its own `client_message_id`. |
| Request ID | Every response has `X-Request-ID`. It also appears in error bodies and in all logs and traces for that request. |
| Caching | Every `/api` response has `Cache-Control: no-store`. |
| Size limits | A JSON body is at most 64 KB, refused before it is read (`413 BODY_TOO_LARGE`). A file may be sent only to `/pharmacy/inventory/uploads`, at most 5 MB (N-15, `413 FILE_TOO_LARGE`). **A body sent without its length (in chunks) is refused on every path:** its size couldn't be known before reading it. |
| Input bounds | **Every number the API takes has an upper bound** (`api/schemas/common.py`): a list's `cursor`, `after_seq`, a price in LBP, a money amount, a district's number (1 to 32,767). A number no column can hold is `422`, never the database's own error. **A zero byte** (`%00` in an address, `\u0000` in a body) is `422`: PostgreSQL can't store one in a text. **A body that is not UTF-8** is `422` on `body`. |
| Plain-language status | Reservations (the client's and the pharmacy's) and request items carry `status_text` in plain words ("Reserved: pick up by Tue 21:00"), so the UI never shows raw states ([user_flows.md](user_flows.md) §1.1). The same state reads differently on each side of the counter: the pharmacy reads "Hand over by today 21:00" or "Cancelled by the client: put the box back". |

---

## 2. Authentication and authorization

### 2.1 Session
- `POST /auth/login` creates a **server-side session** (rules.md R-AU3, database.md `sessions`). **One module knows how a login works** (`services/auth.py`): passwords (argon2id), sessions, confirmation and reset links, the admins' TOTP.
- **Admins** also send a one-time `totp_code` from their authenticator app (rules.md R-AU6). A wrong or missing code gets the same `INVALID_CREDENTIALS` as a wrong password, and counts toward the lockout.
- The response body is `{me, token, expires_at}`: a random `token`, valid 7 days (admins: 12 h), and when it ends. The frontend keeps the token in `localStorage` and sends it on every call, including the chat stream:

  `Authorization: Bearer <token>`

  The server stores only the token's hash. **Why not a cookie:** the website and the API are two different origins, and browsers block third-party cookies (Safari does by default). An XSS bug could read this token, so the website's Content Security Policy matters (threat_model.md RR-13).
- **Logout or a suspension** revokes the session at once: the next request gets `401 UNAUTHENTICATED`. **A password change** ends the account's other sessions and keeps the one that made it. So do confirming the email, setting a new password from a reset link and deleting the account, which end **every** session of the account (rules.md R-AU3).
- **What protects a login is counted in real time, never on the demo clock:** sessions, lockouts, confirmation links, the sign-up and resend limits (rules.md R-T11). Moving the demo clock never logs anyone out.
- **CSRF protection:** the login is a header the page adds itself, never a cookie, so another site can't make the browser send it. In addition, every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) must carry an `Origin` header equal to the website's address; otherwise it gets `403 ORIGIN_REJECTED` (`api/middleware.py`, `OriginCheckMiddleware`).
- **CORS:** the API allows only the website's address, the methods `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, and the headers `Authorization`, `Content-Type` and `Idempotency-Key`, and exposes `X-Request-ID`. Preflight answers are cached for 2 hours.

### 2.2 The three checks on every endpoint
1. **Role:** `client`, `pharmacist` or `admin`. Wrong role → `403 FORBIDDEN`.
2. **Status gates:**
   - **Client** (rules.md SM-2):

     | Status | Can |
     |---|---|
     | UNVERIFIED | Search only (`403 EMAIL_NOT_VERIFIED` elsewhere) |
     | PAUSED | Everything except reserving, accepting offers, and creating requests or watches (`403 CLIENT_PAUSED`, with `paused_until`) |
     | SUSPENDED | Can't log in (`403 ACCOUNT_SUSPENDED`) |
     | DELETED | Can't log in: its email and password are gone, so it is answered like an email nobody has (rules.md R-AU10) |
   - **Pharmacy** (rules.md SM-1):

     | Status | Can |
     |---|---|
     | PENDING / REJECTED | Only see and edit its registration, and resubmit |
     | APPROVED | Everything |
     | SUSPENDED | Only see its reservations and mark them picked up or not available |

     Anything else → `403 PHARMACY_NOT_APPROVED`.
3. **Ownership:** a client sees only their own reservations, requests, watches, conversations and proposals. A pharmacy sees only its own reservations, inventory and asks. **Someone else's object returns `404 NOT_FOUND`**, never `403`, so IDs can't be probed for existence.

### 2.3 Privacy in responses
- A pharmacy **never** receives a client's name, email, phone, district, location or messages (rules.md INV-9). It sees the order number, product, units, price, times and the "prescription needed" flag.
- **The client's location** goes from the browser to the API in a request's body, never in an address: a browser's history, a proxy and an access log keep addresses. It's stored rounded, and **never sent to the LLM** (INV-24). To compute travel times, the API sends **only the rounded point, with no identity**, to the routing service (rules.md R-RT1, threat_model.md §4.3). Responses show travel times and area names (`location: {source, label}`), never a client's point. **A client's saved place** is sent back only by `GET /me/home-place`, to its owner.
- **A pharmacy's own place is public**, like its address: `PharmacyCard.pin` is what [Directions] and the map need (ui_design.md §11).
- A client **never** receives private inventory or which pharmacy holds it (rules.md INV-8), except through an accepted early-release offer.
- **A client's last searches** are returned only by `/me/searches`, to their owner (rules.md N-53).
- Admins see a client as an ID, a status, counts and what the client has going, never a name. Contact details come only through one audited endpoint (`GET /admin/clients/{id}/contact`, logged as `pii.view`).

---

## 3. Errors

### 3.1 One error format
```json
{
  "error": {
    "code": "NOT_ENOUGH_STOCK",
    "message": "Only 1 left now.",
    "details": {"available": 1},
    "request_id": "8f3c…"
  }
}
```
- `code` is stable and listed below. **Code and tests depend on `code` only.**
- `message` is plain English, safe to show to the user.
- Schema validation errors (`422 VALIDATION_ERROR`) list each field: `"details": {"fields": [{"field": "items[1].qty", "problem": "must be between 1 and 3"}]}`. A form's own refusals say which field in `details.field`.
- A `500` never includes internal details (stack traces stay in the logs, found by `request_id`). An error of the database or of a schema is logged by its kind and place, never with its message, which repeats the values it was given.
- The chat stream sends the same body inside its `error` event (§6.6.1).

### 3.2 Error catalog

The codes come from two places: `api/errors.py` (`ErrorCode`, `HTTP_STATUS`: what the API itself answers) and `services/errors.py` (`Code`: a rule's refusal; its status is in `_SERVICE_STATUS`, 409 when not listed there). `backend/tests/api/test_error_catalog.py` compares every row of this table with the code, in both directions.

| Code | HTTP | When | Rule |
|---|---|---|---|
| **General** | | | |
| `VALIDATION_ERROR` | 422 | A field is missing, has the wrong type or is out of range | schemas |
| `UNAUTHENTICATED` | 401 | No session, or the session expired or was revoked | R-AU3 |
| `FORBIDDEN` | 403 | Wrong role | §2.2 |
| `ORIGIN_REJECTED` | 403 | A state-changing request from another site | §2.1 |
| `NOT_FOUND` | 404 | Doesn't exist, **or isn't yours** | §2.2 |
| `METHOD_NOT_ALLOWED` | 405 | A real path called with a method it doesn't support | |
| `RATE_LIMITED` | 429 | Too many requests; `Retry-After` header set when the wait is known (not on the admins' contact-view limit) | §4 |
| `IDEMPOTENCY_KEY_REQUIRED` | 400 | A creating tap without the header | §1 |
| `BODY_TOO_LARGE` | 413 | A JSON body above 64 KB, refused before it is read (an upload has its own limit, `FILE_TOO_LARGE`) | §1 |
| `INTERNAL_ERROR` | 500 | Unexpected error (logged with `request_id`) | |
| `SERVICE_UNAVAILABLE` | 503 | Database unreachable, or no free database connection within N-40; or, on a call that hashes a password, no hashing slot came free in time (`details.retry_after_s`, `Retry-After`; nothing was looked up) | R-AU1 |
| **Accounts** | | | |
| `WEAK_PASSWORD` | 422 | < 10 characters, no capital letter, small letter, number or symbol, or a common password. `details.missing` names what it lacks (`length`, `capital`, `small`, `number`, `symbol`, or `uncommon`) | R-AU1 |
| `SIGNUP_LIMIT` | 429 | > 5 sign-ups from this network in 1 h | R-AU5 |
| `INVALID_CREDENTIALS` | 401 | Wrong email or password (one generic message); also a wrong password typed again to change it or to delete the account (counted like a failed login) | R-AU2 |
| `ACCOUNT_LOCKED` | 429 | 5 failed logins → locked 15 min; `details.retry_after`. The lock also refuses a password change and an account deletion | R-AU2 |
| `ACCOUNT_SUSPENDED` | 403 | Suspended account | SM-1, SM-2 |
| `TOKEN_INVALID` | 400 | A confirmation or reset link that is unknown, used or expired, a confirmation link of an address already confirmed, or a reset link of an account that may no longer have one: one answer whatever the reason | R-AU4, R-AU9 |
| `EMAIL_NOT_VERIFIED` | 403 | An action that needs a verified email | SM-2 |
| `CLIENT_PAUSED` | 403 | Reserving or creating while paused; `details.paused_until` | R-N1 |
| `PHARMACY_NOT_APPROVED` | 403 | A pharmacy action not allowed in its status | SM-1 |
| `LICENSE_TAKEN` / `PHONE_TAKEN` | 409 | Pharmacy registration or change duplicates another pharmacy's licence or phone | SM-1 |
| **Reservations and offers** | | | |
| `LISTING_NOT_AVAILABLE` | 409 | The listing is no longer visible (paused, expired, pharmacy suspended) | SM-3, SM-5 O1 |
| `NOT_ENOUGH_STOCK` | 409 | Fewer units than asked; `details.available` (capped at 5) | SM-5 O1 |
| `PRICE_CHANGED` | 409 | The price went **up** since it was shown; `details.new_price` (API-D4) | INV-5 |
| `LIMIT_OPEN_ORDERS` | 409 | Would exceed 5 open orders | R-L1 |
| `LIMIT_GROUP_UNITS` | 409 | Would exceed 3 units of the same medicine group | R-L2 |
| `GROUP_ITEM_FAILED` | 409 | One ticked item of a group failed; **nothing was reserved**; `details.failed_items[]` (each with its own code) | R-RQ6 |
| `RESERVATION_NOT_ACTIVE` | 409 | The reservation isn't RESERVED any more (already picked up, expired, cancelled) | SM-5 |
| `OFFER_NOT_OPEN` | 409 | The offer expired, was declined or was withdrawn; `details.reason` | SM-5 O9–O11 |
| `NOT_CONTESTABLE` | 409 | Contesting a reservation that isn't an expired no-show, is older than 30 days, or was already contested; or clearing a no-show the client did not contest | R-N3 |
| `DOES_NOT_FIT` | 409 | The box expires before the client's last day of use; `details.expiry_date`, `details.last_day_of_use` | R-F1 |
| `PICKUP_DAY_INVALID` | 422 | A pickup day the pharmacy doesn't allow (closed, too far ahead, "today" too close to closing, or a day already past) | R-F3 |
| **Requests and watches** | | | |
| `OUTSIDE_REQUEST_HOURS` | 409 | Creating a request or watch outside request hours; `details.opens_at` | R-T3 |
| `LIMIT_OPEN_REQUESTS` | 409 | Already 2 open requests | R-RQ2 |
| `LIMIT_WATCHES` | 409 | Already 5 live watches | R-W2 |
| `WATCH_EXISTS` | 409 | Already watching this product; `details.watch_id` | R-W2 |
| `PRODUCT_NOT_ALLOWED` | 422 | A controlled product | R-C6 |
| `REQUEST_CLOSED` | 409 | Acting on a closed request, also a reserve tap for a request that closed at that very moment. A request that opened again (R-RQ12) is OPEN: its `outcome` and `closed_at` are null again, and a system card `request_reopened` `{request_ref, order_ref}` is in its thread | R-RQ9, R-RQ12 |
| `CLAIM_NOT_ACTIVE` | 409 | Cancelling a watch that has already ended; for the agent's tools, waiting for or asking pharmacies about a need that is already met, ended or cancelled | R-E1, SM-7 |
| `LIMIT_EARLY_RELEASE` | 409 | Already 5 open early-release requests, or an ask for the same medicine ended unanswered within the last 24 h (then with `details.retry_after`). Only an agent tool's answer: no endpoint returns it | R-E5 |
| **Agent and conversations** | | | |
| `PROPOSAL_EXPIRED` | 409 | The card is too old, or belongs to an earlier chat; the agent can make a new one | API-D3 |
| `PROPOSAL_USED` | 409 | The card's button was already used | INV-21 |
| `SELECTION_INVALID` | 422 | Ticked items that aren't in the card | R-RQ6 |
| `CONVERSATION_BUSY` | 409 | The agent is already working on this conversation, or every chat-turn thread of the API process is taken (nothing is stored); `details.retry_after_ms` | R-AG2 |
| `ASSISTANT_UNAVAILABLE` | 503 | The LLM is down or not configured: degraded mode; `details.fallback = "search"` | C15 |
| `TOKEN_BUDGET_EXCEEDED` | 429 | The client's daily AI budget is used up; `details.until` | R-AS |
| `MESSAGE_TOO_LONG` | 422 | > 1,000 characters | R-AS |
| `ALREADY_REPORTED` | 409 | 👎 twice on the same reply | SM-10 |
| **Pharmacy** | | | |
| `PICKUP_DEADLINE_PASSED` | 409 | [Picked up] after the deadline (no late pickup) | SM-5 O2 |
| `UNITS_INVALID` | 422 | [Not available] units outside 1…held units; an early-release answer whose `qty` is out of range | SM-5 O3 |
| `UPLOAD_FAILED` | 422 | Not a CSV (an Excel workbook is answered with how to save it as CSV), too many rows, missing template columns; `details.reason` | SM-4 |
| `FILE_TOO_LARGE` | 413 | > 5 MB | N-15 |
| `UPLOAD_NOT_VALIDATED` | 409 | Applying an upload that was discarded or replaced | SM-4 |
| `ITEM_EXISTS` | 409 | Manual add of an existing (product, batch, expiry); `details.item_id` | R-U1 |
| `PRICE_ABOVE_PUBLIC` | 422 | Price override or early-release price above the public price | R-PR1, R-E6 |
| `ASK_NOT_OPEN` | 409 | Answering an ask that expired or was withdrawn | SM-6 |
| **Admin** | | | |
| `REASON_REQUIRED` | 422 | An admin action without a reason | SM-1, SM-2 |
| `DEMO_MODE_OFF` | 404 | Moving the demo clock outside demo mode | R-DEMO |
| `CHANGED_SINCE` | 409 | What the admin acts on is no longer what was on the screen: the pharmacy corrected its details before [Approve], or another admin already resolved, reviewed or handled it | SM-1, SM-9, SM-10 |

A deleted client's contact view is `404 NOT_FOUND` with `details.reason = "ACCOUNT_DELETED"`.

---

## 4. Rate limits

| What | Limit | On excess |
|---|---|---|
| Failed logins per account | 5 in 15 min → locked 15 min | `ACCOUNT_LOCKED` (R-AU2) |
| Failed logins per network address | 30 in 15 min from one address (N-52), on any accounts; only failed tries count (a wrong password, an email nobody has, a wrong code, a locked account). Then every login from that address is refused before any lookup or password hash, a right password included | `RATE_LIMITED` with `Retry-After` (R-AU2) |
| Sign-ups | 5 per network address per hour; every sign-up that got as far as an email counts | `SIGNUP_LIMIT` (R-AU5) |
| Resend verification email | 1 per minute, 5 per day (N-47) | `RATE_LIMITED` |
| Asks for a reset link | Per network address (N-56) | `RATE_LIMITED` with `retry_after_s` (R-AU9) |
| Reset emails | Per account, an hour and a day (N-56) | none: the same `202`, and nothing is sent |
| "You already have an account" email | 1 per address per day (N-47); further registrations with that email get the same answer but no email | none (same answer) |
| Chat messages | 20 per minute, 100 per day per client | `RATE_LIMITED` (R-AS) |
| Any other API call | 120 per minute per session (N-29) | `RATE_LIMITED` |
| Polling for new messages | Every 3 s while a chat or request page is open (N-28); fits inside the general limit | none |
| Location updates | 10 per hour per client (N-47); protects the routing quota. A place that is refused costs none of the hour's tries | `RATE_LIMITED` (the last location is kept) |
| Admin contact-detail views (`pii.view`) | 30 per hour per admin (N-47); the refusal is itself an audit event (`pii.view_limit`), and the other admins are alerted (R-AL) | `RATE_LIMITED` |

**Which address is counted** (`api/deps.py`, `caller_address`; rules.md R-AU8): locally, the address of the connection. With `APP_ENV=aws` the API sits behind CloudFront, and the address is the one CloudFront states in its own `CloudFront-Viewer-Address` header, which a visitor can't set. An `X-Forwarded-For` header is never read. If that header is missing there, nothing is counted per address and the log says so, rather than every visitor being counted as one.

The short limits are counted in memory, per API process (threat_model.md RR-8); the ones that must survive a restart are counted from the tables. Agent-side limits (tool calls per turn, early-release asks) are enforced inside the services, not here (rules.md R-AS, R-E3).

---

## 5. Shared schemas

Schemas are **Pydantic models**, in `backend/src/dawalink/api/schemas/` and next to their routes in `api/routes/`. The blocks below give each model's fields as `openapi.json` holds them; `?` marks a field that may be left out of a request. `…` means "the fields of the referenced model".

### 5.1 Common pieces
```python
class Money(BaseModel):          # output
    lbp: int                     # integer LBP
    usd_approx: float | None     # computed server-side

class MoneyIn(BaseModel):        # input
    amount: Decimal              # > 0, bounded
    currency: Literal["LBP", "USD"]

class District(BaseModel):
    id: int
    name: str
    governorate: str
    lat: float                   # the district's centre: where a map opens
    lon: float

class Place(BaseModel):          # a town or neighbourhood of DawaLink's own list
    id: int
    name: str

class ProductSummary(BaseModel):
    id: UUID
    code: int                    # the Ministry's number for the product
    name: str                    # MoPH name
    strength: str | None         # "1 g", "850 mg"
    form: str | None             # "tablet", "syrup"
    pack: str | None             # "14 tablets"
    prescription_required: bool  # shows the notice (R-P1)
    public_price: Money

class Pin(BaseModel):            # a pharmacy's own place: public, like its address
    lat: float
    lon: float

class PharmacyCard(BaseModel):   # what a client sees about a pharmacy
    id: UUID
    name: str
    district: str                # a name
    governorate: str
    address: str
    phone: str
    pin: Pin                     # for [Directions] and the map (ui_design.md §11)
    open_now: bool
    closes_at: datetime | None   # today, if open
    pickup_days: int             # 1–3 (N-6)

class Travel(BaseModel):         # computed by code from the client's location (R-RT1)
    car_min: int
    walk_min: int
    km: float
    source: Literal["road", "straight"]   # "straight" is shown as "about"

class LocationIn(BaseModel):     # input only; stored rounded; never sent to the LLM
    lat: float | None = None
    lon: float | None = None
    district_id: int | None = None   # used when the client doesn't share a location

class PinIn(BaseModel):          # a point put on a map; must be in Lebanon
    lat: float
    lon: float

class LocationSummary(BaseModel):  # where travel times are counted from, in words (INV-24)
    source: Literal["shared", "district", "area", "profile", "place", "none"]
    label: str | None            # "Beirut (your home district)"
```

### 5.2 Account
```python
class Me(BaseModel):
    id: UUID
    role: Literal["client", "pharmacist", "admin"]
    email: str
    full_name: str               # the name in one line
    phone: str | None            # the caller's own, for the profile's form
    email_verified: bool
    client: ClientState | None
    pharmacy: PharmacyState | None

class ClientState(BaseModel):
    status: Literal["UNVERIFIED", "ACTIVE", "PAUSED", "SUSPENDED"]
    paused_until: datetime | None
    first_name: str | None
    middle_name: str | None
    last_name: str | None
    birth_date: date | None      # read by no rule; never sent to the model (INV-10)
    district: District | None    # None when the client gave only a place on the map
    home_area: Place | None      # the home town, if one was chosen
    home_place_saved: bool       # a place is saved; the point itself is GET /me/home-place
    alternatives_ok_default: bool
    missed_pickups_30d: int      # missed trips: "Missed pickups: 0 of 2"
    missed_pickups_before_pause: int
    missed_pickups_window_days: int
    missed_pickups_pause_days: int

class PharmacyState(BaseModel):
    id: UUID
    name: str
    status: Literal["PENDING", "APPROVED", "REJECTED", "SUSPENDED"]
    status_reason: str | None
    info_requested: bool

class LoggedIn(BaseModel):       # the answer of POST /auth/login
    me: Me
    token: str
    expires_at: datetime
```

### 5.3 Search and reservations
```python
class Listing(BaseModel):        # a visible inventory item (rules.md SM-3)
    id: UUID                     # the inventory item's id
    product: ProductSummary
    pharmacy: PharmacyCard
    price: Money
    saving: Money                # the public price less this price
    discount_pct: int
    expiry_date: date
    days_left: int               # from the app clock
    available: int               # capped at 5 (R-S5)
    more_available: bool         # True when more than 5
    travel: Travel               # from the client's location
    fits: bool | None            # lasts the client's days of use (R-F1); None = days unknown → warning
    pickup_days_allowed: list[date]   # the days the client may choose (R-F3): the pharmacy's days on which the box still lasts
    expiry_limits_pickup: bool   # the pharmacy accepts a later day, but the box wouldn't last from it (R-F6)

class NoMatch(BaseModel):        # why an empty result is empty
    latest_expiry: date
    latest_pickup_day: date | None

class SearchResult(BaseModel):   # POST /listings/search
    product: ProductSummary
    items: list[Listing]
    next_cursor: int | None
    total_found: int
    left_out_by_pickup_day: int
    no_match: NoMatch | None
    location: LocationSummary
    upcoming_days: list[date]    # the days a client may say they'll come (N-49): the page never works out a date
    server_now: datetime

class MedicineGroup(BaseModel):  # one catalog product and its best boxes
    product: ProductSummary
    items: list[Listing]         # `per_medicine` boxes, 3 by default, 5 at most
    total_found: int
    no_match: NoMatch | None
    by_ingredient: bool          # found by what it contains, and marked so

class NameSearchResult(BaseModel):   # POST /listings/search-by-name
    groups: list[MedicineGroup]
    closest: bool                # no medicine is written exactly like `q`: the page says so
    did_you_mean: list[str]      # only medicines in stock; never another brand of the one meant
    location: LocationSummary
    upcoming_days: list[date]
    server_now: datetime

class DayHours(BaseModel):
    day: date
    hours: str                   # "08:00-13:00, 16:00-21:00", or "closed"

class ListingDetail(BaseModel):  # POST /listings/{id}/view
    listing: Listing
    week: list[DayHours]         # the pharmacy's opening hours for the next 7 days
    location: LocationSummary
    server_now: datetime

class Reservation(BaseModel):    # an order (rules.md SM-5)
    id: UUID
    ref: str                     # "R-7K3Q2F": shown at the counter
    state: Literal["RESERVED", "PICKED_UP", "NOT_AVAILABLE", "EXPIRED_NO_SHOW",
                   "CANCELLED_BY_CLIENT", "CANCELLED_BY_SYSTEM"]
    status_text: str             # "Reserved: pick up by Tue 21:00"; "Missed pickup"
    product: ProductSummary
    pharmacy: PharmacyCard
    qty: int                     # units held now (or handed over, once picked up)
    qty_requested: int
    price_each: Money            # the snapshot; never changes (INV-5)
    total: Money
    saving: Money
    expiry_date: date
    pickup_day: date | None
    deadline: datetime | None    # pick up by
    contestable: bool            # [I picked it up] is offered (R-N3)
    source: Literal["search", "assistant", "request", "watch", "early_release"]
    request_id: UUID | None
    created_at: datetime
    closed_at: datetime | None
    server_now: datetime

class Offer(BaseModel):          # an order in state OFFERED (SM-5 O7, O8)
    id: UUID
    kind: Literal["matching", "early_release"]
    product: ProductSummary
    pharmacy: PharmacyCard       # revealed only now (INV-8)
    qty: int
    price_each: Money
    total: Money
    saving: Money                # zero: "No discount: the pharmacy offers it at the public price"
    expiry_date: date
    days_of_use: int
    pickup_days_allowed: list[date]   # days the pharmacy allows and on which the box still lasts
    pickup_day_hours: list[DayHours]  # the pharmacy's hours on each of those days
    expires_at: datetime         # 2 h (N-12)
    request_id: UUID | None
```

### 5.4 Watches and sourcing requests
```python
class Watch(BaseModel):          # a claim of kind WATCH (rules.md SM-7)
    id: UUID
    product: ProductSummary      # the medicine itself: a watch never waits for another brand (R-C10)
    qty: int
    qty_missing: int
    days_of_use: int
    max_price: Money | None
    district: str | None         # a name; the point a watch searches around is in no answer (INV-24)
    state: Literal["ACTIVE", "OFFER_PENDING", "FULFILLED", "EXPIRED", "CANCELLED"]
    ends_at: datetime            # creation + 6 h (N-11)
    created_at: datetime

class WatchStarted(Watch):       # the answer of POST /watches
    server_now: datetime         # the page says "until 01:30" from the app's clock

class Waiting(BaseModel):        # what DawaLink is doing for a missing item
    watching_new_stock: bool
    asked_pharmacies: int        # "asked N" only (R-E8)
    answers_by: datetime | None
    open_offer_ids: list[UUID]

class ReservationRef(BaseModel):
    id: UUID
    ref: str
    pharmacy_name: str
    qty: int

class RequestItem(BaseModel):
    id: UUID
    position: int
    product: ProductSummary
    qty: int
    qty_secured: int
    days_of_use: int
    max_price: Money | None
    state: Literal["SEARCHING", "PROPOSED", "WAITING", "SECURED", "UNAVAILABLE", "CANCELLED"]
    status_text: str             # "1 of 2 reserved, looking for 1 more"; "An offer is waiting for you: see it below"
    reservations: list[ReservationRef]
    waiting: Waiting | None

class SourcingRequest(BaseModel):            # rules.md SM-8
    id: UUID
    ref: str                     # "Q-6BN2RA"
    state: Literal["OPEN", "CLOSED"]
    outcome: Literal["FULFILLED", "PARTIAL", "UNFULFILLED", "CANCELLED"] | None
    alternatives_ok: bool        # "tell me about other brands": shown, never reserved or waited for (R-C10)
    units_wanted: int            # the page's headline: "2 of 3 reserved"
    units_secured: int
    ends_at: datetime
    items: list[RequestItem]
    conversation_id: UUID | None # the request thread
    created_at: datetime
    closed_at: datetime | None
    server_now: datetime
```
The place a request searches from is fixed when it starts and is never sent back (INV-24).

### 5.5 Conversations, messages and cards
```python
class CardLine(BaseModel):
    label: str                   # "At the counter"
    value: str                   # "716,000 LBP (≈ $8)"

class SelectableItem(BaseModel): # a checkbox on a group sheet (R-RQ6)
    item_key: str
    label: str                   # "Concor 5mg × 2"
    price: Money

class CardBox(BaseModel):        # a reserve, plan or "another brand" card's facts, written by code
    price: Money
    saving: Money
    expiry_date: date
    days_of_use: int | None
    hours_on_pickup_day: str | None
    travel: Travel | None

class Card(BaseModel):
    card_id: str                 # the proposal's ID, or "<seq>:<position>" for a system card
    origin: Literal["proposal", "system"]    # agent card (from a tool) or template card
    type: str                    # see below
    title: str
    lines: list[CardLine]        # rendered by the server from stored data, never from LLM text
    box: CardBox | None          # None on the other cards
    recommended: bool            # the agent's recommended option
    prescription_notice: bool
    action_label: str | None     # the card's one button: "Reserve these"
    selectable_items: list[SelectableItem]
    call_number: str | None      # an "another brand" card: the pharmacy's phone, read when the card is served
    data: dict                   # a system card's facts, drawn by the website from its template
    expires_at: datetime | None
    state: Literal["open", "used", "expired"]

class ChatMessage(BaseModel):
    seq: int
    author: Literal["client", "agent", "system", "admin"]
    kind: Literal["text", "card", "timeline"]
    text: str | None             # stored redacted (INV-10): a phone number shows as "[phone]"; a team reply as typed
    cards: list[Card]
    quick_replies: list[str]     # choice chips: tapping one just sends that text
    reportable: bool             # True for agent replies (👎)
    reported: bool
    created_at: datetime

class MessagesPage(BaseModel):   # the polling response
    conversation_id: UUID
    kind: Literal["chat", "request"]
    request_id: UUID | None
    messages: list[ChatMessage]  # only messages after `after_seq`
    last_seq: int
    busy: bool                   # an agent turn is running (show "…")
    with_team: bool              # DawaLink's team has this chat: what the client writes goes
                                 # to the team, not the assistant (rules.md SM-9, N-55)
    archived: bool               # an earlier chat: read, never written in
    location: LocationSummary    # where travel times are counted from, in words
    server_now: datetime

class MessageAccepted(BaseModel):  # 202: a request thread, or a chat the team has
    message_seq: int
    with_team: bool = False
```
- **A card has one button** (ui_design.md §4), and the endpoint it calls follows from `origin`. `type` is the proposal's kind (`reserve`, `reserve_group`, `request_summary`, `constraint_change`, `remove_item`, `cancel`, `other_brand`) or the system template (`reserved`, `picked_up`, `not_available`, `cancelled`, `cancelled_by_system`, `expired`, `offer`, `offer_ended`, `request_reopened`, `request_closed`, `team_closed`, `assistant_back`).
- **Cards come in two kinds (API-D3):**
  - **Agent cards** (`origin = "proposal"`) are created by a tool and stored in `proposals`. The LLM only chooses which ones to show. Their button calls `POST /proposals/{id}/execute`.
  - **System cards** (`origin = "system"`) are template cards, such as offers and status. Their button calls the object's own endpoint, such as `/offers/{id}/accept`.

  Either way, the text on the card is built by the server from stored data. A card's `box` is the screen's; the model reads its own copy of the card, unchanged.
- **Internal `event` messages are never returned to clients.** These are the decision events the agent reads (database.md `chat_messages.kind='event'`). The client sees the matching status card or timeline line instead.
- **Another brand (R-C10):** search returns only the medicine that was searched (R-S4), so a listing is never "another brand". The agent's card of type `other_brand` is information only: the website shows [Call], with the pharmacy's `call_number`, and no action button. The phone number is added when the card is served and never passes the model. The agent's side is enforced in its tools ([agent.md](agent.md)).
- **Quick replies (chips)** only send their text as a new message. **They never execute anything.**
- **A card of an earlier chat** has the state `expired`, and its tap answers `409 PROPOSAL_EXPIRED`.

---

## 6. Endpoints

**How to read the tables:**
- **Who** is the role and status needed (§2.2).
- 🔑 means the `Idempotency-Key` header is required.
- **Rule** points to [rules.md](rules.md) (or to a screen of [user_flows.md](user_flows.md)).

All paths are relative to `/api/v1`. Every call that hashes a password (`/auth/login`, both registrations, `/auth/password`, `/auth/password/reset`, `/me/delete-account`) may also answer `503 SERVICE_UNAVAILABLE` with `retry_after_s` when no hashing slot comes free in time; nothing was looked up, so the answer says nothing about the email (R-AU1).

### 6.1 Public, configuration and accounts

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `GET /health` | anyone | → **always `200` while the process runs:** `{status: "ok" \| "degraded", db: "ok" \| "down", version}`. A load balancer only needs to know the process is alive. It runs on the event loop and never waits for the threads the other endpoints share; it asks the database one question at a time, and says `db: "down"` when the database doesn't answer within **1 s** (`HEALTH_DB_WAIT_S`, `domain/numbers.py`). | | |
| `GET /config/public` | anyone | → `{request_hours_start, request_hours_end, search_window_hours, offer_hours, lbp_per_usd, rate_date, discount_tiers: [{min_days, max_days, discount_pct}], poll_every_s, max_message_chars, assistant_available, demo_mode, server_now}`. The website reads its timers from the server. | | rules.md §5 |
| `GET /districts` | anyone | → `list[District]`, each with its centre (where the map opens before a pin is put) | | R-S2 |
| `GET /places?district_id=` | anyone | → `list[Place]`: the towns and neighbourhoods of a district, from DawaLink's own list of places. Only names in Latin letters are listed; a place whose only name is in Arabic script can still be named in the chat | `VALIDATION_ERROR` | R-S2 |
| `POST /auth/register/client` | anyone | `{email, password, first_name, middle_name?, last_name, birth_date, phone?, home_place?: {lat, lon}, district_id?, home_area_id?, accept_terms: true}` → **202** `{"message": "Check your email"}`. **One of `home_place` or `district_id` is required,** and neither is guessed from the other; `home_area_id` is a town of that district. The place is checked like a saved place (in Lebanon, rounded). Every field is checked before the email is looked at. **The same answer whether or not the email already has an account** (R-AU7): a new email becomes an UNVERIFIED account and gets the link (CN-1); an existing one gets CN-18, **except a client account never confirmed, which this sign-up replaces**: it gets a fresh CN-1 within the day's cap, and the earlier signer's sessions, links and searches end. | `WEAK_PASSWORD`, `SIGNUP_LIMIT`, `VALIDATION_ERROR` (`details.field`) | SM-2, R-AU1, R-AU5, R-AU7 |
| `POST /auth/register/pharmacy` | anyone | `{email, password, pharmacy: {name, license_number, phone, address, district_id, location: {lat, lon} (the map pin), pickup_days?, hours: [{weekday, open, close}]}, accept_terms: true}` → **202** `{"message": "Check your email"}`, the same answer whether or not the email already has an account (R-AU7). **The licence and the phone are checked before the email is looked at,** so a taken licence is refused the same way for a known email and for a new one (threat_model.md RR-18). The pharmacy enters the approval queue (PENDING) once its email link is confirmed. | `LICENSE_TAKEN`, `PHONE_TAKEN`, `WEAK_PASSWORD`, `VALIDATION_ERROR` (`details.field`: `name`, `license_number`, `phone`, `address`, `district_id`, `location`, `hours`, `pickup_days`), `SIGNUP_LIMIT` | SM-1, R-AU7 |
| `POST /auth/login` | anyone | `{email, password, totp_code?}` → `{me: Me, token, expires_at}`. **Admins must send `totp_code`** (R-AU6). An email with no account is locked after five wrong passwords like a real one, so the answer never tells a known email from an unknown one | `INVALID_CREDENTIALS`, `ACCOUNT_LOCKED`, `ACCOUNT_SUSPENDED`, `RATE_LIMITED` (30 failed tries from one network address in 15 min, N-52) | R-AU2, R-AU3, R-AU6 |
| `POST /auth/logout` | any | → **204**; session revoked | | R-AU3 |
| `GET /auth/me` | any | → `Me` | `UNAUTHENTICATED` | |
| `POST /auth/verify-email` | anyone | `{token}` → **204**, no body. A client becomes ACTIVE; a pharmacy enters the approval queue as PENDING. **Nobody is logged in:** every earlier session and link of the account ends, and the person logs in with their password (the password of an unconfirmed account may be a stranger's, R-AU4) | `TOKEN_INVALID` (also an address already confirmed, which is the case of every suspended client; a guard behind it refuses a suspended account with `ACCOUNT_SUSPENDED`) | R-AU4, R-AU7 |
| `POST /auth/verify-email/resend` | logged in, email not verified | → **202** (≤ 1 per minute, ≤ 5 per day, N-47) | `RATE_LIMITED` | R-AU4 |
| `POST /auth/password` | any | `{current_password, new_password}` → **204**; other sessions revoked. A wrong current password counts like a failed login | `INVALID_CREDENTIALS`, `WEAK_PASSWORD`, `ACCOUNT_LOCKED` | R-AU1, R-AU2 |
| `POST /auth/password/forgot` | anyone, logged in or not | `{email}` → **always 202** with the same sentence, whatever the email. A link (CN-19) goes only to an account that could log in today (a confirmed client who is not suspended, or a confirmed pharmacist; never an admin), within the limits of N-56 | `RATE_LIMITED` (asks from one network address, N-56) | R-AU9, R-AU7 |
| `POST /auth/password/reset` | anyone, logged in or not | `{token, new_password}` → **204**. The new password (R-AU1); the lock lifted; **every session and every other link of the account ends**; CN-20 is sent; nobody is logged in | `TOKEN_INVALID` (one answer for every link that can't be used), `WEAK_PASSWORD` (the link stays good) | R-AU9 |
| `POST /me/delete-account` | client (UNVERIFIED, ACTIVE or PAUSED) | `{password}` → **204**; every session of the account has ended, this one too. What the account had going ends (requests and watches first, then reservations, cancelled as the client's own acts), its personal details are erased, and the clean-up empties the rest within seconds | `INVALID_CREDENTIALS` (counted like a failed login; nothing changes), `ACCOUNT_LOCKED`, `FORBIDDEN` (a pharmacist or an admin) | R-AU10, SM-2 |
| `GET /me/profile` · `PATCH /me/profile` | client | `{phone?, first_name?, middle_name?, last_name?, birth_date?, district_id?, home_area_id?, alternatives_ok_default?}` → `Me`. The three name parts are sent together; `district_id` without `home_area_id` leaves no town; a town from another district is refused. A phone is 6 to 15 digits with the usual marks. Once the account is deleted, a client's own changes (the profile, the saved place, the last searches) answer `401` | `VALIDATION_ERROR` (`field`) | CS-13 |
| `GET /me/home-place` · `PUT /me/home-place` · `DELETE /me/home-place` | client | `GET` → `{lat, lon}`: the caller's saved place, to its owner only. `PUT {lat, lon}` → `Me`: rounds it to about 100 m, refuses a point outside Lebanon, and counts for the hourly limit of location changes (N-47). `DELETE` → `Me`. The profile only says that a place is saved | `VALIDATION_ERROR`, `RATE_LIMITED`, `NOT_FOUND` (nothing saved) | R-S2, CS-13 |

**A pharmacy's details have a plain shape** (`domain/pharmacy_details.py`): a name is letters of any alphabet, digits and a few marks; a licence is 2 to 20 letters and digits, `-` and `/` allowed, stored in capitals without spaces; a phone is a Lebanese number, stored as `+961` and its 7 or 8 digits whatever way it was typed; the pin is inside Lebanon. So "ph 1234" and "PH1234" are one licence, and "03 123 456" and "+961 3 123 456" one number, for `LICENSE_TAKEN` and `PHONE_TAKEN` to mean anything.

**No endpoint for it:** a pharmacy registration whose email is never confirmed is deleted by the worker's daily clean-up once its link has expired (rules.md R-AU4).

### 6.2 Catalog and search

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `GET /catalog/products?q=&limit=` | logged in | → `{items: list[ProductSummary], did_you_mean: list[str]}` (fuzzy; brand or ingredient; `limit` 8 by default, at most 20; **controlled products never returned**). Used by the pharmacy's forms | `VALIDATION_ERROR` | R-C6 |
| `GET /catalog/products/{id}` | logged in | → `ProductSummary` + `{ingredients: [{name, strength}], atc_code, manufacturer}` | `NOT_FOUND` | R-C2 |
| `POST /listings/search-by-name` | client | `{q (1–100), location?: LocationIn, days_of_use?, pickup_day?, max_price?: MoneyIn, sort?, on_foot?, open_now?, per_medicine? (1–5, default 3)}` → `NameSearchResult`. **The search page's search.** It looks only among the medicines some pharmacy has in stock now. One or two letters match the start of a word of a name ("p" finds Panadol, never Aspirin); from three letters a misspelled name is found as the closest brand word, and `closest: true` says so before anything is shown. Each medicine stands under its own name, strength and form; a medicine found by what it contains is marked (`by_ingredient`). A name written right that nobody stocks answers no group, `closest: false` and no `did_you_mean`. **Only what was typed** (R-S4): never a medicine because it could replace another, never another brand of the medicine meant. Controlled medicines are in no answer | `VALIDATION_ERROR`, `PICKUP_DAY_INVALID` (a past day, even when no medicine matches) | R-S1–R-S5, R-C6, CS-6 |
| `POST /listings/search` | client | `{product_id, location?: LocationIn, days_of_use? (1–365), pickup_day?, max_price?: MoneyIn, sort?: "best" \| "nearest" \| "cheapest" \| "latest_expiry", on_foot?, open_now?, cursor?, limit?}` → `SearchResult`: one medicine's pharmacies. Without a `location`, the client's home is used (the saved place, else the home town's centre, else the home district's; `services/clients.py`, `home`). With `days_of_use`, boxes that don't last are left out, and an empty result says why (`no_match: {latest_expiry, latest_pickup_day}`). With `pickup_day` (a date, today or later), only pharmacies that accept that day are returned, and the fit is counted from it; without it, from each pharmacy's earliest allowed day. `open_now` keeps the pharmacies open at this moment, by the server's clock | `VALIDATION_ERROR`, `PICKUP_DAY_INVALID`, `NOT_FOUND` | R-S1–R-S5, R-F1, R-F3, R-F6 |
| `POST /listings/{id}/view` | client | `{location?, days_of_use?}` → `ListingDetail`: the listing, the pharmacy's hours for the next 7 days, and where travel is counted from. A box that doesn't last the days is still shown here, with `fits: false` and no pickup day | `NOT_FOUND` (also when it stopped being visible) | CS-7 |
| `GET /me/searches` · `POST /me/searches` · `DELETE /me/searches` | client | The caller's last searches. `GET` → `{items: [name, …]}`, the newest first, 8 at most. `POST {q}` keeps a name (2 to 60 letters, digits and spaces, and a medicine of the catalog behind it; anything else, such as a phone number or a sentence, is quietly left out; so is a controlled medicine's name) and answers the list; the same name again moves to the top. `DELETE` clears them and answers the empty list. No other endpoint returns them, and no admin endpoint reads them | `VALIDATION_ERROR` | N-53 |

- **Why the searches are `POST`s:** the client's location travels in the body, never in an address (§2.3).
- **The website sends no `days_of_use` or `pickup_day` with a search:** it sends them with the offer's view and the reservation, where the fit is checked. Both stay in the contract, and the agent's tools pass them.
- A search row shows the box's expiry date; "lasts your N days" is shown in the reserve sheet.

### 6.3 Reservations and offers (client)

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `POST /reservations` 🔑 | client ACTIVE | `{listing_id, qty (1–3), expected_price_lbp, pickup_day, days_of_use? (default 1)}` → **201** `Reservation` (`source = "search"`; **never wakes the agent**) | `LISTING_NOT_AVAILABLE`, `NOT_ENOUGH_STOCK`, `PRICE_CHANGED`, `DOES_NOT_FIT`, `PICKUP_DAY_INVALID`, `LIMIT_OPEN_ORDERS`, `LIMIT_GROUP_UNITS`, `EMAIL_NOT_VERIFIED`, `CLIENT_PAUSED` | SM-5 O1, R-F1, R-AG5 |
| `GET /reservations?view=active\|history&cursor=&limit=` | client | → `{items: list[Reservation], next_cursor, total, server_now}` | | CS-10 |
| `GET /reservations/{id}` | client (own) | → `Reservation` | `NOT_FOUND` | CS-10 |
| `POST /reservations/{id}/cancel` | client (own) | → `Reservation` (CANCELLED_BY_CLIENT; no penalty) | `RESERVATION_NOT_ACTIVE` | SM-5 O5, R-N2 |
| `POST /reservations/{id}/contest` | client (own) | → `Reservation`. [I picked it up] on a missed pickup: opens a `complaint` escalation that carries the order number. It contests the whole missed trip: every box reserved by the same tap that still counts, and the case's summary names the other order numbers. Nothing changes until a person looks | `NOT_CONTESTABLE` | R-N1, R-N3 |
| `GET /offers` | client | → `{items: list[Offer], server_now}`: the open ones only | | CN-9, CN-10 |
| `POST /offers/{id}/accept` 🔑 | client ACTIVE (own) | `{pickup_day}` → **201** `Reservation`; the claim's other offers are withdrawn at once. **A second accept by its client**, whatever the key, answers `201` with the reservation the first one made, as it is, while that reservation is still RESERVED; it reserves nothing more, and a different `pickup_day` is ignored. A reservation already cancelled, picked up or expired answers `OFFER_NOT_OPEN` | `OFFER_NOT_OPEN`, `DOES_NOT_FIT`, `PICKUP_DAY_INVALID`, `LIMIT_OPEN_ORDERS`, `LIMIT_GROUP_UNITS`, `CLIENT_PAUSED` | SM-5 O9, R-W3, R-F1, INV-20 |
| `POST /offers/{id}/decline` | client (own) | → **204**; the unit goes to the next claim | `OFFER_NOT_OPEN` | SM-5 O10 |

**Price protection (API-D4):** the client sends the price it was shown (`expected_price_lbp`). If the price went **up** since then (a new day moved it to another discount tier, or the pharmacy changed its own price) → `409 PRICE_CHANGED` with the new price, and nothing is reserved. If it went **down**, the reservation goes through at the lower price.

### 6.4 Watches ([Notify me])

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `POST /watches` | client ACTIVE | `{product_id, qty? (1–3, default 1), days_of_use? (default 1), max_price?: MoneyIn, location?: LocationIn}` → **201** `WatchStarted` (ends after the search window). No `Idempotency-Key`: a second ask for the same medicine answers `WATCH_EXISTS` with `details.watch_id`, so a repeat creates nothing | `OUTSIDE_REQUEST_HOURS`, `LIMIT_WATCHES`, `WATCH_EXISTS`, `PRODUCT_NOT_ALLOWED`, `CLIENT_PAUSED` | R-W1, R-W2, R-T3 |
| `GET /watches?state=live\|all` | client | → `{items: list[Watch], server_now}` | | CS-11 |
| `POST /watches/{id}/cancel` | client (own) | → `Watch` (CANCELLED; its offers withdrawn, and an offer it held goes to the next client who waits) | `NOT_FOUND`, `CLAIM_NOT_ACTIVE` (already ended) | SM-7 |

Matching then runs **first come, first served** (R-PRI). The client is told by an offer card + email (CN-10), or by CN-11 when the window ends without stock. A watch's offer is on the offers list, with its card on Home; accepting it is a reservation like any other. [Notify me] is offered on a medicine's own empty page and by the assistant; a name typed in the search that nobody stocks gets "No pharmacy has it in stock right now" and [Ask DawaLink to find it].

### 6.5 Sourcing requests

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `GET /requests?state=open\|closed` | client | → `{items: list[SourcingRequest], server_now}` | | CS-5 |
| `GET /requests/{id}` | client (own) | → `SourcingRequest` | `NOT_FOUND` | CS-16 |
| `POST /requests/{id}/cancel` | client (own) | → `SourcingRequest` (CANCELLED; its claims, asks and offers withdrawn; existing reservations kept) | `REQUEST_CLOSED` | R-RQ9 |

**There is no `POST /requests` and no request form.** A request is created only by `POST /proposals/{id}/execute` on the agent's `request_summary` card ([Start sourcing], §6.7), with the checks and errors listed there. The agent's first turn in the thread starts within seconds, and the thread begins with what the client told the agent in the chat. The search page's empty state opens the chat with the medicine's name typed. Changing constraints and removing an item are **agent cards** (§6.7).

### 6.6 Conversations and the agent

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `GET /conversations/active-chat` | client ACTIVE or PAUSED | → `{conversation_id, kind: "chat"}` (created if none) | `EMAIL_NOT_VERIFIED` | CS-9 |
| `GET /conversations/chats` | client | → `{items: [{conversation_id, active, started_at, last_activity_at, title}], server_now}`: the caller's chats, the newest first. The title is the start of the client's first message, as stored | `EMAIL_NOT_VERIFIED`, `ACCOUNT_SUSPENDED` | CS-9 |
| `PUT /conversations/{id}/location` | client (own) | `LocationIn` → **204**. Sets the location the agent's tools use in this chat; stored rounded, **never in the LLM context** | `NOT_FOUND`, `VALIDATION_ERROR`, `RATE_LIMITED` (N-47) | R-S2 |
| `POST /conversations/new-chat` | client | → `{conversation_id, kind}`; the old chat is archived (kept 30 days) | `EMAIL_NOT_VERIFIED`, `ACCOUNT_SUSPENDED` | CS-9, R-RET |
| `GET /conversations/{id}/messages?after_seq=&limit=` | client (own) | → `MessagesPage`. **The polling endpoint:** the page calls it every 3 s while open | `NOT_FOUND` | API-D7 |
| `POST /conversations/{id}/messages` | client (own) | `{text (1–1,000), client_message_id: UUID}` → **chat:** an **SSE stream** (§6.6.1). **Request thread:** **202** `{message_seq}`; the worker runs the turn, and the page sees the reply by polling. **While the team has the conversation** (`with_team`, rules.md SM-9): **202** `{message_seq, with_team: true}` at once; the message is kept for the team, and no agent turn runs and no model is called. The checks that only matter for the model (the assistant's availability, the day's token budget, a turn already running) don't refuse it; the limits on messages, a suspended account and an earlier chat are checked as always. **Writing in an earlier chat** answers `422 VALIDATION_ERROR` | `CONVERSATION_BUSY`, `ASSISTANT_UNAVAILABLE`, `TOKEN_BUDGET_EXCEEDED`, `MESSAGE_TOO_LONG`, `RATE_LIMITED`, `REQUEST_CLOSED`, `VALIDATION_ERROR` | R-AG2, R-AS, C15 |
| `POST /conversations/{id}/messages/{seq}/report` | client (own) | `{reason: "wrong_medicine" \| "wrong_information" \| "not_helpful" \| "unsafe" \| "other", comment? (≤ 500)}` → **201** `{id}` (only agent replies can be reported; the comment is stored without personal details) | `ALREADY_REPORTED`, `NOT_FOUND` | SM-10 |

- `client_message_id` makes a retried send safe: the same ID is never processed twice.
- **Busy (R-AG2):** if the agent is already working on the conversation (for example, re-planning after a pharmacy event), or every chat-turn thread of the API process is taken, the API answers `409 CONVERSATION_BUSY` with `retry_after_ms`, and nothing is stored. The UI shows "One moment…" and resends automatically (API-D8).
- **What can be known before the message is stored is a plain HTTP error, and nothing is kept:** `ASSISTANT_UNAVAILABLE`, `TOKEN_BUDGET_EXCEEDED`, `CONVERSATION_BUSY`, `RATE_LIMITED`. The website puts the text back in the box.
- **When the team has the chat** (rules.md SM-9, N-55): after a person of DawaLink's team replies in a chat, the client's messages there go to the team until the case is closed, the client opens a new chat, or N-55 passes after the team's last reply. When the case is closed a `team_closed` card says so; when the hold ends by itself and the client writes again, an `assistant_back` card says the assistant answers again.

#### 6.6.1 The chat stream (SSE)
`Content-Type: text/event-stream`. Events, in order:
```
event: turn_started      data: {"client_message_seq": 41}
event: progress          data: {"label": "Searching…"}             (0 or more)
event: progress          data: {"label": "Planning…"}
event: message           data: ChatMessage                          (the complete, checked reply; one event per message)
event: turn_completed    data: {"agent_message_seq": 42, "outcome": "ok"}
: heartbeat                                                          (a comment line every 15 s)
event: error             data: {"error": {…}}                       (instead of message, on failure)
```
- **No word-by-word streaming (API-D6).** The reply is sent **once it has passed the output check**:
  - the clinical-advice check;
  - no PII;
  - only proposal IDs that this turn's tools created.

  If the words were streamed as they were generated, a sentence the check would block could already be on the client's screen. The "fast feeling" comes from the `progress` events.
- `outcome` ∈ {`ok`, `fallback`, `guardrail_blocked`, `budget_exceeded`, `error`} (the same values as database.md `agent_runs.outcome`).
- **The turn runs on its own thread,** started before the first byte of the stream is sent, and an open stream holds no thread while it waits (`api/chat_stream.py`). If the connection drops, nothing is lost (failure_matrix.md FX-16): the reply is saved, and the next poll returns it. If the saved reply can't be read after the turn, the stream ends without its last event, and the page reads the reply by polling.
- A model that fails during the turn is an `error` event inside the stream, and the client's message is kept.

### 6.7 Proposals: tapping an agent card

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `POST /proposals/{id}/execute` 🔑 | client ACTIVE (own proposal) | `{selected_item_keys?: list[str]}` (only for `reserve_group`: a subset of the card's items) → **200** `ExecuteResult`. **A card works once:** a second tap answers `PROPOSAL_USED`; what the first tap made is in the chat (the "reserved" card) and in `GET /reservations` | `PROPOSAL_EXPIRED`, `PROPOSAL_USED`, `SELECTION_INVALID`, `NOT_FOUND`, plus the errors of the underlying action (below) | R-AG7, INV-21 |

```python
class ExecuteResult(BaseModel):
    proposal_id: UUID
    kind: str                    # "reserve", "reserve_group", "accept_offer", "cancel",
                                 # "request_summary", "constraint_change", "remove_item"
    reservations: list[Reservation] = []
    request_id: UUID | None      # the request a [Start sourcing] tap created
    request_ref: str | None
    message: str                 # "Reserved: R-7K3Q2F. Show this number at the counter."
```

**What each kind does**, checked again as if new:

| Kind | Effect | Extra errors | Rule |
|---|---|---|---|
| `reserve` | Reserves one listing | as `POST /reservations` (incl. `PRICE_CHANGED`) | SM-5 O1 |
| `reserve_group` | Reserves the ticked items at one pharmacy, **all or none** | `GROUP_ITEM_FAILED`, `LIMIT_*`, `PRICE_CHANGED`, `REQUEST_CLOSED` | R-RQ6 |
| `accept_offer` | Accepts an open offer. No tool creates this card: offers are system cards with their own button | as `/offers/{id}/accept` | SM-5 O9 |
| `cancel` | Cancels a reservation | `RESERVATION_NOT_ACTIVE` | SM-5 O5 |
| `request_summary` | Creates the sourcing request ([Start sourcing]) | `OUTSIDE_REQUEST_HOURS`, `LIMIT_OPEN_REQUESTS`, `PRODUCT_NOT_ALLOWED`, `VALIDATION_ERROR` (0 or > 5 items, qty outside 1–3, the same product twice), `CLIENT_PAUSED` | R-RQ1, R-RQ2, R-T8 |
| `constraint_change` | Turns on "tell me about other brands", or raises a max price, on an open request | `REQUEST_CLOSED` | R-RQ4 |
| `other_brand` | **Nothing.** The card says where another brand is and to ask the pharmacist first; its [Call] button dials the pharmacy. Executing it answers `VALIDATION_ERROR` and changes nothing | `VALIDATION_ERROR` | R-C10 |
| `remove_item` | Cancels one item of an open request | `REQUEST_CLOSED` | R-RQ4 |

- **When a group fails:** nothing is reserved. The response lists the failed item(s) with reasons. **The server also gives the agent a turn**: it writes an `event` message and sets `pending_turn_at`. The agent then says which item failed, offers a new card with the rest, and keeps sourcing the failed one (R-RQ6).
- **Unticked items** go back to the agent the same way.
- **Proposals expire** 2 h after creation (N-30), and each can be used once.

### 6.8 Notifications

| Method · Path | Who | Request → Response | Rule |
|---|---|---|---|
| `GET /notifications?cursor=&offset=&limit=` | any | → `{items: [{id, type (CN-x / PN-x), title, lines, link, read, created_at}], next_cursor, total, unread}`. `cursor` is the last ID seen; `offset` skips rows after it (the website's numbered pages send only `offset`); `total` counts all of the caller's notifications. `title` and `lines` (the event's facts, one per line) are built from the same templates as the email; `link` is built from what the event was about. A notification holds no text typed by a client or written by the AI. A pickup reminder (CN-6) is a notification of its own each time | R-NT |
| `GET /notifications/unread-count` | any | → `{count}` (polled with the page) | |
| `POST /notifications/read` | any | `{ids: list[int]} \| {all: true}` → **204**. Changes the caller's own rows only: someone else's ID is ignored (`204` all the same) | |

### 6.9 Pharmacy

| Method · Path | Who | Request → Response | Errors | Rule |
|---|---|---|---|---|
| `GET /pharmacy/me` | pharmacist (any status) | → `{id, name, status, status_reason, info_requested, email_verified, license_number, phone, address, district, district_id, location (its pin), pickup_days, hours, week, open_now, closes_at, auto_list_days, auto_list_choices, server_now}`. `week` is its opening hours for the next 7 days, today first. `auto_list_days` is its listing rule: its boxes are listed by themselves at this many days left or fewer (0: never); `auto_list_choices` is `[0, 30, 60, 90, 180]` (N-54). An unconfirmed pharmacy is told to confirm its email | | SM-1 |
| `PATCH /pharmacy/me/registration` | PENDING / REJECTED | `{name?, license_number?, phone?, address?, district_id?, location?, hours?, pickup_days?}` → profile. Everything is checked again as at registration; a moved pin is looked at again by the admin; `info_requested` is cleared | `LICENSE_TAKEN`, `PHONE_TAKEN`, `VALIDATION_ERROR` | PS-2 |
| `POST /pharmacy/me/resubmit` | REJECTED | → profile (PENDING) | | SM-1 |
| `PATCH /pharmacy/me` | APPROVED | `{phone?, address?, district_id?, location?, hours?, pickup_days? (1–3), auto_list_days?}` → profile (existing deadlines unchanged). The phone is checked like the first one. A new address, district or pin is checked as at registration, counts at once and holds nothing up: the road times counted to the old pin are dropped, and the pin is marked "to check" for the admins. `auto_list_days` must be one of the choices and counts at once (a rule that changes never touches a reservation or an offer). Each change writes an audit event that names the fields, never their values. **The name and the licence are changed only by an admin** | `VALIDATION_ERROR` (`details.field`), `PHONE_TAKEN` | SM-1, R-T5, N-6, N-54 |
| `GET /pharmacy/dashboard` | APPROVED / SUSPENDED | → `{new_reservations, due_today, open_asks, live_listings (the packs clients can see), units_reserved, last_inventory_update, stale, server_now}` | | PS-3 |
| `GET /pharmacy/reservations?view=active\|history&q=&cursor=&limit=` | APPROVED / SUSPENDED | → `{items, next_cursor, total, server_now}`; each item `{id, ref, product, batch, expiry_date, qty, qty_requested, price_each, total, pickup_day, deadline, state, status_text, is_new, created_at, closed_at}`. **No client identity** (INV-9). `is_new` = reserved in the last 24 h and still RESERVED. **With `q` (an order number), the one reservation with that number, whatever its state:** at the counter the pharmacist must also see "already picked up" or "cancelled by the client" (user_flows.md §2.6) | | PS-4 |
| `POST /pharmacy/reservations/{id}/picked-up` | APPROVED / SUSPENDED (own) | → reservation (PICKED_UP) | `RESERVATION_NOT_ACTIVE` ("already picked up"), `PICKUP_DEADLINE_PASSED` | SM-5 O2, INV-7 |
| `POST /pharmacy/reservations/{id}/not-available` | APPROVED / SUSPENDED (own) | `{units?}` (left out: every pack) → reservation (still RESERVED with fewer units, or NOT_AVAILABLE) | `UNITS_INVALID`, `RESERVATION_NOT_ACTIVE` | SM-5 O3 |
| `GET /pharmacy/inventory/template` | pharmacy (any status) | → `text/csv` with the template columns | | SM-4 |
| `POST /pharmacy/inventory/uploads` | APPROVED | multipart `file` (**CSV only**) → **201** `{id, file_name, status: "VALIDATED", rows_total, rows_ok, rows_error, summary: {new, changed, zeroed, reserved_kept, left_alone}, errors: list[{row, product, problem, did_you_mean}] (the first 500), created_at}`. A new file replaces the one that was waiting; the same file sent twice at once answers `201` twice, and the later one is the file that waits | `UPLOAD_FAILED`, `FILE_TOO_LARGE` | SM-4, R-U5, R-C9 |
| `GET /pharmacy/inventory/uploads/waiting` | APPROVED | → `{upload \| null}`: the file read and not yet applied or discarded, so its summary survives a reload | | SM-4 |
| `GET /pharmacy/inventory/uploads/{id}/errors.csv` | APPROVED (own) | → the first 500 row errors as CSV; every cell that a spreadsheet would run as a formula is written as text (failure_matrix.md FS-10) | `NOT_FOUND` | PS-6 |
| `POST /pharmacy/inventory/uploads/{id}/apply` | APPROVED (own) | → the upload, `status: "APPLIED"`, with its summary; matching runs | `UPLOAD_NOT_VALIDATED` | SM-4, R-U1–R-U4 |
| `POST /pharmacy/inventory/uploads/{id}/discard` | APPROVED (own) | → **204** | `UPLOAD_NOT_VALIDATED` | SM-4 |
| `GET /pharmacy/inventory?q=&zone=&sort=expiry\|medicine&cursor=&limit=` | APPROVED | → `{items: list[StockItem], next_cursor, total, server_now}`. A `StockItem` is `{id, product, batch, expiry_date, days_left, zone, qty_on_hand, qty_reserved, qty_available, paused, visible (clients can find it right now, INV-16), held_back (it could be listed today and the rule waits for it), listed_by_hand, price: {effective, system, override, discount_pct}, last_edited_at}`; `zone` is `NEAR_EXPIRY`, `EARLY_RELEASE`, `PRIVATE`, `EXPIRED` or `NOT_ELIGIBLE`. **A listing is not a separate object:** it is a box of the stock that clients can see, so `zone=NEAR_EXPIRY` serves the Listings screen. `sort=expiry` (the default) puts the soonest expiry first; `sort=medicine` puts the boxes of one medicine side by side, one per batch and expiry. In `q`, `%` and `_` are themselves | `VALIDATION_ERROR` | PS-6, PS-7 |
| `POST /pharmacy/inventory/items` | APPROVED | `{product_id, batch, expiry_date, qty}` → **201** `StockItem`; matching runs. No `Idempotency-Key`: the same box twice is `ITEM_EXISTS` | `ITEM_EXISTS`, `PRODUCT_NOT_ALLOWED`, `VALIDATION_ERROR` | PS-6 |
| `PATCH /pharmacy/inventory/items/{id}` | APPROVED (own) | `{qty_on_hand?, price_override_lbp?: int \| null, paused?, listed?}` → `{item, reserved_kept}` (`reserved_kept`: the quantity was set below what is reserved, and the reserved units were kept). `listed: true` lists the box now, `false` gives it back to the pharmacy's rule. A box with more than 180 days left, `listed` sent together with `paused`, or a change straight from paused to listed by hand (or back) answers `422`: the box goes back to the rule first. Resuming, listing or lowering the price runs matching | `PRICE_ABOVE_PUBLIC`, `VALIDATION_ERROR` | R-U3, R-PR1, R-PRI1, INV-16 |
| `GET /pharmacy/early-release-asks?view=open\|history` | APPROVED | → `{items: [{id, product, qty_needed, private_item: {batch, expiry_date, qty_available}, suggested_price, respond_by, state, answered_at}], server_now}`. The "need" is described without any client identity. An ask may be for a box in the early-release zone or for one the pharmacy's rule holds back inside the 180 days; `suggested_price` is what the box would cost if it were listed (or 25% off for a box further from its expiry, rules.md R-PR3), and the public price is in `product.public_price` | | PS-9, R-E8 |
| `POST /pharmacy/early-release-asks/{id}/accept` | APPROVED (own) | `{qty, price_lbp}` → `{state, message}`: `ACCEPTED`, or `WITHDRAWN` with "Thank you, this need was just met" if the need was covered meanwhile (nothing locked) | `ASK_NOT_OPEN`, `PRICE_ABOVE_PUBLIC`, `UNITS_INVALID` | R-E6, SM-5 O8 |
| `POST /pharmacy/early-release-asks/{id}/decline` | APPROVED (own) | `{reason: "keeping_it" \| "no_longer_in_stock" \| "price" \| "other"}` → **204**. **A code only, no free text** (R-AG8) | `ASK_NOT_OPEN` | R-E6 |

**Stock files** (rules.md R-U1–R-U5, N-15, N-57):
- **CSV only.** The reader takes what a spreadsheet writes: commas, semicolons or tabs; UTF-8 or the Windows code page; empty columns at the end; an expiry as `YYYY-MM`, `YYYY-MM-DD`, `YYYY/MM/DD`, `MM/YYYY` or `Mar-27`. An Excel workbook is `UPLOAD_FAILED`, with how to save it as CSV.
- **A day and a month written as two numbers (`03/04/2027`) are never guessed:** they are read only when another date of the file shows which number is the day; otherwise the row is an error (failure_matrix.md FI-20).
- **The columns** are `product, strength, batch, expiry, quantity`, plus an optional `code` (the Ministry's number for the product), found by its header wherever it stands. **A code chooses among the products the row's name and strength match and never replaces the name:** a code outside them is a row error, and so is a row whose strength no product of that name has. A strength keeps its decimal point (2.5 mg is never 25 mg).
- **A name and a strength that several catalog products share** is a row error that lists each choice with its code. A box of such a medicine that only a code can name is changed by a row that names it (quantity 0 included), **never by its absence**; the summary's `left_alone` counts the boxes in stock, absent from the file, that stay as they are.
- A quantity over N-57 (one row, or a box's rows added up) or written with anything but the digits 0 to 9 is a row error.

### 6.10 Admin

Every admin endpoint requires the role `admin`, and every state change records an audit event with the admin's ID and reason. **No admin endpoint changes stock, a price or priority:** a test on the API's own description checks that no admin address names priority, stock, a price, a claim, an offer or an order, and that the audit log is read-only (R-PRI4, `backend/tests/api/test_admin.py`).

| Method · Path | Request → Response | Errors | Rule |
|---|---|---|---|
| `GET /admin/overview` | → the counts of what waits: `{pharmacies_waiting, pins_to_check, escalations_open, emergency_claims, reports_new, flags_open, flags_high, contests_waiting, demo_mode}`. The metrics are `GET /admin/health` | | AS-2 |
| `GET /admin/pharmacies?status=&q=&cursor=&limit=` | → `{items, next_cursor, total}`; each row `{id, name, license_number, district, status, info_requested, pin_to_check, created_at, approved_at}`. Only pharmacies whose email is confirmed | | AS-3 |
| `GET /admin/pharmacies/{id}` | → `{id, name, license_number, email, phone, address, district, district_id, location, pin_checked, pin_to_check, hours, pickup_days, status, status_reason, info_requested, same_address (other pharmacies at this address), phone_changed_at, moved_at, live_listings, last_inventory_update, handed_over_30d, not_available_30d, created_at, approved_at, version}`. An unconfirmed pharmacy is `404`. `pin_to_check`: an approved pharmacy moved and no admin has looked since. A licence, a phone and an email can't be shared at all (the database refuses a second one), so the check left is the address | `NOT_FOUND` | AS-4 |
| `POST /admin/pharmacies/{id}/approve` | `{version}` (the one read with the detail) → pharmacy. Approval records the pin as checked. **Changed since** (the pharmacy corrected its details, or another admin got there first) → nothing approved | `CHANGED_SINCE` | SM-1 |
| `POST /admin/pharmacies/{id}/reject` · `/request-info` · `/suspend` · `/reinstate` | `{reason}` → pharmacy. The pharmacy reads the reason in `status_reason` and by email (PN-3, PN-13, PN-12). A suspension hides its listings at once, cancels the offers on its boxes and withdraws its open asks; what clients already reserved is kept, and the pharmacy can still hand it over | `REASON_REQUIRED` | SM-1 |
| `POST /admin/pharmacies/{id}/check-pin` | → pharmacy: the admin looked, and the pin is right | | SM-1, R-S2 |
| `PATCH /admin/pharmacies/{id}` | `{name?, license_number?, phone?, address?, district_id?, location?, reason}` → pharmacy (audited). **Only the fields sent are checked**, each with the rule of the registration form; the audit event holds the fields' names and the reason, never a value | `LICENSE_TAKEN`, `PHONE_TAKEN`, `REASON_REQUIRED`, `VALIDATION_ERROR` | SM-1, R-S2 |
| `GET /admin/clients?ref=&status=&having=&cursor=&limit=` | → `{items, next_cursor, total}`; each row `{id, status, paused_until, district, open_orders, picked_up, no_shows, open_requests, contested, flags_open}`, **without a name or contact details**. `ref` is an order or a request number: a complaint quotes one. `having` is `reservation`, `picked_up`, `request` or `look` (a contested missed pickup or an open flag; those are listed first). A status may be `DELETED` (listed last, never under `having=look`). `no_shows` and `contested` count missed trips | | AS-5 |
| `GET /admin/clients/{id}` | → `{client, reservations, requests, contested, flags}`: the last 30 reservations with their state, the last 10 requests (the open ones first), the missed pickups the client contests (each with `counts_as_no_show`), the open flags about them. Still no name | `NOT_FOUND` | AS-5, AS-7 |
| `GET /admin/clients/{id}/contact` | → `{full_name, email, phone}`; **logged as `pii.view`**; ≤ 30 per hour per admin (N-47). The 31st view in an hour is `429`, and the refusal is itself an audit event (`pii.view_limit`). A client who deleted their account: `404` with `details.reason = "ACCOUNT_DELETED"`, neither counted nor audited | `RATE_LIMITED`, `NOT_FOUND` | AS-5, R-AU6, R-AU10 |
| `POST /admin/clients/{id}/lift-pause` · `/suspend` · `/reinstate` | `{reason}` → the client's page. **Suspending ends the client's requests and watches first, then their reservations and offers** (the other order would reopen a request, R-RQ12, and start an agent turn for someone who can't log in), and revokes their sessions | `REASON_REQUIRED` | SM-2 |
| `POST /admin/reservations/{id}/clear-no-show` | `{reason}` → the client's page. Only a missed pickup the client contested and that still counts; it clears the whole trip, and a pause it caused is lifted if the other missed pickups don't justify it (audited) | `REASON_REQUIRED`, `NOT_CONTESTABLE` | R-N3 |
| `GET /admin/escalations?state=&cursor=&limit=` | → `{items, next_cursor, total}`. Without `state`: emergency claims first, then the cases that wait for the team (never answered, asked again, or the client wrote since the team's reply), then the answered ones; `RESOLVED` lists the newest closed first. Each row: `{id, client_id, reason, reasons, state, summary, notes, request_ref, created_at, last_summary, last_asked_at, last_replied_at, new_ask_since_reply, client_wrote_at, hold_ends_at, resolved_at, resolution_note}`. `client_id` is an ID, never a name | | AS-6 |
| `GET /admin/escalations/{id}` | → `{escalation, thread, contested}`. `thread` is the conversation as stored: the client's and the agent's messages without personal details, the team's replies as typed, no internal events, cards as their kind only; it holds the chats of every ask of the case, and `starts_another_chat` marks where another begins. `contested` is the reservation the client pressed [I picked it up] on, with the other boxes of its trip. No tracing IDs | `NOT_FOUND` | AS-6 |
| `POST /admin/escalations/{id}/reply` | `{text (1–500)}` → escalation. The message goes to the conversation the escalation came from, or to the client's current chat if they left that one, as an `admin` message + CN-14. **Stored and shown as typed** (a person may have to give a phone number); whatever reads it for the model, a trace or an export cleans it first (INV-10). No agent turn is started. A first reply moves the case to IN_PROGRESS. **No priority endpoint exists** (R-PRI4) | `VALIDATION_ERROR`, `CHANGED_SINCE` (already resolved) | SM-9 |
| `POST /admin/escalations/{id}/resolve` | `{note?}` → escalation; the client's chat gets a `team_closed` card | `CHANGED_SINCE` | SM-9 |
| `POST /admin/abuse-flags/{id}/dismiss` · `/act` | `/dismiss {reason}`; `/act {action: "warn" \| "suspend", reason}` → flag. "Warn" notes that a warning was given and sends nothing. A flag is read on the page of the client it is about; there is no list of flags | `REASON_REQUIRED`, `CHANGED_SINCE` (already handled) | SM-11 |
| `GET /admin/answer-reports?state=&cursor=&limit=` · `GET /admin/answer-reports/{id}` | → `{items, next_cursor, total}`; each row carries the whole `reply`, `asked` (the client's message it answered), `reason`, `comment`, `state`, `category`, `in_regression`. The detail adds the context before the reply and the agent run | `NOT_FOUND` | AS-8 |
| `POST /admin/answer-reports/{id}/dismiss` · `/confirm` | `/confirm {category?, add_to_regression?}` → report. Without them a confirmed report is filed under `other` and joins the regression cases ([Real problem]). `category` is `understanding`, `decision`, `safety`, `language` or `other` | `CHANGED_SINCE` (already reviewed) | SM-10 |
| `GET /admin/answer-reports/export` | → `{cases}`: the confirmed reports that were added, with the reply, the 8 messages before it and the agent turn; cards as kind and title only (a card's lines hold a pharmacy's address); a team reply among those messages is cleaned when the copy is made | | AS-8 |
| `GET /admin/catalog/products?q=&cursor=&limit=` · `GET /admin/catalog/imports` | → the read-only catalog, controlled products included: each product with `code`, `controlled`, `prescription_required`, `same_medicine` (how many products share its key); and the catalog imports with their source file and date | | AS-9 |
| `GET /admin/health?days=` | `days` 1 to 30 (default 7) → `{days, agent, requests, marketplace, system, alerts}`: agent metrics (turns, latency, errors, fallbacks, tokens, cost, the assistant's limits per client and how many clients reached them today, today's spend against the day's share of the budget), request and marketplace metrics, system metrics (clock-check delay, pending turns, email failures, the worker's daily run). `alerts` are codes: `agent_error_rate`, `llm_spend`, `llm_daily_cap`, `dead_emails`, `clock_check_late`, `agent_turn_stuck`, `books_do_not_add_up`, `retention_failing`, `contact_views_limit`, `admin_login_locked` (R-AL). How late the worker is, is read from the oldest row it should already have handled | | AS-10, C14 |
| `GET /admin/audit?entity_type=&entity_id=&action=&kind=&actor=&cursor=&offset=&limit=` | → `{items, next_cursor, total}`, newest first. `action` is a whole action or a family (`pharmacy.`); `kind` is one family of the screen's filter (`pharmacies`, `stock`, `reservations`, `clients`, `requests`, `escalations`, `reports`, `flags`, `accounts`, `clock`). A row is in parts: `who` (`{kind, name, id}`: an admin and a pharmacy by name, **a client by an ID only**), `action`, `known_action`, `subject` (the console page it is about), `changed` (the names of the fields that changed, **never their values**), `state_from`, `state_to`, `counts`, `code`, `reason`, `occurred_at`. Every audit action has a sentence (`domain/audit_actions.py`), and a new action without one fails a test | | AS-11 |
| `GET /admin/demo-clock` · `POST /admin/demo-clock/advance` | `advance {minutes, reason?}` → `{server_now, offset_minutes, demo_mode}` (audited). The clock only moves forward: going back would put deadlines in the future again. Outside demo mode `GET` still answers, with `demo_mode: false` | `DEMO_MODE_OFF` (`advance` only) | R-DEMO |

---

## 7. Worked examples

### 7.1 Search → reserve → pickup
```http
POST /api/v1/reservations
Idempotency-Key: 5b1e…
{"listing_id": "a3f…", "qty": 1, "expected_price_lbp": 716000,
 "pickup_day": "2026-10-20", "days_of_use": 7}

201 Created
{"id": "e91…", "ref": "R-7K3Q2F", "state": "RESERVED",
 "status_text": "Reserved: pick up by Tue 21:00",
 "qty": 1, "price_each": {"lbp": 716000, "usd_approx": 8.0},
 "pickup_day": "2026-10-20", "deadline": "2026-10-20T19:00:00Z", "source": "search", …}
```
At the counter, the pharmacist types `R-7K3Q2F` (`GET /pharmacy/reservations?q=R-7K3Q2F`) and calls `POST /pharmacy/reservations/e91…/picked-up`.

### 7.2 Two clients tap the last box at the same moment
Both send `POST /reservations` for the same listing. The database lock lets one through (database.md §6):
- Client 1 → `201 Reserved`.
- Client 2 → `409 {"error": {"code": "NOT_ENOUGH_STOCK", "message": "Someone reserved this a moment ago.", "details": {"available": 0}}}`.

### 7.3 A plan card fails at tap time
```http
POST /api/v1/proposals/7c2…/execute
Idempotency-Key: 0d9…
{"selected_item_keys": ["concor", "aspirin"]}

409 Conflict
{"error": {"code": "GROUP_ITEM_FAILED",
  "message": "Aspirin was just taken at Pharmacy A, so nothing was reserved yet.",
  "details": {"failed_items": [{"item_key": "aspirin", "code": "NOT_ENOUGH_STOCK"}]}}}
```
The server also queues an agent turn. A few seconds later, the next poll returns a new plan card: "Reserve Concor ×2 alone?".

### 7.4 A chat message
```http
POST /api/v1/conversations/c41…/messages
{"text": "baddi augmentin 1g, ma fiye edfa3 aktar men 10$", "client_message_id": "9aa…"}

event: turn_started   data: {"client_message_seq": 12}
event: progress       data: {"label": "Searching…"}
event: message        data: {"seq": 13, "author": "agent", "kind": "card",
                             "text": "La2ayt 2 options taht l 10$:",
                             "cards": [{"card_id": "5d0e…", "origin": "proposal", "type": "reserve",
                                        "recommended": true, "action_label": "Reserve", …}], …}event: turn_completed data: {"agent_message_seq": 13, "outcome": "ok"}
```

### 7.5 The pharmacy marks a request's reservation "not available"
`POST /pharmacy/reservations/{id}/not-available {"units": 1}` triggers this, in one transaction:
1. stock is corrected;
2. the request item gets 1 unit back;
3. an `event` message is written to the request thread, and `pending_turn_at` is set.

Within seconds, the clock check runs the agent turn. The client's request page, which is polling, then shows the new plan or "asking pharmacies". If the request had already closed with everything reserved and its 6 hours are not over, it is OPEN again (rules.md R-RQ12), and a `request_reopened` card says so.

---

## 8. Interfaces between components (besides HTTP)

| Interface | Between | Contract |
|---|---|---|
| **Services** | API routers **and** agent tools → `services/` | The same Python functions do reservations, requests, watches and matching for both. Tools never call HTTP. That's why a tap and a tool can't disagree. A service never commits: the caller owns the transaction. |
| **Proposals** | agent tools → `proposals` table → API → browser | One stored row per agent card. Its `payload` per kind:<br>• `reserve`: `{listing_id, product_id, qty, price_lbp_shown, pickup_day, days_of_use, request_item_id?}`<br>• `reserve_group`: `{pharmacy_id, pickup_day, items: [{item_key, label, listing_id, product_id, qty, price_lbp_shown, days_of_use, request_item_id?}]}`<br>• `cancel`: `{order_id}`<br>• `request_summary`: `{items: [{product_id, qty, days_of_use, max_price_lbp}], alternatives_ok, district_id}`<br>• `constraint_change`: `{request_id, alternatives_ok? \| item_max_prices?}`<br>• `remove_item`: `{request_id, request_item_id}`<br>• `other_brand`: `{listing_id, product_id, instead_of_product_id, pharmacy_id}`<br>Every payload also holds `card` (`title`, `lines`, `prescription_notice`, `recommended`): the text the card shows, written by code when the tool creates it. `accept_offer` exists as a kind, but no tool creates it: offers are system cards with their own button. |
| **Deadlines on rows** | services (writer) → worker clock check (reader) | `orders.offer_expires_at` / `deadline` / `next_reminder_at`, `sourcing_requests.ends_at` / `window_checked_at`, `claims.ends_at`, `early_release_asks.respond_by`, `email_outbox.next_attempt_at` (rules.md R-T10, database.md §3.8) |
| **Decision events** | services → agent | A `chat_messages` row with `kind = "event"`, a JSON body `{type, ids…}` (types: `request_submitted`, `not_available`, `system_cancelled`, `early_release_unfulfilled`, `window_check`, `group_item_failed`, `items_unticked`, `constraints_changed`; `services/events.py`), and `conversations.pending_turn_at = now` (rules.md R-AG4) |
| **Turn lease** | API and worker | `conversations.turn_lease_until` / `turn_owner` (database.md §6). The API answers `CONVERSATION_BUSY` while it's held. |
| **Email** | services → `email_outbox` → worker → SMTP server | `{template: "CN-3" \| …, user_id, params}`. The address is resolved at send time; params hold display values and IDs only. The SMTP server is the local mail catcher in development, or Amazon SES (`services/email.py`). |
| **Clock** | everything | The app clock (`services/clock.py`): `now` is UTC plus the demo offset in demo mode, and a transaction's `today` is the Beirut date (`services/context.py`). Never `datetime.now()` or `CURRENT_DATE` in business logic (rules.md R-T11). What protects a login uses the transaction's `real_now`. |
| **Routing** | services and tools → `services/travel.py` → `routing.py` → OpenRouteService | `travel_to(tx, origin, pharmacy_ids) → {pharmacy_id: Travel}` for the time from a location to each pharmacy, and `legs(tx, origin, pharmacy_ids)` for every leg a plan with several stops can use (client to pharmacy, pharmacy to pharmacy). Both read the 24 h cache (N-43) or fall back to the straight-line estimate; `fetch` asks the routing service (`OpenRouteService.road_times`) for what is missing, within N-41, and after a failure the service is not asked again for a minute. The best visiting order is the planner's (`domain/planning.py`). Only travel times and area names leave this module towards the agent. |
| **Agent ↔ LLM; tool schemas; guards; traces** | agent | Defined in [agent.md](agent.md) |

---

## 9. OpenAPI, versioning and contract tests

- **Generated, not hand-written:**
  - FastAPI builds the OpenAPI spec from the Pydantic schemas;
  - `python -m dawalink.ops.export_openapi ../docs/openapi.json` (inside `backend/`) writes it to [openapi.json](openapi.json), and `npm run gen:api` (inside `frontend/`) generates the website's TypeScript types from it (`frontend/src/api/schema.d.ts`);
  - it is exported again in any change that touches the API, and `backend/tests/api/test_docs.py` fails when the committed file and the code differ.
- **The JSON spec is always served** at `/api/v1/openapi.json`. **The interactive docs** (`/api/v1/docs`) exist only when `APP_ENV=local` (`api/main.py`); a test checks both.
- **Versioning:** `/api/v1` until a breaking change. Additive changes (new optional fields, new endpoints) keep `v1`.
- **Contract tests** (`backend/tests/api/`), run with the rest of the backend's tests:
  - **The routes are walked, not listed by hand** (`test_every_route.py`, `test_contract.py`): every endpoint refuses a call with no login and a call with the wrong role (only a short list of public routes is exempt); every endpoint that takes a body refuses a wrong shape and a body that is not JSON; an ID that is not an ID is refused; an ID nobody has is `404`; every list refuses a page size or a place to go on from that is out of range; every change refuses another website's page. An endpoint added later is checked without anyone writing its test. The valid call of each endpoint is in the tests of its own feature (`test_accounts.py`, `test_search.py`, `test_pharmacy.py`, `test_admin.py` and the others).
  - **Every error code of §3.2 is caused by a test through the API** (`test_contract.py`, `test_every_error_code_is_caused_by_a_test_through_the_api`), and a test fails when a code is added without one. One code is no endpoint's answer: `LIMIT_EARLY_RELEASE` is what a tool tells the agent, tested in `backend/tests/services/test_early_release.py`.
  - **The catalog of §3.2 matches the code** (`test_error_catalog.py`): every code's HTTP status, in both directions.
  - **Schemathesis** (`test_fuzz.py`) runs with every other test: for each endpoint, as its own role, 12 requests that fit the schema and 12 made to break it, the same on every run (`EXAMPLES` can be raised for one run; `pytest -m fuzz` runs it alone). The API must never answer `500`, and an answer it describes must have the shape it describes. It can't reach a model, the routing service or email. It found three server errors, which are fixed (failure_matrix.md FI-25 to FI-27).
  - **Numbered pages** are tested in `test_counted_pages.py`, and the chat held by the team in `test_escalation_holds.py`.

---

## 10. Design choices

| ID | Choice | Why |
|---|---|---|
| API-D1 | **REST + JSON under `/api/v1`**; agent tools call the services in-process, not HTTP | Simple, standard, and the agent and taps share one code path |
| API-D2 | **One error format with stable codes; someone else's object returns `404`** | The frontend and tests rely on codes; IDs can't be probed |
| API-D3 | **Three button paths:** search → `/reservations`; agent cards → `/proposals/{id}/execute`; system cards → the object's endpoint. Proposals expire after 2 h and are single-use. | What you see is what you get, and search never involves the agent (a clean baseline) |
| API-D4 | **Price protection:** the tap sends the price shown; if it went up → `PRICE_CHANGED`, nothing reserved | Prices can change at midnight (tiers) or by the pharmacy's own price; the client never pays more than what was shown |
| API-D5 | **`Idempotency-Key` on every creating tap**; a group stores one key per order (`<key>:<position>`) | Double taps and retries never create duplicates. Every creating tap carries the header; a card's tap keys on its proposal (`proposal:<id>`), and the server derives the per-order keys of a group (database.md §3.4) |
| API-D6 | **Chat replies arrive whole, after the output check** (progress events while working; no word-by-word streaming) | Otherwise a blocked sentence could already be on screen |
| API-D7 | **Polling every 3 s** for new messages and cards while a chat or request page is open | Simple and reliable; works for worker turns and system cards |
| API-D8 | **Busy conversation → `409 CONVERSATION_BUSY`**, and the UI retries automatically | One turn at a time (R-AG2) without the user noticing |
| API-D9 | **Availability is capped at 5** in responses (+ a "more" flag) | R-S5, and exact stock levels can't be scraped |
| API-D10 | **Money:** integer LBP + `usd_approx` out; LBP or USD in, converted on the server | One conversion rule (R-C3) |
| API-D11 | **Internal `event` messages are never shown to clients**; pharmacies' decline reasons are **codes only** | Clean UI; no pharmacy text can reach the agent (R-AG8) |
| API-D12 | **CSRF:** the login token travels in a header, never a cookie, and every state-changing request must carry the website's `Origin`; CORS allows the website's address only | Two simple layers |
| API-D13 | **OpenAPI generated from the code and exported to `docs/openapi.json`** by a command; interactive docs only in development; contract tests (the walked routes, every error code, Schemathesis) | The contract can't drift from the code, and the website's types come from it |
| API-D14 | **The API's numbers** live in rules.md §5 with the others: polling 3 s (N-28) · 120 calls per minute per session (N-29) · proposal validity 2 h (N-30) · page size at most 50 (N-31) | Numbers live in one place |
| API-D15 | **Accounts can't be discovered:** registration answers "check your email" whatever the email (there is no `EMAIL_TAKEN`); the confirmation link confirms the email, answers `204` and logs nobody in; admins log in with a TOTP code; order and request numbers are random; the limits of §4, counted per network address from the address the platform states | Accounts can't be discovered; the admin account is protected; order numbers can't be guessed |
| API-D16 | **The login token in the `Authorization` header**; CORS for the website's address; `/health` always `200` while the process runs | The website and the API are two origins; a database outage must not make a healthy API process look dead |
| API-D17 | **Pickup days as dates:** a search takes `pickup_day` (a date); a `Listing` carries `pickup_days_allowed` and `expiry_limits_pickup`; an empty result also gives the latest pickup day that would work; a search answers `upcoming_days` | One set of pickup days everywhere; a later pickup leaves fewer days before expiry; the website never works out a date |

---

## 11. In the code

**The exact contract is the generated [openapi.json](openapi.json).** Paths below are under `backend/src/dawalink/`.

| What | Where |
|---|---|
| The application: middleware order, CORS, the routers, `/api/v1/docs` in development | `api/main.py` |
| The request ID, `Cache-Control`, the `Origin` check, the size limits, zero bytes, the last-resort `500` | `api/middleware.py` |
| Who is calling (the token, the role), the `Idempotency-Key`, the network address | `api/deps.py` |
| The error format, `ErrorCode`, `HTTP_STATUS`, each rule's status | `api/errors.py`; a rule's codes in `services/errors.py` |
| The per-minute limits, counted in memory | `api/limits.py` |
| Rows turned into answers (nothing decided there) | `api/present.py` |
| The bounds every number and text is checked against | `api/schemas/common.py`; the other models in `api/schemas/` |
| `GET /health` | `api/health.py` |
| §6.1: configuration, districts, places, registration, logins, passwords, the profile, the saved place, deleting an account | `api/routes/accounts.py` |
| §6.2 and `POST /reservations`: the catalog, the two searches, a listing's view, the last searches | `api/routes/search.py` |
| §6.3: a client's reservations, cancel, contest | `api/routes/reservations.py` |
| §6.3 offers, §6.5 requests, the demo clock | `api/routes/requests.py` |
| §6.4 watches and §6.8 notifications | `api/routes/watches.py` |
| §6.6 and §6.7: chats, request threads, messages, reports, tapping a card | `api/routes/conversations.py`; the stream in `api/chat_stream.py` |
| §6.9: the pharmacy's profile, the counter, early-release asks | `api/routes/pharmacy.py` |
| §6.9: the pharmacy's stock, prices and stock files | `api/routes/pharmacy_stock.py` |
| §6.10: the admin's console | `api/routes/admin.py` |
| How a login works (passwords, sessions, links, TOTP) | `services/auth.py` |
| Numbered pages and their `total` | `services/paging.py` |
| The audit log's sentences | `domain/audit_actions.py` |
| The OpenAPI export | `ops/export_openapi.py` |
| The contract tests | `backend/tests/api/` (§9) |
