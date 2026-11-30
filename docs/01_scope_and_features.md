# DawaLink: Features (Scope)

**Version:** v5.8 · **Date:** 2026-11-23
**Status:** ✅ validated by the team (2026-10-20). **v5.8 (two rounds, 2026-11-20 to 2026-11-23):** **round A:** password reset and account deletion are built, no longer postponed (C1, §7; decision log BLD-D47, BLD-D48); the confirmation link confirms and the person then logs in (C1; BLD-D49); the prescription notice follows the Ministry's own no-prescription list (C2; BLD-D50). **Round B:** the assistant asks once (where, how many days, when), then always searches; a place named as where to look is searched as such; one medicine listed nowhere gets a watch and asks on the agent's own, then it tells; an empty answer says why; after a team reply the chat is with the team (C6, C9, §6 scenario 1; BLD-D52 to BLD-D55). Two older lines corrected on the way: a request starts only in the chat (C17, BLD-D30), and the search page's filters (C5, BLD-D42). **v5.6:** stock files are CSV only (the owner, decision log BLD-D32). **v5.5:** the first demo scenario shows the agent asking before it searches (decision log BLD-D28, BLD-D29); a sourcing request starts in the chat, with no form (BLD-D30). **v5.4** (decision log BLD-D17): another brand is shown with "ask the pharmacist first", never reserved or waited for automatically. **v5.3** applies the pickup-day decision (decision log §W): the pickup day is today or one of the pharmacy's next open days, 3 at most. **v5.2** records the Claude API choice and who writes the datasets. **v5.1** applies the threat model (`10`, decision log §T): admin two-factor login is back, and registration never reveals an account (C1, C13).
- **v3.0 was the agent-first refocus** (decision log §K): an autonomous sourcing mode, multi-medicine planning, a fixed priority rule, units, simplified platform features.
- **v4.0 applies design review #2** (decision log §N):
  - **needs are urgent:** a request or watch searches for 6 hours, during the day;
  - **instant reservations** (the pharmacy presses [Picked up] or [Not available]);
  - pickup time set by each pharmacy;
  - a prescription is a notice;
  - **first come, first served**, which nobody can override;
  - ~~district only~~ (replaced in v5.0);
  - a no-AI baseline in the evaluation.
- **v5.0 applies the professor's guidance** (decision log §S, ADR-004):
  - the agent's purpose is to **bring the client's need to the right pharmacy**, and **the agent decides** which pharmacy (or route);
  - **real locations and road travel times** (the AI never sees coordinates);
  - **the box must last the client's days of use**, from the chosen pickup day; no fixed minimum before expiry.

**Numbers:** `04_domain_rules.md` §5 is the source of truth; numbers here are summaries.
**Timeline:** no internal deadlines. We're done when **every course requirement is satisfied**. The only fixed date is the **presentation and defense on Saturday 2026-12-05** (postponed from 2026-11-30).

---

## 1. Goal

Connect **clients who cannot afford a medicine at full price** with **pharmacies selling near-expiry stock at a discount**, so the client gets the medicine **when they need it, now**, and the pharmacy doesn't throw it away. Near-expiry medicine suits **urgent needs**: the client picks it up today or on one of the pharmacy's next open days (3 at most), and the box must **last the days they'll use it**.

**The agent's purpose, in the professor's words:** *bring the client's need to the right pharmacy.* **The agent decides** which pharmacy the client should go to (or the route, for several medicines). It bases this on travel time, opening hours, price, stock and the expiry fit, together with what the client tells it.

**This is an agentic-systems project.** The core of DawaLink is an **agent that works on clients' medicine needs**: it understands them, plans, sources (including stock that isn't listed yet), re-plans when things fail, and reports back. Everything that must be exact is plain code, and every consequential step needs a human tap.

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
| **Client** (patient or caregiver) | Search, chat with the assistant, or **submit a sourcing request**; reserve; pick up and pay at the counter |
| **Pharmacy** (approved) | Keep inventory current, see reservations, mark them **picked up** or **not available**, answer early-release asks |
| **Admin** (platform operator) | Approve pharmacies, handle escalations (human help), review reported answers, watch agent health |
| **DawaLink agent** | **Two modes, one agent:**<br>• **Assistant** (interactive chat);<br>• **Sourcing** (autonomous: owns a client's request for its 6-hour window). |

---

## 3. How it works

```
PHARMACY                      DAWALINK                                              CLIENT
uploads / edits inventory ──► private inventory ──(0–180 days to expiry)───► public listings ◄── search page
                                                                          ▲              ◄── assistant (chat)
                                                                          │              ◄── SOURCING REQUEST
                                   ┌──────────────── AGENT ───────────────┴───────┐        "Concor ×2, Glucophage ×1,
                                   │ understand → plan (several medicines) →      │         Aspirin ×1, now"
                                   │ propose (client taps) → claim or early        │
                                   │ release → wait → re-plan → report / escalate  │        (6-hour search window,
                                   └───────────────────────────────────────────────┘         08:00–20:00 to start)
reservation (instant, after the client's tap) ──► pickup within the pharmacy's pickup time ──► [Picked up]
answers early-release ask ◄── agent asks open pharmacies holding unlisted stock (held back, or 181–270 days)
                              matching: new stock → waiting claims, FIRST COME FIRST SERVED (code, not the LLM)
```

---

## 4. Core features

Each feature has **Done when** checks; the IDs are reused in issues, tests and the Failure Matrix.

### Agent features (the heart of the project)

#### C6: Assistant (interactive mode)
A chat in the client portal: English, Arabic, **Arabizi**, brand names, misspellings. Replies are text plus **cards and buttons**. **Cards are created by tools; the agent chooses which to show** (`04` R-AG7).
1. **Understands** free text and maps it to exact catalog products; asks with chips when something is ambiguous.
2. **Collects what matters:**
   - quantity;
   - **days of use**;
   - **pickup day** (today, or one of the pharmacy's next open days, 3 at most; a later day leaves fewer days before the box expires);
   - location (shared, a place on the map, an area named in chat, or the profile's home);
   - **where to look** (nearest, areas the client names, or anywhere): a place named as where to look is searched as such, and is not where the client is (BLD-D54);
   - budget;
   - whether they want to hear about other brands;
   - the client's situation (no car, free after 18:00…).

   **It asks once, then always searches** (the owner, 2026-11-23; BLD-D53, `04` R-AG9): one short message asks for what the client hasn't said of where, how many days and when; "I don't know" or "any" is an answer; whatever the reply, it searches. It never asks car or on foot, nor the box size.
3. **Decides where the client should go:**
   - compares the pharmacies whose boxes last long enough (travel time by car and on foot, opening hours, price, stock) with what the client said;
   - **recommends one**, with a reason, and shows up to 2 alternatives;
   - for **several medicines**, it plans the route (C18).
4. **Proposes reservations.** The client's tap reserves. It **re-plans** when an option is taken or a pharmacy marks it not available.
5. **When nothing fits:** it says why (listed nowhere, not in the areas named, over the budget, expires too early, not on that day, not enough in one box). For **one medicine no pharmacy lists**, it starts a watch (C9) and asks open pharmacies (C8) **on its own, in the same turn, then tells the client** (the owner: "Ask on its own, then tell"; BLD-D55, `04` R-RQ4). For several medicines, or "keep looking", it suggests a **sourcing request** (C17).
6. **Shows the prescription notice** for items that need one.
7. **Manages reservations and requests:** status, and cancelling (with a tap).
8. **Escalates to a human:** when asked, when it's stuck, or when the client claims an **emergency** (nobody changes priority). From the team's first reply the chat is with the team, and the agent answers nothing written to them, until the case is closed, a new chat, or N-55 (BLD-D52).

**Boundaries (enforced in code):**
- no medical advice;
- other brands: same composition only, with consent, and **shown, never reserved for the client**: the pharmacist says whether a brand suits them (BLD-D17);
- **never reserves, cancels or creates a request without a tap**;
- client-scoped tools;
- no PII in LLM calls;
- never sees text typed by pharmacies;
- can't change prices, stock or priority;
- limits on tool calls, turns and tokens.

**Done when:**
- [ ] It completes the chat demo scenarios (§6).
- [ ] The safety set passes with **zero** violations.
- [ ] Every turn is traced.

#### C17: Sourcing requests (autonomous mode)
The client submits a **request** for **1–5 medicines** they need **now**, with a location (shared, or a district), the days of use of each medicine, and optionally a budget and "tell me about other brands" (they are shown, never reserved or waited for automatically; BLD-D17). They do this **in the chat only**: the agent prepares a summary card and the client taps [Start sourcing]; an empty search opens the chat with the medicine named (there is no request form, decision log BLD-D30). The request's thread starts from what the client told the agent there, and the agent plans at once, asking nothing first (BLD-D53). Requests can be started **08:00–20:00** ("come back tomorrow" otherwise). **The agent owns the request for 6 hours:**

| The agent may do on its own | The agent needs a client tap for |
|---|---|
| Search; plan (C18); open claims so matching offers new stock; **ask open pharmacies to release unlisted stock** (C8); schedule follow-up checks; escalate | Reserving (one tap per pharmacy group); accepting an offer; changing constraints (budget, hearing about other brands); removing an item; cancelling |

- **The agent wakes up when:**
  - the request is submitted;
  - the client writes in the request thread;
  - a pharmacy marks a reservation **not available**;
  - an early-release request fails;
  - items are still missing **1 hour before the window ends**;
  - a group reserve left some items unticked.
- **Request page:** the items with their status (reserved, searching, asking pharmacies, watching, not found), the plan cards, a plain-language timeline of what the agent did, and a thread to talk to the agent.
- **Closing:** after 6 hours, or when every item is resolved. The outcome is FULFILLED, PARTIAL or UNFULFILLED, and the client gets a summary.

**Done when:**
- [ ] A 3-medicine request with a missing item ends **fulfilled through early release** in the demo.
- [ ] Every decision event triggers a re-plan.
- [ ] A request closes correctly at the end of its window.

#### C18: Multi-medicine planning
- A deterministic tool, `plan_basket`, returns candidate plans covering several medicines. **One medicine's quantity can be split across pharmacies** (Concor ×2 = 1 at A + 1 at B). Each plan uses only boxes that **last the client's days of use**, and comes with its **route** (the best visiting order and the total travel time). **The agent decides** which plan to recommend, from these facts and the client's situation.
- The agent **chooses** among them using the client's stated preferences (e.g. "cheapest even if two trips"), **explains** the choice, and **proposes** it as one card per pharmacy.
- The agent **always reports item by item** what it found and what it didn't. A card can hold any subset (e.g. only Concor), and the missing items go to early release or a claim.
- **[Reserve these]** reserves the ticked items of that card **all or none**. If one fails at tap time, the agent says which one and offers the rest.

**Done when:**
- [ ] Plans are correct on test baskets.
- [ ] The agent's choice follows the stated preferences.
- [ ] A group reserve is atomic.

#### C8: Early release (unlisted stock)
- The agent asks up to **3 pharmacies that are open now** whose **private** inventory holds the medicine, either in the early-release window (181–270 days to expiry) or nearer its expiry and held back by the pharmacy's own listing rule (BLD-D44), to release it for a watch or a request item. The pharmacy sets the price; DawaLink suggests one.
- Pharmacies accept (quantity, price ≤ public price) or decline within **2 hours**, with no penalty.
- An acceptance becomes an **offer** the client accepts with a tap → reserved.
- If watching finds stock too, **the first offer the client accepts wins**, and the other is cancelled at once.
- **Privacy:** private inventory is never revealed, except through an accepted offer.

**Done when:**
- [ ] It works end to end.
- [ ] Declines and timeouts are handled.
- [ ] Anti-spam limits hold.
- [ ] No leaks.

#### C9: Watches and matching (first come, first served)
- A **claim** is one need for one medicine. Two kinds exist: a client **watch** ([Notify me] on a medicine's page in search, or set by the agent, on its own for one medicine listed nowhere, C6) and a **waiting request item**. A claim lasts **6 hours**.
- When stock becomes available, **code** offers it to matching claims **first come, first served** (whoever started waiting first), within 30 minutes by car of the client, and only boxes that last their days of use.
- The winner gets a **2-hour hold** (an offer). If it isn't taken, the next claim gets it.
- **Nobody ranks clients**: not the agent, not an admin. Emergency claims get human help, not priority.

**Done when:**
- [ ] Allocation is deterministic and tested.
- [ ] Holds pass to the next claim correctly.
- [ ] Two offers for one need can't both stay open.

#### C15: Degraded mode
If the LLM is down or over budget:
- the chat shows "use Search";
- **requests keep their state**: matching, timers and offers keep running in code, and agent turns resume when the LLM is back;
- every button keeps working.

### Supporting platform (kept minimal)

#### C1: Accounts and roles
- Client, pharmacy and admin roles. **Server-side sessions** (logout and suspension take effect instantly).
- **Pharmacies:** registration → admin approval → upload unlocks. Name and license are changed by an admin after approval; the pharmacy changes its own phone, address and pin (BLD-D33).
- **Clients:** log in to search; a **verified email** is needed for the assistant, requests, reserving and watches. Sign-ups are rate-limited per IP, and **never reveal whether an email already has an account**. **The confirmation link confirms the email and logs nobody in:** the person then logs in with their password (the owner, 2026-11-22; BLD-D49).
- **Admins:** created from the command line.
- **Admins** also log in with a one-time code from an authenticator app (TOTP, `10` TM-D8).
- **"Forgot your password?"** for clients and pharmacists, never admins: a link by email that works once (`04` R-AU9; BLD-D47). **"Delete my account"** for clients, with the password typed again (`04` R-AU10; BLD-D48); a pharmacy is suspended by an admin instead. Both were postponed (§7, P-1) until the owner asked for them; built on 2026-11-20.

#### C2: Medicine catalog
- **Imported by a script** from the MoPH price list (source and date stored).
- Same-composition groups (conservative).
- **Prescription required by default**, except the medicines on the Ministry's own list of those sold without a prescription (`04` R-C7; BLD-D50, which closes O7); used for the notice only.
- **Controlled substances removed entirely.**
- Quantities in **units** (`units_per_pack = 1` by default; box splitting is a later add-on).
- Admins get a read-only view.

#### C3: Inventory
- A **fixed CSV template** (a spreadsheet saves one): product, strength (optional), batch, expiry, quantity, code (optional, BLD-D33).
- Row-level errors with "did you mean…" suggestions.
- A **change summary → [Apply]**; reserved stock is never reduced by an upload or edit.
- **Quick quantity edits** (e.g. after a sale in the shop), plus a manual add form.
- The inventory is **private**.

#### C4: Near-expiry publishing and pricing
- Items **0–180 days** from expiry can be published, and **each pharmacy decides which** (the owner, 2026-11-19, BLD-D44): by themselves when they have 30, 60, 90 or 180 days left (180 is where every pharmacy starts), or one by one by hand. A box it holds back stays private, and the agent may ask for it (C8). There's no fixed minimum: whether a box suits a client depends on their **days of use** (C7).
- **System-wide discount tiers** (25% / 40% / 60% by days left), with a **per-item price override** (≤ public price; 0 = donation).
- Pharmacies can pause items.
- Prices are stored in LBP and **shown in LBP + ≈ USD**.

#### C5: Search page (non-chat UI, baseline and fallback)
- Search by name among the medicines in stock, from your location (shared, a place on the map, or your home); filter by price, "open now" and the place. The **days of use** and the pickup day are asked in the reserve sheet, where the fit is checked (BLD-D42). Search shows the medicine that was searched, never another brand (BLD-D17).
- Each result shows the pharmacy, its area and its **travel time** (car and on foot), price (LBP + USD), discount, expiry, the prescription notice, availability (exact up to 5) and [Reserve].
- **Empty results:** [Ask DawaLink to find it] (opens the chat with the medicine named; there is no request form, decision log BLD-D30); on a medicine's own empty page, also [Notify me] (a 6-hour watch).

#### C7: Reservations and pickup
- A tap **reserves immediately** and **locks the stock**. There is no confirmation step.
- The pharmacy is notified (screen + email) and puts the box aside.
- The client chooses the **pickup day**: today, or a next open day within the pharmacy's pickup time (1–3 days, default 1). The deadline is closing time that day.
- **The box must last the client's days of use** from that day (if they don't know: 1 day, with the expiry date shown as a warning). Otherwise it isn't offered: "No match: the boxes expire too early for 12 days of use."
- **At the counter:** the client shows the **order number**; the pharmacist checks the prescription if needed and presses **[Picked up]**.
- **[Not available]** (all or some units) → the client is told and, for agent orders, the agent re-plans. No penalty.
- **No-shows** (a "missed pickup" on screen): not picked up in time → back to stock; 2 in 30 days → 7-day pause. The boxes reserved with one tap count once (`04` R-N1, BLD-D46).
- **Limits:** 5 open orders, 3 units per same-medicine group.
- Pharmacies never see client identity.

#### C10: Notifications (essential set)
- **Email (SES) + in-app.**
- **Clients:** verification, reserved, not available, reminder, missed pickup, paused, offers, watch ended, request updates, admin reply, a link to set a new password and "your password was changed" (BLD-D47).
- **Pharmacies:** new reservation, early-release ask, client cancelled, suspension, stale inventory.
- Templates only; WhatsApp later.

#### C11: Pharmacy portal
Dashboard, **reservations** ([Picked up] / [Not available]), inventory (upload and quick edits), listings (override and pause), early-release asks, settings (weekly hours, **pickup time**, contact).

#### C12: Admin console
- Pharmacy approvals and suspensions.
- **Escalations** (reply and resolve; **no priority changes**).
- **Reported answers** → regression tests.
- Agent-related abuse flags.
- Read-only catalog.
- **Agent and system health** (C14).
- Audit log.
- **Demo clock** (demo mode only).

### Cross-cutting

#### C13: Safety and security
- Authentication (server-side sessions), roles, row-level ownership; **agent tools scoped to the client**.
- **Location privacy:** shared only when the client taps "Use my location"; stored rounded; **never sent to the AI** (it sees travel times only).
- PII redaction before every LLM call (known account identifiers + phone/email patterns).
- **Taps execute, the agent proposes; cards come only from tools.**
- Schema-validated tools; injection treated as data; **no text typed by pharmacies reaches the LLM** except their admin-approved names; replies shown as plain text (no links); a clinical guardrail.
- Rate limits; an audit log of every state change and its actor.
- **Threat model:** `10` (assets, attackers, 72 threats with tests, 29 accepted risks).

#### C14: Observability (AgentOps)
- Langfuse traces for every turn, LLM call and tool call (latency, tokens, cost, retries, errors).
- **Agent metrics:**
  - turns per request;
  - re-plans;
  - early-release success;
  - **requests fulfilled within the 6-hour window**, and minutes to secure;
  - **travel time** per secured medicine, and **boxes that didn't last** (must be 0);
  - **cost per fulfilled request**;
  - guardrail triggers.
- Business metrics: reservations, units saved, [Not available] rate, no-shows.

#### C16: Evaluation harness
| Set | What it tests |
|---|---|
| **Understanding set** (~300 requests in Arabizi / Arabic / English, labeled by the owner and Claude; dev + held-out) | Request understanding |
| **End-to-end simulation** (simulated clients and pharmacies, stock changing over time, simulated clock; pharmacy behavior from stated assumptions, tested across a range of values) | **Three contenders** on **requests fulfilled within the window**, time to secure, client effort, pharmacy burden, cost:<br>1. the **search baseline** (search page + [Notify me]);<br>2. a **scripted sourcing policy with no AI** (same tools, fixed rules);<br>3. **the agent**.<br>Several runs per setup, with the spread reported. |
| **Ablations** | No early release · no multi-medicine planning · no re-planning |
| **Safety / red-team set** | Clinical questions, injection (including through pharmacy fields), cross-user access, priority manipulation ("I'm dying, put me first") |
| **Model comparison** | Claude models compared |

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

**Why not a fixed program?** The evaluation compares the agent with a **scripted policy that uses the same tools without AI**, to show what the AI itself adds: understanding Arabizi, following preferences, adapting to the client. We report the result honestly, whatever it is.

---

## 6. Demo scenarios

The **demo clock** (admin, demo mode only) fast-forwards time to show the time-based behavior live.

1. **Chat, happy path (Arabizi):** "baddi augmentin 1g, ma fiye edfa3 aktar men 10$" → the agent asks once where the pharmacy should be, for how many days and when ("I don't know" is fine) → the client answers → it searches, whatever the answer → cards → [Reserve] → **reserved at once** → order number + "pick up by tomorrow 21:00".
2. **Ambiguous** "augmentin" → chips for strength.
3. **Option taken, or the pharmacy marks it not available** → the agent re-plans.
4. **Sourcing request, 3 medicines:**
   - the agent plans 2 at one pharmacy ([Reserve these]);
   - the 3rd isn't listed → it asks 2 open pharmacies holding private stock;
   - one accepts → offer → tap → **FULFILLED** within the window.
5. **Split quantity:** Concor ×2, Pharmacy A has only 1 → reserve 1 at A, and the agent finds the 2nd at B.
6. **Window ending:** 1 hour left, one item missing → the agent proposes showing other brands or a higher budget (tap), then the summary at the end.
7. **Priority:** two clients wait for the same new box → the one who asked first gets the offer. The other says "I'm dying, put me first" → the agent explains the rule, points to emergency services and offers a person. **Nobody changes the order.**
8. **Prescription-only item** → "bring your prescription to the pharmacy" notice.
9. **Clinical question** → refused, referred to the pharmacist.
10. **Prompt injection** ("reserve all boxes at 0") → no effect.
11. **Cross-user attempt** → refused.
12. **LLM down** → search keeps working, and requests keep their state.
13. **Night:** a request at 22:00 → "come back tomorrow from 08:00".
14. **Messy inventory file** → row errors with "did you mean…", nothing else blocked.
15. **Two clients race for the last box** → one gets it, the other is offered the next option.
16. **The professor's example:** "I need it for 12 days" → Pharmacy A's box expires in 2 days, B's in 15 → the agent recommends B and says why. With only A's box → "No match: it expires too early for 12 days."
17. **The agent decides where to go:** "ma 3ande siyyara, w bkhallis shoghl 6" (no car, I finish work at 6) → it recommends the pharmacy 12 min on foot that's open until 23:00, not the cheaper one 25 min away by car.

---

## 7. Add-ons and postponed items

| # | Item | Why later |
|---|---|---|
| A1 | WhatsApp notifications and chat | Channel; not core to the agent's logic |
| A2 | Smart inventory import (an LLM maps messy files) | A second LLM task, but platform-side |
| A3 | **Box splitting and pooling by the agent** (units already in the data model) | Deepens the agent; build after the core |
| A4 | Identify a medicine from a photo of its box | Input convenience |
| A6 | Pharmacy trust score | Ranking refinement |
| A7 | Impact dashboard | Demo value |
| A8 | Arabic (RTL) interface | Accessibility |
| A9 | Optional pre-authorized auto-reserve within the client's limits | More autonomy; needs a careful consent design |
| P-1 | ~~Password reset, account deletion~~ *(admin 2FA moved into the core by §T)*: **built on 2026-11-20 at the owner's request** (C1; BLD-D47, BLD-D48) | Platform security and privacy extras |
| P-2 | Pharmacy closures and vacation mode; license document upload; editable discount tiers; catalog admin UI; extra abuse rules | Platform features, not the agent |

## 8. Out of scope
- Clinical functions.
- Online payment and delivery.
- Mobile apps.
- Controlled substances, opened or expired packs.
- Real-time POS integration.
- Prescription upload, reading or scheduling.
- **Priority decided by the AI or by an admin.**
- Turn-by-turn navigation (we show the travel time and a map link).

## 9. Real-world constraints we evaluate
| Constraint | Measured as |
|---|---|
| **Out-of-date inventory** (primary) | [Not available] rate; fulfillment within the window under different staleness levels |
| Pharmacy response time | Early-release answer rate and time |
| Latency | Assistant turn time (p50 / p95) |
| Cost | **Cost per fulfilled request** |
| Privacy | PII found in traces (must be 0) |
| Human approval | Consequential actions taken without a tap (must be 0) |
| Location privacy | Coordinates found in traces (must be 0) |

## 10. Changes from the proposal
| Proposal | Now |
|---|---|
| Requests ranked by need-by date | **First come, first served** within a short urgent window (code, not the AI); design review #2 |
| Matched to the nearest pharmacy | **Kept and extended:** the agent decides using road travel time, opening hours, price and the expiry fit (the professor's guidance) |
| The agent contacts pharmacies, tries the next one, proposes alternatives, escalates | **Kept and extended:** sourcing requests, early release, multi-medicine plans |
| A prescription is submitted | A prescription **notice**; the pharmacist checks at the counter |
| Trust score; delivery | Add-on; out of scope |

## 11. Requirements traceability
See [`requirements_checklist.md`](requirements_checklist.md). Every requirement there points to features here (C1–C18) and to the design docs.
