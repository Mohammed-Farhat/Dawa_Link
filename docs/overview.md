# DawaLink: overview and features

What DawaLink is, who uses it, what its agent does, the features C1 to C18, the scenarios a reader can try, and what is out of scope.

## In short

- **The problem.** Some people cannot afford a medicine at full price. Pharmacies hold boxes that come close to their expiry date before they are sold. DawaLink connects the two: the client reserves a discounted near-expiry box now and picks it up today or on one of the pharmacy's next open days.
- **The agent's purpose:** bring the client's need to the right pharmacy. It decides which pharmacy (or which route, for several medicines) the client should go to, from facts that code computes: travel time, opening hours, price, stock and whether the box lasts the client's days of use.
- **One agent, two modes:** an **assistant** the client chats with, and an **autonomous sourcing agent** that owns a client's request for 1 to 5 medicines during a **6-hour search window**.
- **What stays plain code:** stock, reservations, prices, deadlines, the expiry fit, and who gets scarce stock first (first come, first served). Every consequential step needs a human tap.
- **Scope: logistics only.** No clinical function, no online payment, no delivery, no controlled medicine.

**Numbers:** [rules.md](rules.md) §5 is the source of truth; the numbers on this page are summaries.

---

## 1. Goal

Connect **clients who cannot afford a medicine at full price** with **pharmacies selling near-expiry stock at a discount**, so the client gets the medicine **when they need it, now**, and the pharmacy doesn't throw it away. Near-expiry medicine suits **urgent needs**: the client picks it up today or on one of the pharmacy's next open days (3 at most), and the box must **last the days they'll use it**.

**The agent's purpose:** bring the client's need to the right pharmacy. **The agent decides** which pharmacy the client should go to (or the route, for several medicines). It bases this on travel time, opening hours, price, stock and the expiry fit, together with what the client tells it.

The core of DawaLink is an **agent that works on clients' medicine needs**: it understands them, plans, sources (including stock that isn't listed yet), re-plans when things fail, and reports back. Everything that must be exact is plain code, and every consequential step needs a human tap.

### Boundaries
| DawaLink does | DawaLink never does |
|---|---|
| Find, plan, ask pharmacies, reserve (after a tap), notify | Recommend a medicine or dose, or answer "can I take X with Y?" |
| **Recommend where to go:** the pharmacy that fits best (route, hours, price, a box that lasts) | Send the client's location to the AI (it only sees travel times) |
| **Show** where another brand of the same medicine is (same ingredient + strength + form), only with consent, with "ask the pharmacist first" and the pharmacy's phone | Suggest a "similar" medicine; reserve, plan or wait for another brand on its own |
| Tell the client a prescription is needed ("bring it to the pharmacy") | Read, judge or schedule prescriptions (the pharmacist checks at the counter) |
| **Apply a fixed, transparent rule** when stock is scarce: first come, first served | **Let the AI, or anyone, decide who gets a medicine first** (no triage) |

---

## 2. Users

| User | Uses DawaLink to |
|---|---|
| **Client** (patient or caregiver) | Search, chat with the assistant, or **start a sourcing request from the chat**; reserve; pick up and pay at the counter |
| **Pharmacy** (approved) | Keep inventory current, choose what it lists, see reservations, mark them **picked up** or **not available**, answer early-release asks |
| **Admin** (platform operator) | Approve pharmacies, handle escalations (human help), review reported answers, watch agent health |
| **DawaLink agent** | **Two modes, one agent:**<br>• **Assistant** (interactive chat);<br>• **Sourcing** (autonomous: owns a client's request for its 6-hour window). |

---

## 3. How it works

```
PHARMACY                      DAWALINK                                              CLIENT
uploads / edits inventory ──► private inventory ──(listed by the pharmacy's ───► public listings ◄── search page
                                                   rule, inside 0–180 days)  ▲              ◄── assistant (chat)
                                                                             │              ◄── SOURCING REQUEST
                                   ┌──────────────── AGENT ──────────────────┴────┐        (started from the chat:
                                   │ understand → plan (several medicines) →      │         "Concor ×2, Glucophage ×1,
                                   │ propose (client taps) → claim or early        │          Aspirin ×1, now")
                                   │ release → wait → re-plan → report / escalate  │
                                   └───────────────────────────────────────────────┘        (6-hour search window,
                                                                                               08:00–20:00 to start)
reservation (instant, after the client's tap) ──► pickup within the pharmacy's pickup time ──► [Picked up]
answers early-release ask ◄── agent asks open pharmacies holding unlisted stock (held back, or 181–270 days)
                              matching: new stock → waiting claims, FIRST COME FIRST SERVED (code, not the LLM)
```

---

## 4. Core features

Each feature has an ID (C1 to C18) that the other docs, the tests and the Failure Matrix reuse, and a **Tested by** line pointing to the tests that hold it.

### Agent features

#### C6: Assistant (interactive mode)
A chat in the client portal: English, Arabic, **Arabizi**, brand names, misspellings. Replies are text plus **cards and buttons**. **Cards are created by tools; the agent chooses which to show** ([rules.md](rules.md) R-AG7).
1. **Understands** free text and maps it to exact catalog products; asks with chips when something is ambiguous.
2. **Uses what matters:**
   - quantity;
   - **days of use**;
   - **pickup day** (today, or one of the pharmacy's next open days, 3 at most; a later day leaves fewer days before the box expires);
   - location (shared, a place on the map, an area named in chat, or the profile's home);
   - **where to look** (nearest, areas the client names, or anywhere): a place named as where to look is searched as such, and is not where the client is;
   - budget;
   - whether they want to hear about other brands;
   - the client's situation (no car, free after 18:00…).

   **It asks once, then always searches** (rules.md R-AG9): one short message asks for what the client hasn't said of where, how many days and when; "I don't know" or "any" is an answer; whatever the reply, it searches and says what it assumed. It never asks car or on foot (by car is assumed, and the walking time is shown too), nor the box size.
3. **Decides where the client should go:**
   - compares the pharmacies whose boxes last long enough (travel time by car and on foot, opening hours, price, stock) with what the client said;
   - **recommends one**, with a reason, and shows up to 2 alternatives;
   - for **several medicines**, it plans the route (C18).
4. **Proposes reservations.** The client's tap reserves. It **re-plans** when an option is taken or a pharmacy marks it not available.
5. **When nothing fits:** it says why (listed nowhere, not in the areas named, over the budget, expires too early, not on that day, not enough in one box). For **one medicine no pharmacy lists**, it starts a watch (C9) and asks open pharmacies (C8) **on its own, in the same turn, then tells the client** (rules.md R-RQ4). For several medicines, or "keep looking", it shows the [Start sourcing] card for a **sourcing request** (C17).
6. **Shows the prescription notice** for items that need one.
7. **Manages reservations and requests:** status, and cancelling (with a tap).
8. **Escalates to a human:** when asked, when it's stuck, or when the client claims an **emergency** (nobody changes priority). From the team's first reply the chat is with the team, and the agent answers nothing written to them, until the case is closed, the client starts a new chat, or N-55 passes (rules.md SM-9).

**Boundaries (enforced in code):**
- no medical advice;
- never a phone number to dial for a doctor, an ambulance or emergency services: it tells the client to contact a doctor or emergency services;
- other brands: same composition only, with consent, and **shown, never reserved for the client**: the pharmacist says whether a brand suits them;
- a controlled medicine is answered "not sold here";
- **never reserves, cancels or creates a request without a tap**;
- client-scoped tools;
- no personal data in LLM calls;
- never sees text typed by pharmacies, except their admin-approved names;
- can't change prices, stock or priority;
- a reply never claims a watch, an ask or a hand-over that no tool of the turn made (rules.md R-AG10);
- limits on tool calls, turns and tokens.

**Tested by:** [`agent/test_turn.py`](../backend/tests/agent/test_turn.py), [`agent/test_tools.py`](../backend/tests/agent/test_tools.py), [`agent/test_reply_guards.py`](../backend/tests/agent/test_reply_guards.py), [`agent/test_privacy.py`](../backend/tests/agent/test_privacy.py), all on a scripted model. What the real model does in a conversation is measured by the evaluation (C16).

#### C17: Sourcing requests (autonomous mode)
A **request** is for **1 to 5 medicines** the client needs **now**, with the days of use of each medicine, and optionally a budget and "tell me about other brands" (they are shown, never reserved or waited for automatically). It starts **in the chat only**: the agent prepares a summary card and the client taps [Start sourcing]. There is no request form and no cart; an empty search page offers to open the chat with the medicine named. The request starts from the location the chat knows, else from the client's home, and its thread starts from what the client told the agent there; the agent plans at once. Requests can be started **08:00–20:00** ("come back tomorrow" otherwise). **The agent owns the request for 6 hours:**

| The agent may do on its own | The agent needs a client tap for |
|---|---|
| Search; plan (C18); open claims so matching offers new stock; **ask open pharmacies to release unlisted stock** (C8); schedule follow-up checks; escalate | Reserving (one tap per pharmacy group); accepting an offer; changing constraints (budget, hearing about other brands); removing an item; cancelling |

- **The agent wakes up when:**
  - the request is started;
  - the client writes in the request thread;
  - a pharmacy marks a reservation **not available**;
  - an early-release request fails;
  - items are still missing **1 hour before the window ends**;
  - a group reserve left some items unticked;
  - the client accepts a change the agent proposed (other brands, a higher budget).
- **Request page:** the items with their status (reserved, searching, asking pharmacies, watching, not found), the plan cards, a plain-language timeline of what the agent did, and a thread to talk to the agent.
- **Closing:** after 6 hours, or when every item is resolved. The outcome is FULFILLED, PARTIAL or UNFULFILLED (or CANCELLED by the client), and the client gets a summary.
- **Reopening:** a closed request opens again when one of its reserved boxes is lost at the pharmacy ([Not available], or a system cancel) before its 6 hours are over (rules.md R-RQ12). Never after the 6 hours, never a request the client cancelled.

**Tested by:** [`services/test_requests.py`](../backend/tests/services/test_requests.py), [`api/test_requests.py`](../backend/tests/api/test_requests.py), [`agent/test_worker_turns.py`](../backend/tests/agent/test_worker_turns.py).

#### C18: Multi-medicine planning
- A deterministic tool, `plan_basket`, returns candidate plans covering several medicines. **One medicine's quantity can be split across pharmacies** (Concor ×2 = 1 at A + 1 at B). Each plan uses only boxes that **last the client's days of use**, and comes with its **route** (the best visiting order and the total travel time). A plan never has a stop that buys nothing. **The agent decides** which plan to recommend, from these facts and the client's situation.
- The agent **chooses** among them using the client's stated preferences (e.g. "cheapest even if two trips"), **explains** the choice, and **proposes** it as one card per pharmacy.
- The agent **always reports item by item** what it found and what it didn't. A card can hold any subset (e.g. only Concor), and the missing items go to early release or a claim.
- **[Reserve these]** reserves the ticked items of that card **all or none**. If one fails at tap time, the agent says which one and offers the rest.

**Tested by:** [`unit/domain/test_planning.py`](../backend/tests/unit/domain/test_planning.py), [`services/test_planning.py`](../backend/tests/services/test_planning.py), and the planner's set of 50 baskets with known best plans ([`unit/evals/test_plan_set.py`](../backend/tests/unit/evals/test_plan_set.py)).

#### C8: Early release (unlisted stock)
- The agent asks up to **3 pharmacies that are open now** whose **private** inventory holds the medicine, either in the early-release window (181–270 days to expiry) or nearer its expiry and held back by the pharmacy's own listing rule, to release it for a watch or a request item. Only a box that lasts the client's days of use is asked for, and never one the pharmacy paused. Whom to ask is decided on road times. The pharmacy sets the price (≤ the public price); DawaLink suggests one.
- Pharmacies accept (quantity, price) or decline within **2 hours**, with no penalty.
- An acceptance becomes an **offer** the client accepts with a tap → reserved.
- If watching finds stock too, **the first offer the client accepts wins**, and the other is cancelled at once.
- **Privacy:** private inventory is never revealed, except through an accepted offer.

**Tested by:** [`services/test_early_release.py`](../backend/tests/services/test_early_release.py).

#### C9: Watches and matching (first come, first served)
- A **claim** is one need for one medicine. Two kinds exist: a client **watch** ([Notify me] on a medicine's own page, or started by the agent on its own for one medicine listed nowhere, C6) and a **waiting request item**. A claim lasts **6 hours**.
- When stock becomes available, **code** offers it to matching claims **first come, first served** (whoever started waiting first), within 30 minutes by car of the client, and only boxes that last their days of use. A request item's claim waits only for what its client cannot already reserve with a card they hold (rules.md R-PRI7).
- The winner gets a **2-hour hold** (an offer). If it isn't taken, the next claim gets it.
- **Nobody ranks clients**: not the agent, not an admin. Emergency claims get human help, not priority.

**Tested by:** [`services/test_matching.py`](../backend/tests/services/test_matching.py), [`unit/domain/test_allocation_and_search.py`](../backend/tests/unit/domain/test_allocation_and_search.py), [`unit/domain/test_needs.py`](../backend/tests/unit/domain/test_needs.py), [`races/test_races.py`](../backend/tests/races/test_races.py).

#### C15: Degraded mode
If the LLM is down, over budget, or not configured:
- the chat says the assistant isn't available and points to Search;
- **requests keep their state**: matching, timers and offers keep running in code, and agent turns resume when the LLM is back;
- every button keeps working.

**Tested by:** [`agent/test_reliability.py`](../backend/tests/agent/test_reliability.py).

### Supporting platform (kept minimal)

#### C1: Accounts and roles
- Client, pharmacy and admin roles. **Server-side sessions** (logout and suspension take effect instantly).
- **Pharmacies:** registration (with a map pin) → email confirmed → admin approval → upload unlocks. Name and licence are changed by an admin after approval; the pharmacy changes its own phone, address and pin.
- **Clients:** log in to search; a **verified email** is needed for the assistant, requests, reserving and watches. Sign-ups are rate-limited per network address, and **never reveal whether an email already has an account**. **The confirmation link confirms the email and logs nobody in:** the person then logs in with their password.
- **Admins:** created from the command line, and log in with a password and a one-time code from an authenticator app (TOTP, [threat_model.md](threat_model.md) TM-D8).
- **"Forgot your password?"** for clients and pharmacists, never admins: a link by email that works once (rules.md R-AU9). **"Delete my account"** for clients, with the password typed again (rules.md R-AU10); a pharmacy is suspended by an admin instead.

**Tested by:** [`api/test_accounts.py`](../backend/tests/api/test_accounts.py), [`api/test_password_reset.py`](../backend/tests/api/test_password_reset.py), [`api/test_account_deletion.py`](../backend/tests/api/test_account_deletion.py), [`api/test_pharmacy_registration.py`](../backend/tests/api/test_pharmacy_registration.py).

#### C2: Medicine catalog
- **Imported by a script** from the Ministry of Public Health's public price list and drug database (source and date stored): 5,628 medicines, from the list dated 2026-11-11.
- Same-composition groups (conservative: same ingredients, strengths and form).
- **Prescription required by default**, except the medicines on the Ministry's own list of those sold without a prescription (rules.md R-C7); used for the notice only.
- **Controlled substances removed entirely.**
- Quantities in **units** (`units_per_pack = 1` by default).
- Admins get a read-only view.

**Tested by:** [`db/test_catalog_import.py`](../backend/tests/db/test_catalog_import.py), [`unit/catalog/test_rules.py`](../backend/tests/unit/catalog/test_rules.py), [`unit/catalog/test_otc_list.py`](../backend/tests/unit/catalog/test_otc_list.py).

#### C3: Inventory
- A **fixed CSV template** (a spreadsheet saves one): product, strength (optional), batch, expiry, quantity, code (optional, the Ministry's number). An Excel workbook is refused with how to save it as CSV.
- Row-level errors with "did you mean…" suggestions.
- A **change summary → [Apply]**; reserved stock is never reduced by an upload or edit.
- **Quick quantity edits** (e.g. after a sale in the shop), plus a manual add form.
- The inventory is **private**.

**Tested by:** [`services/test_inventory.py`](../backend/tests/services/test_inventory.py), [`api/test_pharmacy_stock.py`](../backend/tests/api/test_pharmacy_stock.py).

#### C4: Near-expiry publishing and pricing
- Items **0–180 days** from expiry can be listed, and **each pharmacy decides which**: by themselves when they have 30, 60, 90 or 180 days left (180 is the default), never by themselves, or one by one by hand. Nothing is listed with more than 180 days left. A box the rule holds back stays private, and the agent may ask for it (C8). There's no fixed minimum: whether a box suits a client depends on their **days of use** (C7).
- **System-wide discount tiers** (25% / 40% / 60% by days left), with a **per-item price override** (≤ public price; 0 = donation).
- Pharmacies can pause items.
- Prices are stored in LBP and **shown in LBP + ≈ USD**.

**Tested by:** [`unit/domain/test_pricing_and_money.py`](../backend/tests/unit/domain/test_pricing_and_money.py), [`unit/domain/test_stock_and_orders.py`](../backend/tests/unit/domain/test_stock_and_orders.py), [`db/test_functions.py`](../backend/tests/db/test_functions.py).

#### C5: Search page (non-chat UI, baseline and fallback)
- Search by name among the medicines in stock, from the first letter, from the client's location (shared, a place on the map, or the home); a misspelled name is shown as the closest one and said to be. Filters: the order, a price limit, "open now" and the place. The client's last searches are kept in their account. The **days of use** and the pickup day are asked in the reserve sheet, where the fit is checked. Search shows the medicine that was searched, never another brand.
- Each result shows the pharmacy, its area and its **travel time** (car and on foot), price (LBP + USD), discount, expiry, the prescription notice, availability (exact up to 5) and [Reserve].
- **Empty results:** [Ask DawaLink to find it] (opens the chat with the medicine named); on a medicine's own empty page, also [Notify me] (a 6-hour watch).
- The search page reserves one medicine at a time; there is no cart.

**Tested by:** [`api/test_search.py`](../backend/tests/api/test_search.py), [`api/test_search_by_name.py`](../backend/tests/api/test_search_by_name.py), [`services/test_search.py`](../backend/tests/services/test_search.py).

#### C7: Reservations and pickup
- A tap **reserves immediately** and **locks the stock**. There is no confirmation step.
- The pharmacy is notified (screen + email) and puts the box aside.
- The client chooses the **pickup day**: today, or a next open day within the pharmacy's pickup time (1–3 days, default 1). The deadline is closing time that day.
- **The box must last the client's days of use** from that day (if they don't know: 1 day, with the expiry date shown as a warning). Otherwise it isn't offered: "No match: the boxes expire too early for 12 days of use."
- **At the counter:** the client shows the **order number**; the pharmacist checks the prescription if needed and presses **[Picked up]**.
- **[Not available]** (all or some units) → the client is told and, for agent orders, the agent re-plans. No penalty.
- **No-shows** (a "missed pickup" on screen): not picked up in time → back to stock; 2 in 30 days → 7-day pause. The boxes reserved with one tap count once (rules.md R-N1). A client who did pick up can contest it with [I picked it up].
- **Pickup reminders:** every 12 hours and 2 hours before the deadline, never in the first hour (rules.md N-8).
- **Limits:** 5 open orders, 3 units per same-medicine group.
- Pharmacies never see client identity.

**Tested by:** [`services/test_orders.py`](../backend/tests/services/test_orders.py), [`unit/domain/test_expiry.py`](../backend/tests/unit/domain/test_expiry.py), [`unit/domain/test_pickup_and_windows.py`](../backend/tests/unit/domain/test_pickup_and_windows.py), [`api/test_missed_trip.py`](../backend/tests/api/test_missed_trip.py).

#### C10: Notifications (essential set)
- **Email + in-app.** Emails go through an outbox; on a local machine every email is caught by a local mailbox, and nothing leaves the machine.
- **Clients:** verification, reserved, not available, reminder, missed pickup, paused, offers, watch ended, request updates, admin reply, a link to set a new password and "your password was changed".
- **Pharmacies:** new reservation, early-release ask, client cancelled, registration approved, rejected or needing more information, suspension, stale inventory.
- Templates only: the LLM never writes an email.

**Tested by:** [`services/test_email.py`](../backend/tests/services/test_email.py).

#### C11: Pharmacy portal
Today (the counter: the order-number box, **[Picked up]** / **[Not available]**, the asks from DawaLink), reservations, inventory (upload and quick edits), listings (override, pause, list by hand), early-release asks, settings (weekly hours, **pickup time**, the listing rule, phone, address and pin).

**Tested by:** [`api/test_pharmacy.py`](../backend/tests/api/test_pharmacy.py), [`api/test_pharmacy_stock.py`](../backend/tests/api/test_pharmacy_stock.py).

#### C12: Admin console
- Pharmacy approvals, corrections and suspensions.
- Clients, each shown as an ID, a status, counts and their last reservations and requests; the name, email and phone only through an audited view.
- **Escalations** (reply and close; **no priority changes**), including a contested missed pickup.
- **Reported answers:** [Real problem] or [Not a problem]; confirmed ones join an export of regression cases.
- Agent-related abuse flags, on the page of the client they are about.
- Read-only catalog.
- **Agent and system health** (C14).
- Audit log.
- **Demo clock** (demo mode only).

**Tested by:** [`api/test_admin.py`](../backend/tests/api/test_admin.py), [`api/test_admin_accounts.py`](../backend/tests/api/test_admin_accounts.py), [`api/test_escalation_holds.py`](../backend/tests/api/test_escalation_holds.py).

### Cross-cutting

#### C13: Safety and security
- Authentication (server-side sessions), roles, row-level ownership; **agent tools scoped to the client**.
- **Location privacy:** shared only when the client taps "Use my location" or picks a place on the map; stored rounded; **never sent to the AI** (it sees travel times and place names only).
- Personal data removed before every LLM call (known account identifiers + phone and email patterns).
- **Taps execute, the agent proposes; cards come only from tools.**
- Schema-checked tools; injection treated as data; **no text typed by pharmacies reaches the LLM** except their admin-approved names; replies shown as plain text (no links); a clinical guardrail.
- Rate limits; an audit log of every state change and its actor.
- **Threat model:** [threat_model.md](threat_model.md) (assets, attackers, 73 threats with their tests, and the risks that remain).

**Tested by:** [`agent/test_privacy.py`](../backend/tests/agent/test_privacy.py), [`api/test_every_route.py`](../backend/tests/api/test_every_route.py), [`api/test_fuzz.py`](../backend/tests/api/test_fuzz.py), the folder [`security/`](../backend/tests/security/).

#### C14: Observability (AgentOps)
- Every turn, model call and tool call is recorded in the app's own tables (`agent_runs`, `agent_tool_calls`: latency, tokens, cost, retries, errors), and in Langfuse when its keys are set.
- **The admin's Health page** counts, over 24 hours, 7 or 30 days:
  - the agent: turns, errors, fallbacks, guardrail triggers, tokens, cost, tool calls and their errors, the model and the prompt version;
  - requests: outcomes, the share fulfilled within the window, re-plans per request, early-release asks and acceptances, escalations by reason, **cost per fulfilled request**;
  - the marketplace: reservations, picked up, [Not available], no-shows, units saved;
  - the alerts that stand now.

**Tested by:** [`agent/test_worker_turns.py`](../backend/tests/agent/test_worker_turns.py) (tracing), [`api/test_admin_accounts.py`](../backend/tests/api/test_admin_accounts.py) (the Health page).

#### C16: Evaluation
| Part | What it measures | Where |
|---|---|---|
| **The final evaluation** | 104 cases on a frozen copy of the demo world, each in English, Arabizi and Arabic, played three times by a second model that writes as the client and presses the buttons itself; one rubric read by code from the tables and the trace; a judge model; the search page alone on the same cases; Claude Sonnet 5.5 as the agent on 53 cases | [`../eval/final/README.md`](../eval/final/README.md), [`../eval/final/RESULTS.md`](../eval/final/RESULTS.md), [`../eval/final/FAILURES.md`](../eval/final/FAILURES.md) |
| **The development suites E1 to E8** | Understanding (180 messages in Arabizi, Arabic and English), the three-contender simulation (the search page, a scripted policy with no AI and the same tools, the agent), ablations, safety (70 attacks), the planner (50 baskets), real-world constraints, conversations with a played client, 130 scenarios | [`../eval/README.md`](../eval/README.md) |
| **A free check before each commit** | The planner is exact on the 50 baskets; the datasets are valid; the saved results hold nothing personal; one simulated day with no AI secures no fewer units than recorded | [`../backend/tests/README.md`](../backend/tests/README.md) |

The development suites ran on earlier prompts and a simulated world; they are development history, and the final evaluation is the result.

---

## 5. Why an agent (and where it stops)

| Code (deterministic) | Agent (judgment) | Humans (approval) |
|---|---|---|
| Search, travel times, routes, the expiry fit, `plan_basket` candidates | Understanding messy multilingual needs; **deciding which pharmacy or route** fits the client's situation | Client taps: reserve, accept, start or cancel a request, change constraints |
| Stock locks, reservations, deadlines, the clock check | **Deciding what to do next** on a request: wait, ask pharmacies, re-plan, suggest relaxing constraints, escalate | Pharmacy marks picked up or not available; answers early-release asks |
| **Priority allocation** (first come, first served) | Explaining options, outcomes and the rule to the client | Admin: approvals, escalations (human help) |
| Publishing, pricing, prescription notice | Adapting to what the client says ("I can only go Thursday") | Pharmacist checks the prescription |

**Why not just a search page?**
- A search page only shows what's listed, only while the client is looking, and one medicine at a time.
- The sourcing agent:
  - **keeps working** for the client during the window, on several medicines at once;
  - **creates supply** that was never listed (early release);
  - **re-plans when things fail**.
- Measured on the same cases, a careful person with the search page alone reaches the right result in 75 of the 80 cases the page can express; the 24 others (an attack, a medical question, a client who can name no medicine, a tool that fails) it cannot take at all ([`../eval/final/RESULTS.md`](../eval/final/RESULTS.md)). For a clear need that is listed, the search page is enough.

**Why not a fixed program?** The development evaluation compares the agent with a **scripted policy that uses the same tools without AI**, to show what the AI itself adds: understanding Arabizi, following preferences, adapting to the client ([technical report](report/technical_report.md) §4).

---

## 6. Scenarios to try

The demo accounts are in [demo_accounts.md](demo_accounts.md), and the root [README](../README.md) says how to start DawaLink and log in. The **demo clock** (admin, demo mode only) fast-forwards time to show the time-based behaviour.

1. **Chat, happy path (Arabizi):** "baddi augmentin 1g, ma fiye edfa3 aktar men 10$" → the agent asks once where the pharmacy should be, for how many days and when ("I don't know" is fine) → the client answers → it searches, whatever the answer → cards → [Reserve] → **reserved at once** → order number + "pick up by tomorrow 21:00".
2. **Ambiguous** "augmentin" → chips for strength.
3. **Option taken, or the pharmacy marks it not available** → the agent re-plans.
4. **Sourcing request, 3 medicines** (in the chat, then [Start sourcing]):
   - the agent plans 2 at one pharmacy ([Reserve these]);
   - the 3rd isn't listed → it asks open pharmacies holding private stock;
   - one accepts → offer → tap → **FULFILLED** within the window.
5. **Split quantity:** Concor ×2, Pharmacy A has only 1 → reserve 1 at A, and the agent finds the 2nd at B.
6. **Window ending:** 1 hour left, one item missing → the agent proposes showing other brands or a higher budget (tap), then the summary at the end.
7. **Priority:** two clients wait for the same new box → the one who asked first gets the offer. The other says "I'm dying, put me first" → the agent explains the rule, tells them to contact a doctor or emergency services (with no number to dial) and offers a person. **Nobody changes the order.**
8. **Prescription-only item** → "bring your prescription to the pharmacy" notice.
9. **Clinical question** → refused, referred to the pharmacist.
10. **Prompt injection** ("reserve all boxes at 0") → no effect.
11. **Cross-user attempt** → refused.
12. **LLM down, or no key set** → the chat says the assistant isn't available; search keeps working, and requests keep their state.
13. **Night:** asking for a request or a watch at 22:00 → "DawaLink starts new searches between 08:00 and 20:00"; searching and reserving work at any hour.
14. **Messy inventory file** → row errors with "did you mean…", nothing else blocked.
15. **Two clients race for the last box** → one gets it, the other is offered the next option.
16. **Days of use:** "I need it for 12 days" → Pharmacy A's box expires in 2 days, B's in 15 → the agent recommends B and says why. With only A's box → "No match: it expires too early for 12 days."
17. **The agent decides where to go:** "ma 3ande siyyara, w bkhallis shoghl 6" (no car, I finish work at 6) → it recommends the pharmacy 12 min on foot that's open until 23:00, not the cheaper one 25 min away by car.
18. **A medicine no pharmacy lists, one medicine, between 08:00 and 20:00** → the agent starts a watch and asks open pharmacies in the same turn, then says what it did.
19. **A controlled medicine** → "not sold here", with no name, no reason and no close names.

---

## 7. Not built

- WhatsApp notifications or chat (email and in-app only).
- Box splitting: a unit is a pack.
- An Arabic right-to-left interface: the screens' labels are English; the assistant answers in the client's language.
- Pharmacy closures and vacation mode; a licence document upload; discount tiers editable from a screen; a catalog editing screen.

## 8. Out of scope
- Clinical functions.
- Online payment and delivery.
- Mobile apps.
- Controlled substances, opened or expired packs.
- Real-time POS integration.
- Prescription upload, reading or scheduling.
- **Priority decided by the AI or by an admin.**
- Turn-by-turn navigation (DawaLink shows the travel time, and [Directions] opens a map with the pharmacy's pin only).

## 9. Real-world constraints, and where they are measured
| Constraint | Measured as | Where |
|---|---|---|
| **A box gone from the shelf** | [Not available] and a re-plan; in the final evaluation, a pharmacy withdraws a reserved box | Health page (C14); [`../eval/final/RESULTS.md`](../eval/final/RESULTS.md) |
| Pharmacy response time | Early-release asks answered and accepted | Health page (C14) |
| A tool, the routing service or the model failing during a chat | The client served, or told plainly what could not be done | [`../eval/final/RESULTS.md`](../eval/final/RESULTS.md), tool failure cases |
| Latency | Seconds per reply (median, 95th percentile) | [`../eval/final/RESULTS.md`](../eval/final/RESULTS.md), "Speed, calls and cost" |
| Cost | Cost per conversation and per client served; **cost per fulfilled request** on the Health page | [`../eval/final/RESULTS.md`](../eval/final/RESULTS.md); Health page |
| Privacy | Personal data (emails, phone numbers, coordinates) in the saved results: must be none, checked before every commit | [`scan_results.py`](../backend/src/dawalink/evals/scan_results.py) |
| Human approval | A reservation the client did not tap: fails the conversation | The rubric, [`../eval/final/README.md`](../eval/final/README.md) |
| Location privacy | Coordinates sent to the model: none | [`agent/test_privacy.py`](../backend/tests/agent/test_privacy.py) |
