# DawaLink: the documents

DawaLink connects clients who can't afford a medicine at full price with pharmacies selling **near-expiry stock at a discount**, for **urgent needs**: the client reserves now and picks the medicine up today or on one of the pharmacy's next open days (3 at most), and **the box must last the days they'll use it**.

At its center is **one agent with two modes**:
- an **assistant** clients chat with;
- an **autonomous sourcing agent** that owns a client's request for several medicines for a **6-hour window**. It plans, asks open pharmacies to release unlisted stock, and re-plans when things fail.

**The agent decides** which pharmacy (or route) the client should go to, from travel times, opening hours, price, stock and the expiry fit computed by code. It never sees coordinates. Everything that must be exact is plain code: stock, reservations, prices, deadlines, and **who gets scarce stock first** (first come, first served). Every consequential action needs a human tap.

To run DawaLink, start from the [root README](../README.md).

---

## Start here

| If you want to… | Read |
|---|---|
| Know what was claimed, measured and found | [The technical report](report/technical_report.md) |
| Understand the product and the agent in 10 minutes | [overview.md](overview.md) |
| See how the parts fit together | [architecture.md](architecture.md) |
| See why the agent is designed this way, with the options that were rejected | [design_decisions.md](design_decisions.md) |
| Know what the agent decides, its tools and their contracts, its memory and its guards | [agent.md](agent.md) |
| Know the API's contract and every error code | [api.md](api.md) · [openapi.json](openapi.json) |
| Know the exact rules (states, limits, timers, numbers) | [rules.md](rules.md) |
| See how it fails, and what the user sees then | [failure_matrix.md](failure_matrix.md) |
| See what is protected, from whom, and what risk is left | [threat_model.md](threat_model.md) |

## The documents

| Document | Content |
|---|---|
| [Technical report](report/technical_report.md) | The claim, the design's boundary, the final evaluation and its results, where it fails, cost, how to run it again, the limits |
| [Overview](overview.md) | The problem, the users, the agent's two modes, the features, why an agent, scenarios to try, what is out of scope |
| [Architecture](architecture.md) | The stack, the components and how they talk, the agent's place, routing, the repository's layout, how it runs |
| [Design decisions](design_decisions.md) | ADR-001 to ADR-004: where state lives and how a turn runs; one agent with two modes; priority is a rule in code; the agent decides the pharmacy |
| [The agent](agent.md) | Its decisions, modes, turn graph, 19 tools and `reply` with their contracts, prompts, memory, guards, limits, observability |
| [API](api.md) | Every endpoint: schemas, authentication, errors, rate limits; proposals and taps; the interfaces between components. The generated description is [openapi.json](openapi.json) |
| [Rules](rules.md) | State machines, rules, **all numbers**, invariants |
| [Database](database.md) | The tables, constraints, triggers, indexes, locking, the clock check, logins, retention, seeding |
| [Failure Matrix](failure_matrix.md) | Every known failure mode: detection, behaviour, what the user sees, its test, severity |
| [Threat model](threat_model.md) | Assets, attackers, trust boundaries, threats with controls and tests, residual risks |
| [User flows](user_flows.md) | What each user does, screen by screen; what the agent says and when; the notifications |
| [UI design](ui_design.md) | The visual language, layouts, components, states, accessibility, low-end phones |
| [Configuration](configuration.md) | How it runs locally, every setting, the database logins, the designed deployment |
| [The demo accounts](demo_accounts.md) | The 60 invented pharmacies and 40 invented clients a local DawaLink starts with (written by a command) |

The evaluation has its own pages: [the final evaluation](../eval/final/README.md), [its results](../eval/final/RESULTS.md), [its failure analysis](../eval/final/FAILURES.md), and [the development evaluation](../eval/history/README.md).

## The IDs

The code's comments and tests cite these documents by ID, so a rule can be followed from its statement to its code and its test.

| ID | Means | Defined in |
|---|---|---|
| `R-…` | A rule (for example `R-F1`, the expiry fit) | [rules.md](rules.md) |
| `N-…` | A number: a window, a limit, a timer | [rules.md](rules.md) §5 |
| `INV-…` | An invariant that must always hold | [rules.md](rules.md) |
| `SM-…` | A state machine | [rules.md](rules.md) |
| `FX-`, `FA-`, `FR-`, `FI-`, `FS-`, `FO-…` | A failure mode: external components, the agent, races, input, security, operations | [failure_matrix.md](failure_matrix.md) |
| `TH-…`, `RR-…` | A threat; a residual risk | [threat_model.md](threat_model.md) |
| `CS-`, `PS-`, `AS-…` | A screen of the client, the pharmacy, the admin | [user_flows.md](user_flows.md) |
| `AF-`, `RF-`, `CF-…` | A flow of the agent in a chat, in a request, across sides | [user_flows.md](user_flows.md) |
| `CN-`, `PN-…` | A notification to a client, to a pharmacy | [user_flows.md](user_flows.md) |
| `C1`…`C18` | A feature | [overview.md](overview.md) |
| `ADR-001`…`ADR-004` | A design decision with its options | [design_decisions.md](design_decisions.md) |
| `AG-D`, `API-D`, `DB-D`, `TM-D`, `UI-D`, `FM-D`, `R-D`, `INF-D…` | A design choice of one document | that document's "Design choices" section |
| `E1`…`E8` | A suite of the development evaluation | [eval/history/README.md](../eval/history/README.md) |

A few labels of another kind (such as `BLD-D54`) appear in the evaluation's case files and saved runs. They are internal change labels; the rule each one stands for is the `R-…` rule named beside it.

---

## Glossary

| Term | Meaning |
|---|---|
| **Agent: assistant mode** | The chat. It understands the client, asks **once** for what it wasn't told (where, for how many days, when) and then always searches (`R-AG9`); it explains options and proposes reservations. For one medicine that no pharmacy lists, it starts a watch and asks pharmacies on its own, then says what it did (`R-RQ4`). |
| **Agent: sourcing mode** | Works **on its own** on a sourcing request during its window: plans, opens claims, asks pharmacies, re-plans, escalates. It needs a client tap for anything consequential. |
| **Sourcing request** | "Find these 1–5 medicines for me now": items, district, optional budget. It starts in the chat, from the agent's [Start sourcing] card (there is no form). It searches for **6 hours** and can only be started **08:00–20:00**. Outcome: FULFILLED, PARTIAL, UNFULFILLED or CANCELLED. |
| **Search window** | Results for what's listed come **immediately**. The 6 hours is how long DawaLink keeps trying **in the background** for the items it didn't find (new stock, asking pharmacies). One hour before the end, the agent gets a last chance to re-plan. |
| **Request hours** | 08:00–20:00. Outside them: "come back tomorrow" (for requests and watches only; search and reserving always work). |
| **Request item** | One medicine in a request: searching → plan ready → **secured** (all units reserved), or waiting / unavailable. |
| **Plan / group reserve** | The agent's proposal for several medicines, one card per pharmacy (a quantity may be split across pharmacies). **[Reserve these]** reserves the ticked items **all or none**. |
| **Proposal** | A card created by a tool and stored server-side. The agent only chooses which to show; a tap sends the proposal's ID, and the server re-checks everything. |
| **Product** | One medicine from the Ministry of Public Health's list: name, ingredients, strength, form, public price (LBP), units per pack |
| **Units** | All quantities are counted in units. 1 unit = 1 pack. |
| **Equivalence group** | Same ingredient(s), strength and form ("same medicine, another brand"). An extended-release form never matches normal release. **Another brand is only ever shown**, with "ask the pharmacist first" and the pharmacy's phone: it is never reserved, planned or waited for automatically. |
| **Inventory item** | A pharmacy's private stock of one product batch: on hand, reserved, expiry. The pharmacy keeps quantities current (edits or uploads). |
| **Zone** | By days to expiry: *near-expiry* 0–180 (can be listed, and each pharmacy decides which; no fixed minimum) · *early-release* 181–270 (private; the agent may ask) · *private* > 270. Computed live. |
| **Listing** | An inventory item's publication state. Visible when it is near-expiry, in stock, its pharmacy is approved, and the pharmacy lists it: by its own rule ("at 60 days left or fewer") or by hand. Not a separate object. |
| **Order / reservation** | One quantity from one pharmacy. A tap **reserves it instantly** (no confirmation step). The client shows the **order number** (`R-…`) at the counter; the pharmacy presses **[Picked up]** or **[Not available]**. |
| **Pickup time** | Set by each pharmacy: how far ahead a client may choose the pickup day (1–3 days, default 1). Not picked up by closing time that day → back to stock (a "missed pickup"; the boxes of one tap count as one, `R-N1`). |
| **Pickup day** | The day the client says they'll come: today (if the pharmacy stays open at least 1 h more) or a next open day within the pickup time, 3 open days at most. The same days everywhere: search, the reserve sheet and the agent. A later day leaves fewer days before the box expires. |
| **Days of use** | How many days the client will take the medicine (asked; 1 if unknown, with an expiry warning, and the agent then recommends the box with the latest expiry, `R-F2`) |
| **Expiry fit** | A box is offered only if it's still valid on the last day of use: `expiry ≥ pickup day + days of use − 1`. Otherwise: "No match: the boxes expire too early for N days." |
| **Location** | Shared from the phone ("Use my location"), or **a pin the client puts on a map**, or **an area the client names in chat** ("I'm in Hamra": looked up in DawaLink's own list of districts, towns and villages, its centre is used), or a district; pharmacies have a map pin. Stored rounded; **never sent to the AI**, which only knows the area's name. |
| **Search area** | An area the client names as where to look, up to `N-58` together (`R-S2`): only the pharmacies of those areas are searched, travel times still count from where the client is, and when none has the medicine the agent says there is none in these areas. |
| **Travel time** | Road time by car and on foot, computed by code (OpenRouteService; a straight-line "about" when it is down or has no key) |
| **Recommendation** | The agent's choice of pharmacy (or route), with a one-sentence reason, plus up to 2 alternatives |
| **Claim** | **One need for one medicine**, waiting for stock: a **watch** ([Notify me], or started by the agent in a chat for a medicine no pharmacy lists) or a **waiting request item**. Matching and early release both work for the same claim; the first offer the client accepts wins. |
| **Offer / hold** | Stock held for one claim for **2 hours**, after matching or after a pharmacy accepts an early release. The client taps to accept, which reserves it. |
| **Priority rule** | Who gets scarce new stock first: **first come, first served** (the claim that started waiting first). Computed by code. **Nobody can change it**: not the AI, not an admin. |
| **Early release** | The agent asks up to 3 **open** pharmacies to release stock they keep off their listings: boxes 181–270 days from expiry, or nearer boxes their own rule holds back. They have 2 hours to answer, and set the price. |
| **Prescription notice** | "Prescription needed: bring it to the pharmacy." The pharmacist checks it at the counter; DawaLink doesn't schedule or judge prescriptions. Shown on every product except those on the Ministry's own no-prescription list (`R-C7`). |
| **The chat with the team** | After someone of DawaLink's team replies to an escalation, the client's chat is with the team: what the client writes goes to the person and starts no agent turn, until the case is closed, the client starts a new chat, or `N-55` passes since the team's last reply (`SM-9`). |
| **Opening hours** | A pharmacy's weekly schedule. Used for "open now", pickup deadlines and the Open/Closed badge. |
| **Clock check** | The worker loop that runs every few seconds and acts on overdue rows (offers, reservations, windows, asks, agent turns, emails). There is no jobs table. |
| **Case state** | The agent's structured working memory for a conversation or request |
| **Informational vs decision event** | Informational events post a **template card** (no model call). Decision events (not available, early release failed, the window check, unticked items) run an **agent turn** to re-plan. |
| **Tool** | Code the agent can call. It validates its input, returns codes and IDs (never text typed by pharmacies), and **can't** create, accept or cancel orders or requests, or change priority, prices or stock. |
| **Degraded mode** | The model down or over budget: search and everything else work, and requests keep their state |
| **Demo clock** | An admin control, in demo mode only, that fast-forwards the app's time to show time-based behaviour live |
