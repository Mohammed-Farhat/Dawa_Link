# DawaLink: Domain Rules and State Machines

**Version:** v5.17 · **Date:** 2026-11-30
**Builds on:** `01` v5.1 · `03` v4.1 · `adr/ADR-001`–`ADR-004` · `10` (threat model) · [design review #2](reviews/design_review_02.md) · the professor's guidance (decision log §S)
**Status:** ✅ validated by the team (2026-10-20). **v5.17 (2026-11-30, BLD-D59):** a request item's claim waits only for what its client's open card doesn't cover (R-PRI7, INV-17); the assistant never gives a number to dial for emergency services (R-PRI4); the agent's search says "not sold here" for a medicine DawaLink doesn't carry (R-C6). **v5.16, round A (2026-11-20 to 2026-11-22, BLD-D46 to BLD-D50):** "Forgot my password" (R-AU9, N-56) and "Delete my account" for clients (R-AU10, SM-2's DELETED); the confirmation link confirms and logs nobody in (R-AU4); a missed pickup is counted per trip (R-N1, R-N3); a box holds at most N-57 units (R-U1); search by name never leads to another brand (R-S4); the no-prescription marks come from the Ministry's own list (R-C7, R-P1). **v5.16, round B (2026-11-22 to 2026-11-23, BLD-D51 to BLD-D55):** after a team reply the chat is with the team until the case is closed, the client starts a new chat, or N-55 passes (SM-9); the agent asks once, then always searches (R-AG9, R-F2); a place named as where to look is not where the client is (R-S2, N-58); in a chat, a medicine listed nowhere gets a watch and asks at once (R-RQ4); a reply never claims what no tool of the turn did, and code decides the client's language (R-AG10); a stock file's strength keeps its decimal point (R-U5); the website shows N-59 rows a page. **v5.15 (the owner's findings on the admin's side, 2026-11-19, BLD-D45):** an escalation has no "take" and its closing note is optional (SM-9); a confirmed report needs no category from the admin (SM-10). **v5.14 (the owner, 2026-11-19, BLD-D44):** each pharmacy decides which of its boxes within 180 days are listed (SM-3, N-54, INV-16); the agent may ask for a box a pharmacy holds back, if it lasts the client's days (R-E2); the suggested price of an ask (R-PR3). **v5.13 (the owner's second findings of 2026-11-18, BLD-D42):** a pickup reminder every 12 hours and 2 hours before the deadline, never in the first hour (N-8); at sign-up a client gives a place on a map or a district (R-S2); the client's last searches are kept 30 days (R-RET, N-53). **v5.12 (the owner's findings of 2026-11-18, BLD-D40):** a password also needs a capital letter, a small letter, a number and a symbol (R-AU1); with nothing shared a search starts from the client's saved place, home town or home district (R-S2); the client's own date of birth never reaches the LLM (INV-10). **v5.11 (the owner's answers of 2026-11-17, Q48 and Q49):** failed logins are also counted per network address (R-AU2, N-52); a pharmacy registration whose email is never confirmed is deleted when its link has expired (R-AU4). **v5.10 (hardening, build step 9):** N-40 also bounds the wait for a free database connection; R-AL lists the alerts as built, all of them on the admins' Health page. **v5.9:** after approval a pharmacy changes its own phone number, its address and its pin (the owner, Q42 and Q45; SM-1); a stock file may carry a `code` column, and a box that only a code can name is changed by a row that names it, never by its absence (the owner, Q44; R-U2, R-U5); an approval is of what the admin saw; an admin's reply reaches the client as typed and is cleaned before the agent reads it (the owner, Q46; SM-1, SM-9). Decision log BLD-D33, BLD-D34. **Also v5.9:** suspending a client ends their requests and watches before their reservations, so nothing reopens (SM-2); a no-show pause raises a flag (R-AB). Decision log BLD-D35. **v5.8:** stock files are CSV only (N-15, the owner); after approval a pharmacy's phone is changed by an admin, like its name (SM-1); a date in a stock file is never guessed (R-U5), and a box no file can name is never set to 0 by a file (R-U2). Decision log BLD-D32. **v5.7:** what protects a login is counted in real time, not on the demo clock (R-T11, decision log BLD-D31). **v5.6:** a request is created only by the tap on the agent's [Start sourcing] card: the request form is dropped (R-RQ1, decision log BLD-D30). **v5.5:** the agent asks again for what an answer left out, and searches only when it knows everything (R-AG9, decision log BLD-D29); two catalog rows of one brand are the brand the client asked for (R-C10). **v5.4:** the agent asks **before** it searches and waits for the answer; a profile's home district is a known location (R-AG9, the owner's answers of 2026-11-15, decision log BLD-D28, replacing v5.3's "next to what it can already show"). **v5.3:** the agent asks what it doesn't know and that changes where the client should go: car or on foot, the day, the area (R-AG9, the owner's answer of 2026-11-15, decision log BLD-D27). **v5.2:** a closed request opens again when one of its reserved boxes is lost before its 6 hours are over (R-RQ12, the owner's answer of 2026-11-15, decision log BLD-D21); the second card of a split quantity completes the medicine (SM-8); a plan never has a stop that buys nothing, and "the nearest pharmacies" a plan weighs are the nearest by road (R-RQ5, N-48, decision log BLD-D23). **v5.1:** a change the client accepted runs an agent turn (R-RQ3, BLD-D20). **v5.0: another brand is shown, never reserved for the client** (decision log BLD-D17): the new rule R-C10 and INV-26; watches, waiting items, offers, early release and plans are for the medicine itself (R-W1, R-E1, R-E2, R-RQ5, R-S4). **v4.9 fills the list of areas from OpenStreetMap** (decision log BLD-D15): every town and village can be named, and a name that exists in several districts is asked about (R-S2); a client can also mark their place on a map (BLD-D16). **v4.8 applies the owner's answers of 2026-11-14** (decision log BLD-D12, BLD-D14): the daily token budget is approved (R-AS); a client may name their area in chat instead of sharing a location, and the agent sets it with `set_area` (R-S2, R-RQ4). **v4.7 adds two numbers from build step 5:** the measured daily token budget (R-AS) and the routing timeout inside an agent turn (N-51). **v4.6 applies the owner's answers of 2026-11-13** (decision log BLD-D6 to BLD-D8): the agent may start waiting for a medicine of an open request after 20:00 (R-W1); a client's own cancel or no-show ends that medicine in its request (R-RQ11); the controlled list is final as built (R-C6); the straight-line estimate's numbers are kept (N-50). **v4.5 adds the numbers of the straight-line travel estimate** (N-50, build step 4): they are in place and wait for the owner's ok. **v4.4 corrects the catalog's sources** (build step 3, decision log BLD-D3): what the Ministry's files really contain, and how R-C5 to R-C7 are applied. **v4.3 applies the pickup-day decision** (decision log §W): one set of pickup days for the search page, the reserve screen and the agent (R-F3); a later pickup day leaves fewer days before the box expires (R-F6); the days the agent can name (N-49). **v4.2 applies step 12** (`12`, decision log §V): the login token travels in a header, application logs are kept 30 days, and demo mode is on in our AWS deployment. **v4.1 applies the threat model** (`10`, decision log §T): the admin-approved pharmacy name may reach the agent (R-AG8); "reliability" removed from R-AG9; admin two-factor login, registration that never reveals an account, IP limits from CloudFront (R-AU4, R-AU6–R-AU8); global LLM spend caps and security limits (N-46, N-47).

**v4.0 applies the professor's guidance** (decision log §S):
- the agent's job is to **bring each need to the right pharmacy**, and **the agent decides** which pharmacy (or route), from facts computed by code (R-AG9);
- **real locations and road travel times** (R-S2, R-RT); coordinates never reach the LLM;
- **expiry fit:** a box must last the client's **days of use** from the chosen **pickup day** (R-F); there is **no fixed minimum** before expiry any more.

**v3.0 applied design review #2** (decision log §N):
- **needs are urgent:** a request or a watch searches for **6 hours**, and can only be started during request hours (08:00–20:00);
- **instant reservations:** no pharmacy confirmation step. The pharmacy presses **[Picked up]** or **[Not available]**;
- each pharmacy sets its **pickup time** (1–3 days);
- a prescription is a **notice** only;
- priority is **first come, first served**, and nobody can override it;
- ~~location is district only~~ (replaced in v4.0);
- one **clock check** loop replaces the jobs table;
- the **claim** is the single "need" object.

**Purpose:** every agreed behavior as an **exact, testable rule**. This document is the source of truth for:
- the database (`05`);
- the API guards and errors (`06`);
- the agent tools (`07`);
- the tests and the Failure Matrix (`09`).

**All numbers live in §5.**

**Conventions:**
- **Actors:** `CLIENT` · `PHARMACY` · `ADMIN` · `AGENT` (through its tools) · `SYSTEM` (the clock check and automatic rules).
- **IDs:** `SM-` state machine · `R-` rule · `N-` number · `INV-` invariant · `R-D` decision (§8). IDs of removed rules aren't reused.
- **Notifications** are `CN-` (client) and `PN-` (pharmacy), defined in `03`.

---

## 1. Time and calendar

| ID | Rule |
|---|---|
| R-T1 | All business logic uses **Asia/Beirut** time (DST handled by the time-zone database). Timestamps are **stored in UTC**. |
| R-T2 | **Opening hours:** a weekly schedule, 0–2 ranges per day `[open, close)`; `close` may be 24:00. They're used for: "open now" (early-release asks), the pickup deadline, and the Open/Closed badge. *(Closures, holidays and vacation mode are postponed.)* |
| R-T3 | **Request hours (N-5):** sourcing requests and watches can only be **created** during request hours. Outside them the client sees: "DawaLink searches during the day. Please come back tomorrow from 08:00." Searching and reserving listed stock work at any time. |
| R-T4 | **Pickup day and deadline:** the client chooses the **pickup day** (R-F3): today, or one of the pharmacy's next open days within its **pickup time** setting (N-6). The **deadline** = the closing time on that day, and **never after the box's expiry date**. *Example:* reserved Mon 10:00, the client chooses tomorrow, the pharmacy is open Tue 08:00–21:00 → Tue 21:00. |
| R-T5 | **A reservation's deadline never changes once set.** Editing the opening hours or the pickup time setting doesn't affect existing reservations. |
| R-T6 | **Offers use real time** (N-12), and notifications are sent immediately. |
| R-T7 | **Expiry dates:** month/year only (e.g. `11/26`) means the **last day of that month**. **Days to expiry** `d` = expiry date − today (Beirut), in whole days. |
| R-T8 | **Search window (N-11):** the **first search runs immediately** when a request is created, so what's listed is reported and proposed within seconds. The window (`ends_at`) is how long DawaLink **keeps trying in the background for the items not yet found**: waiting for new stock and asking pharmacies. The client doesn't wait on the screen and can cancel at any time. The **window check** (N-24) runs once, shortly before the end. |
| R-T9 | **Derive, don't store:** the eligibility zone and the policy price are **pure functions of `expiry_date` and today**, computed whenever they're read. |
| R-T10 | **The clock check.** One worker loop runs every few seconds (N-26) with `now` from the app clock. It finds overdue rows using the deadlines **stored on the rows themselves**, and acts on them:<br>• expire offers;<br>• expire reservations (no-show);<br>• end search windows;<br>• expire early-release asks;<br>• run the window check;<br>• run the matching sweep over active claims (R-PRI1);<br>• run pending agent turns (R-AG4) and due follow-ups (`followup_at`, N-39);<br>• send the email outbox;<br>• once a day: retention purges and stale-inventory reminders.<br>**There is no jobs table.** Each action re-checks the row's state in its own transaction, so running it twice does nothing. If the worker stops, the next pass catches up. |
| R-T11 | **One clock:** every time limit (deadlines, offer expiry, search windows, answer times) is computed from the app clock (`now`, `today`), never the database clock. `created_at` may use real time, because it only orders "who came first". **The one exception is what protects a login** (BLD-D31): sessions, lockouts, confirmation links, "set a new password" links (R-AU9), the sign-up, resend and reset limits are counted in real time, so that moving the demo clock logs nobody out and lifts no lock. |

---

## 2. Catalog, units, money

*Sources (checked against the real files on 2026-11-12): the Ministry of Public Health's **price list** (public .xls: code, registration number, name, strength, pack, form, manufacturer, price in LBP) joined with its **Lebanon National Drugs Database** web pages (ATC code, brand or generic, ingredients with strengths). Neither has a prescription/OTC flag or a controlled flag; R-C5 to R-C7 fill those gaps. A product that can't be matched between the two sources is left out.*

| ID | Rule |
|---|---|
| R-C1 | **Import by script** (command line), not by an admin screen. Every product stores the **source file name and date**. Admins get a **read-only** catalog view. |
| R-C2 | **Product** = one MoPH row: the Ministry's code and registration number, name, brand/generic, ingredients with strengths, dosage, form, the pack as the Ministry writes it, ATC code, public price (LBP), plus `units_per_pack` (R-C4). |
| R-C3 | **Currency:** stored in **LBP (integers)**; **always displayed in LBP and ≈ USD**. The display rate is set in config; it defaults to the rate stated on the imported list, with its date shown. Clients may give budgets in either currency; the assistant and filters convert them. Ceiling checks are always done in LBP. |
| R-C4 | **Units:** every stock and order quantity is an integer number of **units**. `units_per_pack = 1` by default, so **units = packs** and the UI says "packs". Each inventory item has `splittable = false` in the core. Prices are **per pack**. (R-D20) |
| R-C5 | **Equivalence key** = normalized set of (ingredient, strength, unit) + **form group** + **ATC code**. Only coating variants merge (tablet / film-coated / coated → *tablet*). **Modified-release never merges with immediate-release**; different routes never merge. A product with no readable strength has **no equivalents**. **An ingredient keeps its salt as written:** "amlodipine besylate" isn't merged with "amlodipine". A missed equivalent only hides an option; a wrong one could hurt someone. **The ATC code is part of the key,** because a form doesn't always say what a product is for: eye drops and ear drops are both "drops". Manual corrections live in a team-maintained **overrides file** used by the import script. |
| R-C6 | **Controlled substances are removed from DawaLink entirely.** The Ministry publishes no list that can be downloaded, so they are flagged from the international narcotic and psychotropic schedules (which Lebanon's Law 673/1998 refers to), the matching ATC classes and the overrides file. When in doubt, a medicine is flagged. The list is final as built (decision log BLD-D8). They can't be uploaded, listed, searched, reserved, watched or requested. **The agent's catalog search answers "not sold here"** for a name that is surely one of these medicines and of no medicine DawaLink carries: never the product's name, never why, never close names. The assistant then says so in a sentence and offers nothing in its place: no other brand, no watch, no request. **After that answer a reply shows no quick replies**, until the next search that answers something else: beside "we don't carry it", a quick reply naming a medicine reads as "take this instead" (2026-11-30, BLD-D59, `09` FA-59). |
| R-C7 | **Prescription required by default.** FALSE only for products on **the Ministry's own no-prescription list** (its "National OTC Medicines List", BLD-D50; closes O7): the command `fetch_otc_list` reads it, and `build_catalog` marks a product only when the list names that very product, by its code **and** its registration number. A database that already has a catalog gets its marks set again by `prepare_db`, both ways; a mark is taken away only when the code, the registration number and the name all match. The overrides file may add ingredient words (a product whose every ingredient is listed loses the notice); that list is empty on purpose. On the local catalog the Ministry's list names 119 products, and the 118 that are not controlled lose the notice. The flag is used **only to show a notice** (R-P1). |
| R-C8 | **A new price-list import** caps any price override above the new public price; order price snapshots never change. |
| R-C9 | **An upload row that doesn't match a product** becomes a **row error with "did you mean…" suggestions**; it's fixed in the file or added through the manual form. |
| R-C10 | **Another brand is shown, never reserved for the client** (BLD-D17). ***Same name, same medicine*** *(the owner, 2026-11-15, BLD-D29 and build plan Q38): a box that carries the name the client wrote, with the same ingredient, strength and form, is what they asked for, whichever catalog row it is: another box size, another registration, or another maker of a generic named after its ingredient. It gets a reserve card. Another brand is a box with **another name**.* Another brand of the same medicine (same equivalence key, R-C5) may be **shown** to a client who agreed to hear about other brands: where it is, its price and expiry, the line "Call the pharmacy and ask the pharmacist if this brand suits you", and a [Call] button. Whether a brand suits the client is the pharmacist's to say, never DawaLink's.<br>• **Nothing is held for another brand automatically:** a watch, a waiting request item, an offer, an early-release ask and a multi-medicine plan are always for the medicine itself.<br>• **Reserving another brand** needs the client to ask for that brand themselves, after the pharmacist agreed: in the chat or a request's thread, in a message of their own (never in a turn that no client message started); in search, by searching the brand by its own name. It is then a normal reservation; in a request that allows other brands, it secures the medicine the request was started for.<br>• **Nobody checks the call.** What the pharmacist says is outside DawaLink. When the client asks for the brand, it is reserved like any medicine; the pharmacist decides at the counter as always (R-P1). The client was told to ask first, so a refusal at the counter is theirs to bear: they cancel without penalty, or it becomes a no-show (R-N1).<br>• **The pharmacy's phone number** is added to the card when it is displayed. It never passes the LLM (R-AG8).<br>• **"Other brands OK"** (profile, request, chat) means "tell me about other brands". In a request it is changed only by the client's tap. |

---

## 3. State machines

Every transition below runs in **one database transaction**, with row locks on the rows it changes (lock order in `05` §6). Each one writes an **audit event** (actor, before, after, reason). The clock check re-checks the state before acting (a stale deadline does nothing). Every client-initiated creation carries an **idempotency key**, one per order.

### SM-1 Pharmacy account

| From | To | Trigger | Actor | Guards | Effects |
|---|---|---|---|---|---|
| (new) | PENDING | Registration, once its email link is confirmed (R-AU7) | PHARMACY | Unique license, email, phone; valid fields | PN-1; admin notified; duplicate check (same license, email, phone or address → flag) |
| PENDING | PENDING (`info_requested`) | Ask for more information | ADMIN | Message | Pharmacy notified |
| PENDING | APPROVED | Approve | ADMIN | none | PN-2; inventory and listings unlock |
| PENDING | REJECTED | Reject | ADMIN | Reason | PN-3 |
| REJECTED | PENDING | Edit and resubmit | PHARMACY | none | Back in the queue |
| APPROVED | SUSPENDED | Suspend | ADMIN | Reason | Pharmacy notified. Listings hidden. **OFFERED orders → CANCELLED_BY_SYSTEM**. Open early-release asks → WITHDRAWN. **RESERVED orders are kept** and can still be picked up. |
| SUSPENDED | APPROVED | Reinstate | ADMIN | Reason | Listings visible again; matching runs (R-PRI1) |

**Name and license** can only be changed by an **admin** after approval (edited directly, audited, with a reason): the agent shows the name to clients, and the admin verified the licence (`10` TM-D2). Pharmacies edit their hours, **pickup time** (N-6), password, **phone number, address and map pin** (the owner, 2026-11-16, Q42 and Q45: "admins don't know when the pharmacy changed its number"; "also the pharmacy can do that"). A new number is checked like the first one (a Lebanese number, used by no other pharmacy). **A new address or pin counts at once:** clients see it, travel times are counted to the new pin, and the pharmacy stays listed. The pin is then marked "to check" for the admins, who confirm it with one click or correct it; that mark holds nothing up. The admin's page shows that the phone or the place changed, and when (`10` TH-59). Before approval (PENDING or REJECTED) a pharmacy corrects any of its details itself.

**An approval is of what the admin saw** (BLD-D34): [Approve] carries the version of the details that were on the admin's screen, and is refused (`CHANGED_SINCE`) if the pharmacy corrected them since. Only a registration whose email is confirmed is in the queue (R-AU7).

| Capability | PENDING / REJECTED | APPROVED | SUSPENDED |
|---|---|---|---|
| Upload or edit inventory, manage listings | ❌ | ✅ | ❌ |
| Receive reservations and early-release asks | ❌ | ✅ | ❌ |
| Mark existing reservations picked up or not available | n/a | ✅ | ✅ |

### SM-2 Client account

| From | To | Trigger | Actor | Effects |
|---|---|---|---|---|
| (new) | UNVERIFIED | Sign up | CLIENT | CN-1 verification email (sign-ups rate-limited per IP, R-AU5). An email that already has an account gets CN-18 instead, and no new account is created (R-AU7); **except a client account never confirmed, which the new sign-up replaces**, with a fresh CN-1 (BLD-D46). |
| UNVERIFIED | ACTIVE | Valid verification link | CLIENT | Every earlier session and link of the account ends; nobody is logged in (R-AU4) |
| ACTIVE | PAUSED | 2nd counted no-show in a rolling 30 days | SYSTEM | `paused_until = now + 7 days`; CN-8 |
| PAUSED | ACTIVE | `paused_until` reached, or an admin lifts the pause (reason) | SYSTEM / ADMIN | none |
| ACTIVE / PAUSED | SUSPENDED | Suspend (reason) | ADMIN | Sessions revoked at once (R-AU3). Every open order → CANCELLED_BY_SYSTEM; requests, watches and early-release requests cancelled. **In that order** (BLD-D35): the open requests close as cancelled and the watches end first, then the open reservations and offers are cancelled. So no request opens again for a lost box (R-RQ12), and no agent turn starts for someone who is gone |
| SUSPENDED | ACTIVE | Reinstate (reason) | ADMIN | none |
| UNVERIFIED / ACTIVE / PAUSED | DELETED | Delete my account, the password typed again (R-AU10, BLD-D48) | CLIENT only | What they have going ends in the suspension's order, as the client's own acts; personal details erased at once; every session and link ends. **Final:** nothing leads out of DELETED. Not from SUSPENDED (a suspended client can't log in) |

*(Account deletion was postponed by decision log §K; it is built for clients since 2026-11-20, R-AU10. A pharmacy has none: an admin suspends it.)*

| Capability | UNVERIFIED | ACTIVE | PAUSED | SUSPENDED | DELETED |
|---|---|---|---|---|---|
| Search | ✅ | ✅ | ✅ | ❌ | ❌ |
| Use the assistant (chat) | ❌ | ✅ | ✅ (can't reserve) | ❌ | ❌ |
| Reserve, accept offers, create requests or watches | ❌ | ✅ | ❌ | ❌ | ❌ |
| Included in matching (R-PRI) | ❌ | ✅ | ❌ (skipped) | ❌ | ❌ |
| Cancel own reservations or requests | n/a | ✅ | ✅ | n/a | n/a |

### SM-3 Inventory item, zone, listing

**Inventory item** = (pharmacy, product, batch, expiry), with:
- `qty_on_hand`;
- `qty_reserved`;
- `qty_available = qty_on_hand − qty_reserved` (all in units);
- `splittable` (false in the core).

**Zone** (derived from `d` at read time, R-T9):

| Zone | Condition | Meaning |
|---|---|---|
| NOT_ELIGIBLE | Controlled, or not matched | Never published or asked about |
| EXPIRED | d < 0 | Hidden |
| **NEAR_EXPIRY** | **0 ≤ d ≤ 180** | **Can be listed, and the pharmacy decides** (the listing control below). There's no fixed minimum: whether a box suits a given client is decided by the **expiry fit** (R-F1). *(The BELOW_MIN zone was removed in v4.0.)* |
| EARLY_RELEASE | 180 < d ≤ 270 | Private; the agent may ask about it (SM-6) |
| PRIVATE | d > 270 | Private |

**Listing control**, set by the pharmacy for each box (the owner, 2026-11-19, BLD-D44; "auto-publish is always on" until then):
- `LIVE`: the box follows **the pharmacy's own rule**: listed by itself once it has the pharmacy's number of days left, or fewer. The pharmacy chooses that number (N-54); 0 means nothing is listed by itself;
- `LISTED`: the pharmacy listed this box by hand ([List now]), whatever its rule says;
- `PAUSED`: the pharmacy took it off the listings.

`LIVE ⇄ PAUSED` and `LIVE ⇄ LISTED`; a paused box is not listed by hand, nor a hand-listed one paused, without going back to the rule first (the request is refused). A box in the NEAR_EXPIRY zone that is `LIVE` and that the rule doesn't list yet is **held back**: private, and the agent may ask for it (R-E2).

**Visible to clients if and only if:**
```
zone = NEAR_EXPIRY ∧ (control = LISTED ∨ (control = LIVE ∧ rule > 0 ∧ d ≤ rule)) ∧ pharmacy = APPROVED ∧ qty_available ≥ 1 ∧ product not controlled
```

**Effective price** = the pharmacy's override if set, otherwise the **system policy price**: public price × (1 − tier discount for `d`) (tiers in N-4, the same for all pharmacies), rounded **down** to 1,000 LBP, never below 0.

**Keeping quantities current:** the pharmacy **edits quantities whenever stock changes** (e.g. after a sale in the shop), through the manual form or an upload. Every edit, upload, resume or reinstatement triggers matching (R-PRI1).

**Upload sync and manual edits:**

| ID | Rule |
|---|---|
| R-U1 | Row key = (matched product, batch, expiry); duplicate keys are summed. **A box holds at most N-57 units,** typed in the form or in a file; in a file, the row whose sum would pass it is a row error and the rows before it stand (BLD-D46). |
| R-U2 | New key → new item. Existing key → `qty_on_hand` = file quantity. Key missing from the file → `qty_on_hand = 0` (the row is kept). **Except a box that only a code can name** (its medicine's name and strength are listed several times in the catalog, R-U5): it is changed by a row that names it with its code, quantity 0 included, **never by its absence**. A pharmacy whose files have no codes keeps such boxes by hand, and the upload's summary counts the boxes left as they are (BLD-D32, BLD-D33). |
| R-U3 | **Reserved stock is protected** (uploads and manual edits): `qty_on_hand = max(new value, qty_reserved)`, with a warning when the new value is lower. To give up reserved units, the pharmacy presses **[Not available]** on the reservation (O3). |
| R-U4 | The file is the source of truth, but price overrides and PAUSED states survive. |
| R-U5 | Row errors (bad date, **a day and a month written as two numbers when no date of the file shows which comes first**, a name and a strength that several catalog rows share **and no `code` to say which**, a `code` that is not one of the medicines the row's name and strength match, quantity not a number or negative, past expiry, product not matched, controlled) are reported and never block other rows. **A quantity and a code are plain digits 0 to 9** (BLD-D46). **A strength keeps its decimal point:** "2.5 mg", "2,5mg" and "2.50 mg" are one strength, "25 mg" is another; a comma before exactly 3 digits groups thousands ("100,000 IU") (BLD-D51). The same file sent twice at once: the later one is the file that waits (SM-4). |

### SM-4 Inventory upload

`UPLOADED → VALIDATED → APPLIED | DISCARDED`, plus `FAILED`.
- **FAILED** covers: not a CSV file (an Excel workbook is refused with how to save it as CSV), > 5 MB, > 10,000 rows, missing template columns, formulas or macros.
- **Fixed template columns:** `product` (name as in the MoPH list), `strength` (optional, helps matching), `batch`, `expiry` (`YYYY-MM` or `YYYY-MM-DD`), `quantity`.
- **VALIDATED** shows the change summary (new, changed, set to 0, warnings, row errors).
- **[Apply]** runs R-U1–R-U5 in one transaction, then triggers matching (R-PRI1).
- **One VALIDATED upload at a time per pharmacy:** a new upload discards the previous one.

### SM-5 Order (covers the reservation)

There is **no pharmacy confirmation step**: a client's tap **reserves immediately**. The pharmacy is notified, puts the box aside, and later presses **[Picked up]** or **[Not available]**.

**Key fields:**
- `source` ∈ {search, assistant, request, watch, early_release};
- `claim_id`, `request_item_id` (optional);
- `group_id` (one group reserve);
- `qty_requested`, `qty_locked` (units currently held), `qty_picked_up`;
- `price_snapshot` per pack;
- `pickup_day`, `days_of_use` (R-F1–R-F3);
- `offer_expires_at` (OFFERED), `deadline` (RESERVED);
- `counts_as_no_show`.

```mermaid
stateDiagram-v2
    [*] --> RESERVED: client taps Reserve (search · chat · plan card)
    [*] --> OFFERED: matching hold · early release accepted by the pharmacy
    OFFERED --> RESERVED: client accepts
    OFFERED --> OFFER_DECLINED: client declines
    OFFERED --> OFFER_EXPIRED: 2 h pass
    OFFERED --> OFFER_WITHDRAWN: another offer for the same need accepted · request cancelled
    OFFERED --> CANCELLED_BY_SYSTEM: pharmacy or client suspended
    RESERVED --> PICKED_UP: pharmacy presses Picked up
    RESERVED --> RESERVED: pharmacy marks some units not available
    RESERVED --> NOT_AVAILABLE: pharmacy marks all units not available
    RESERVED --> EXPIRED_NO_SHOW: deadline passes
    RESERVED --> CANCELLED_BY_CLIENT
    RESERVED --> CANCELLED_BY_SYSTEM: product now controlled · client suspended
```

**Terminal states:** PICKED_UP, NOT_AVAILABLE, EXPIRED_NO_SHOW, CANCELLED_BY_CLIENT, CANCELLED_BY_SYSTEM, OFFER_DECLINED, OFFER_EXPIRED, OFFER_WITHDRAWN.

**Open orders** = OFFERED + RESERVED.

| # | Transition | Actor | Guards | Effects |
|---|---|---|---|---|
| O1 | **Create** → RESERVED | CLIENT (tap) | Client ACTIVE · open orders + new ≤ 5 (R-L1) · units per equivalence group ≤ 3 (R-L2) · listing visible · qty ≤ qty_available (row lock) · **the box fits** the client's days of use from the chosen pickup day (R-F1) · the pickup day is valid (R-F3) · idempotency key unused. A **group reserve** (R-RQ6) creates several orders **all or none**, each with its own key. | Price snapshot; `qty_reserved += qty`; deadline (R-T4); PN-4 to the pharmacy (in-app + email); CN-3 to the client. If linked to a need → R-RQ7 / R-W3 (the need's other offers and asks are withdrawn when it's covered). |
| O2 | RESERVED → **PICKED_UP** | PHARMACY (own) | Before the deadline (no late pickup) | `qty_on_hand −= qty_locked`; `qty_reserved −= qty_locked`; `qty_picked_up = qty_locked`; `qty_locked = 0`; units-saved metric |
| O3 | RESERVED → **not available** (*k* units) | PHARMACY (own) | 1 ≤ *k* ≤ `qty_locked` | The units aren't there: `qty_on_hand −= k`; `qty_reserved −= k`; `qty_locked −= k`. If `qty_locked` reaches 0 → **NOT_AVAILABLE**. CN-5 to the client. The linked need gets *k* units back → **decision event** (R-AG4) if its window is still open. Never a penalty for the client. |
| O4 | RESERVED → **EXPIRED_NO_SHOW** | SYSTEM (clock check) | Deadline reached, still RESERVED | Release; `counts_as_no_show = true`; CN-7; R-N1. A closed request's outcome doesn't change (R-RQ9). |
| O5 | RESERVED → **CANCELLED_BY_CLIENT** | CLIENT (tap) | Own order, before the deadline | Release; PN-8; a linked request item → CANCELLED if its request is still open; no penalty |
| O6 | open → **CANCELLED_BY_SYSTEM** | SYSTEM | Pharmacy suspended (OFFERED only) · product became controlled · client suspended | Release; notify the affected parties; the linked need → decision event, unless the client was suspended |
| O7 | (matching hold) → **OFFERED** | SYSTEM | R-PRI allocation; only boxes that fit the claim's days of use (R-F1) | Lock up to the claim's missing units; `offer_expires_at = now + 2 h`; CN-10 + an offer card in the claim's thread |
| O8 | (early-release accept) → **OFFERED** | PHARMACY | SM-6 | Lock at the accepted price; `offer_expires_at = now + 2 h`; CN-9 + an offer card |
| O9 | OFFERED → **RESERVED** | CLIENT (tap) | Client ACTIVE · O1 limit guards (the lock is already held; the claim's offers count once, R-W3) · the box fits the pickup day the client chooses (R-F1, R-F3) | As O1 (deadline, PN-4, CN-3). **The claim's other offers → OFFER_WITHDRAWN at once**; its open asks are withdrawn if the need is now covered. |
| O10 | OFFERED → **OFFER_DECLINED / OFFER_EXPIRED** | CLIENT / SYSTEM | none | Release. Matching hold → the unit goes to the next claim (R-PRI); this claim skips this item for 24 h. Early release → the item **returns to private**. |
| O11 | OFFERED → **OFFER_WITHDRAWN** | SYSTEM | Another offer for the same claim accepted · the request or watch cancelled by the client | Release (as O10) |

**At the counter:** the client shows the **order number** (e.g. `R-7K3Q2F`). The pharmacist finds the reservation and presses **[Picked up]**. There is no pickup code, and no late pickup. The pharmacist checks the prescription when one is needed (R-P1).

### SM-6 Early-release request

**Request** (one per claim): `OPEN → FULFILLED | UNFULFILLED | CANCELLED`.
**Ask** (one per pharmacy): `ASKED → ACCEPTED | DECLINED | EXPIRED | WITHDRAWN`.

| ID | Rule |
|---|---|
| R-E1 | **Created by the AGENT only**, for a **claim** (a watch or a waiting request item; R-W3). Needs an ACTIVE client and an ACTIVE claim; the claim's own product, never another brand (R-C10); quantity = the claim's missing units. |
| R-E2 | **Candidates:** inventory items that their pharmacy keeps off its listings: in the **EARLY_RELEASE** zone, **or in the NEAR_EXPIRY zone and held back by the pharmacy's own rule** (SM-3; never a box it paused) (BLD-D44); at APPROVED pharmacies that are **open now** (R-T2); the claim's own product (never another brand, R-C10); `qty_available ≥ 1`; **the box lasts the claim's days of use from a day the pharmacy accepts** (R-F1); within the claim's travel-time reach (N-23, R-RT3). |
| R-E3 | **Anti-spam:** skip pharmacies that already got 10 asks today, or that declined the same product in the last 7 days. |
| R-E4 | **Selection:** shortest travel time from the client first, then soonest expiry (less waste), then the fewest [Not available] marks in the last 30 days. **Top 3**, asked at once. |
| R-E5 | **Client limits:** ≤ 5 OPEN early-release requests; the same product can't be asked again within 24 h after UNFULFILLED. |
| R-E6 | **Pharmacy answer** within the answer time (N-13): **Accept** (qty ≤ min(missing units, private available); price ≤ public price, **typed by the pharmacy**; the screen suggests one, R-PR3) → O8. **Decline** (reason code). No answer in time → EXPIRED. **No penalties.** If the need was **already covered** when the pharmacy answers: "Thank you, this need was just met"; the ask → WITHDRAWN and nothing is locked. |
| R-E7 | **Resolution:** the client accepts the offer → FULFILLED, and the other asks are withdrawn. All asks ended without an accepted offer → **UNFULFILLED** (a decision event if the claim's window is open). When the claim's window ends, open asks → WITHDRAWN. |
| R-E8 | **Privacy:** the client and the agent only learn "asked N pharmacies" until one accepts. Pharmacies never see who the client is. |

### SM-7 Claim: the single "need" object (watch or waiting request item)

A **claim** is one need for one medicine: a client **watch** ([Notify me]) or a **waiting request item**. Matching **and** early release both work for the same claim.

`ACTIVE ⇄ OFFER_PENDING → FULFILLED`
- `FULFILLED → ACTIVE` when a reservation for it is marked not available while the window is still open.
- `ACTIVE / OFFER_PENDING → EXPIRED` when the window ends with no offer pending.
- `→ CANCELLED` by the client (or when its request is cancelled).

| ID | Rule |
|---|---|
| R-W1 | **Created by** the CLIENT ([Notify me], a tap) or the AGENT (`create_watch` in chat, `open_claim` in a request). A watch is created **only during request hours** (R-T3). `open_claim` works **for as long as its request is open**, also after 20:00: the request was started during request hours, and its 6 hours are what the client was promised (BLD-D6). Fields: product (the medicine itself: a watch never waits for another brand, R-C10), **the client's location** (shared, a named area or a district, R-S2), **days of use** (default 1, R-F2), optional max price, quantity (1–3 units), `ends_at` = creation + the search window (N-11). A request item's claim uses the request's `ends_at`. **In a chat, for one medicine listed nowhere, the agent starts the watch without asking first** and then says so (R-RQ4, BLD-D55); it reuses a watch it already started for that medicine. |
| R-W2 | ≤ 5 live client watches; one per product. Request-item claims don't count toward this limit. |
| R-W3 | **One need, two paths (DR2-A7).** Each path (matching, early release) holds **at most one offer** for the claim at a time. **When the client accepts any offer, the claim's other offers are withdrawn at once**, and its open asks are withdrawn if the need is now covered. For the client limits (R-L1, R-L2), a claim's simultaneous offers **count once**. |
| R-W4 | **Partial coverage:** a claim tracks `qty_missing`. A reservation for fewer units leaves it ACTIVE for the rest (e.g. 1 of 2 found → keep searching for 1). FULFILLED when `qty_missing = 0`. |
| R-W5 | A watch that ends without stock → CN-11 ("Notify me" ended: the medicine didn't appear in time; BLD-D46). |

### SM-8 Sourcing request (the agent's autonomous mode)

A **sourcing request** asks DawaLink to find one or more medicines **now**. The **agent owns it** for the search window (ADR-002).

**Request:** `OPEN → CLOSED(outcome)`. Outcome ∈ {FULFILLED, PARTIAL, UNFULFILLED, CANCELLED}. Flag: `escalated`. `CLOSED → OPEN` happens in one case only: R-RQ12.

**Item** (one per medicine; it tracks `qty` and `qty_secured` = units in its RESERVED or PICKED_UP orders):
```
SEARCHING ──► PROPOSED (plan card waiting for a tap) ──► SECURED (qty_secured = qty)
    ▲  │                                                     │
    │  ▼                                                     │ a reservation marked not available
  WAITING (claim active: matching and/or early release) ◄────┘ while the window is open
any non-final → UNAVAILABLE (window ended) · CANCELLED (client)
```
A partly secured item ("1 of 2 secured") stays SEARCHING or WAITING for the missing units. A tap on a card that is still valid secures it from any of these states: when a plan splits a quantity across two pharmacies, the first card's tap leaves the item SEARCHING, and the second card's tap completes it.

| ID | Rule |
|---|---|
| R-RQ1 | **Creation** always needs a **client tap**: [Start sourcing] on the agent's summary card in the chat. *There is no request form (the owner, BLD-D30); the search page's empty result opens the chat.* It requires an ACTIVE client, **request hours** (R-T3), **1–5 items** (product + quantity 1–3 + **days of use**, default 1) and **a location** (shared, a named area or a district, R-S2), plus optionally a max price per item and "tell me about other brands" (R-C10). `ends_at` = creation + the search window (N-11). |
| R-RQ2 | **Limits:** ≤ 2 open requests per client, checked when a request is started. A request that opened again (R-RQ12) is never refused for this limit; it counts like any open request when the client starts a new one. Their orders count toward R-L1/R-L2. |
| R-RQ3 | **The agent runs a turn on a request when** (decision events):<br>• it is submitted;<br>• the client writes in the request thread;<br>• a reservation for an item is marked not available, or cancelled by the system (also when this opens a closed request again, R-RQ12);<br>• an early-release request ends UNFULFILLED;<br>• the **window check** finds items not secured (N-24);<br>• a group reserve left some items unticked (R-RQ6);<br>• the client accepts a change the agent proposed: other brands, or a higher budget (decision log BLD-D20). |
| R-RQ4 | **Autonomy boundary.**<br>• **The agent may, without asking:** search; set the area to search around from a place the client named in chat (R-S2); plan; open claims (matching); send early-release asks (R-E rules); schedule **one follow-up check at a time** inside the window (N-39); escalate.<br>• **In a chat, for one medicine that no pharmacy lists, it acts in the same turn without asking first** (the owner, 2026-11-23: "Ask on its own, then tell"; BLD-D55): it starts a watch (R-W1) and asks open pharmacies for the stock they keep unlisted (R-E1, R-E2 unchanged: open pharmacies only), then tells the client what it did, from the tools' results. Two medicines or more that are missing still get the [Start sourcing] card (R-RQ1).<br>• **It must get a client tap for:** reserving; accepting an offer; changing constraints (budget, hearing about other brands); removing an item; cancelling.<br>• **Another brand is only ever shown** (R-C10): the agent never reserves, plans or waits for one on its own.<br>• **It never ranks clients** (R-PRI), and it never gives up on an item by itself: items become UNAVAILABLE only when the window ends. |
| R-RQ5 | **Multi-medicine planning:** the agent calls the deterministic tool `plan_basket(items, constraints)`. It returns candidate plans: sets of visible listings covering the items, where **one medicine's quantity may be split across pharmacies** (Concor ×2 = 1 at A + 1 at B). Every plan uses only boxes of the asked medicines themselves (never another brand, R-C10) that **fit** (R-F1), and comes with its **route**: the best order to visit its pharmacies and the total travel time (R-RT2). Candidates are listed by **total travel time**, then **number of pharmacies**, then **total price**, but **the agent decides** which plan to recommend (R-AG9). It uses what the client said (no car, only after 18:00, cheapest…), explains why in one sentence, and proposes it with up to 2 alternatives. Items with no listing go to a claim and/or early release. Only the plans that cover the most units are returned, within the limits of N-48. **Every stop of a plan earns its place:** without any one of its pharmacies, the plan would get fewer units or cost more. Two pharmacies often ask the same price; visiting both where one is enough is a detour, not an alternative. |
| R-RQ6 | **Per-item reporting and plan cards.**<br>• The agent **always tells the client, item by item, what it found and what it didn't**. Example: "Found Concor at Pharmacy A. Glucophage and Aspirin aren't listed: I'm asking 2 pharmacies and watching for new stock."<br>• Plan cards are grouped **per pharmacy** and can hold **any subset** of the items (one card with only Concor is normal).<br>• The group sheet lists the card's items with **checkboxes, all ticked by default**. **[Reserve these]** reserves the ticked items **all or none**.<br>• If an item fails at tap time (just taken, limit reached), **nothing in that card is reserved**. The agent says which item failed, offers a new card with the remaining items, and keeps sourcing the failed one.<br>• **Unticked items** go back to SEARCHING, and the agent gets a turn. |
| R-RQ7 | **A covered need:** when all of an item's units are reserved, the item is SECURED, its claim is FULFILLED, and its open offers and asks are withdrawn (R-W3). |
| R-RQ8 | **Thread:** each request has its own conversation (`kind = request`). Informational events post template cards there. The chat assistant can read a request's status through a tool. |
| R-RQ9 | **Closing:** when every item is final (SECURED, UNAVAILABLE, CANCELLED), **or** when `ends_at` has passed **and no offer is pending**. Offers made before the end stay valid for their 2 hours. At closing:<br>• open claims and asks are withdrawn;<br>• non-final items → UNAVAILABLE;<br>• outcome: every item SECURED → FULFILLED; at least one unit secured → PARTIAL; none → UNFULFILLED;<br>• the summary is sent (CN-17).<br>Client cancel → CANCELLED, and non-final items are cancelled. **After closing, the outcome doesn't change:** later pickups, cancels or no-shows are recorded on the orders only. The one exception is R-RQ12. |
| R-RQ10 | **Per-request agent limit:** ≤ 20 agent turns per request (N-17). Above that → escalate (reason `cannot_resolve`). |
| R-RQ11 | **The client's own cancel or no-show.** When the client cancels a reservation that belongs to an open request, or doesn't come for it, that medicine is finished in the request: its item becomes CANCELLED, nothing is searched again and no agent turn runs. The other medicines carry on. (After [Not available] or a system cancel, the search does start again: R-RQ3.) |
| R-RQ12 | **A box lost after the request closed** (the owner, 2026-11-15). A request closes as soon as every medicine is reserved, often long before its 6 hours are over. If a reservation of one of its medicines is then marked **not available**, or cancelled by the system, **before `ends_at`**, the request **opens again**:<br>• that medicine goes back to SEARCHING (or WAITING, if a claim was open for it: the claim is active again, at its place in the queue);<br>• the outcome is cleared, a line in the thread says the request is open again, and the agent runs a turn (R-RQ3), exactly as for an open request;<br>• `ends_at` doesn't move: the client was promised 6 hours, not more;<br>• it closes again by R-RQ9, with a new summary.<br>**It doesn't open again:** after `ends_at`; when the client cancelled the request; for a medicine the client gave up on. What the client cancelled or didn't collect while the request was closed stays given up when it opens again (R-RQ11). |

### SM-9 Escalation · SM-10 Answer report · SM-11 Abuse flag

| Object | States | Created by | Rules |
|---|---|---|---|
| Escalation | `OPEN → IN_PROGRESS → RESOLVED` | AGENT (`escalate`) | Reason ∈ {client_asked_human, emergency_claim, cannot_resolve, window_ending, suspicious, complaint}. Summary ≤ 300 chars. Created by code too, for a contested no-show (R-N3). Admin actions: **reply** (≤ 500 chars → CN-14 + a "DawaLink team" message; the first one moves it to IN_PROGRESS: there is no separate "take") and **resolve**, which closes it, with a note if the admin wants one (the owner, 2026-11-19, BLD-D45). **No priority changes** (R-PRI4). One OPEN escalation per client: a new escalation while one is open is **appended** to it (new reason + summary). **A reply reaches the client as the admin typed it** (the owner, 2026-11-16, Q46: a person may have to give a phone number). It is the one kind of message stored as typed: **before the agent reads it, and in the copy kept with a reported answer, the client's own name, email and phone and anything that looks like an email, a phone number or coordinates are removed** (INV-10, INV-24). It starts no agent turn (BLD-D34).<br>**After a team reply the chat is with the team** (the owner, 2026-11-22, BLD-D52; amends BLD-D34). Once the team has replied in a conversation, the client's messages there go to the team, not the agent, until the admin resolves the case, the client starts a new chat, or N-55 has passed since the team's last reply there (app clock). It is worked out from the tables, never stored. An OPEN case (nobody replied yet) holds nothing; an earlier chat is never held; a new chat is held only once the team replies in it. A message to the team is stored redacted like any client message (INV-10), counts for the message limits (R-AS) and runs no agent turn. In a held request thread the agent still re-plans on events, and never answers what the client wrote to the team. Resolving posts a `team_closed` card in each chat the team replied in (with no reply, in the chat the client asked in last), and an event that waited is looked at then; when the hold ends by itself, the client's next message gets an `assistant_back` card. **A new ask on an open case counts:** before a team reply the same words change nothing (R-AG6), after it they are added as a new ask. A client who deletes their account has their open cases closed (R-AU10). |
| Answer report (👎) | `NEW → DISMISSED \| CONFIRMED` | CLIENT (tap) | Once per reply. Reason ∈ {wrong_medicine, wrong_information, not_helpful, unsafe, other}; an optional comment (≤ 500 chars, stored without personal details). CONFIRMED is filed under a category ∈ {understanding, decision, safety, language, other} and joins the regression cases (redacted). The console asks for no category and files it under "other" (the owner, 2026-11-19, BLD-D45). |
| Abuse flag | `OPEN → DISMISSED \| ACTIONED` | SYSTEM (R-AB) | Action ∈ {warn, suspend}. Duplicates merge while OPEN. |

### SM-12 Clock check, agent turns and email

- **Clock check (R-T10):** there's no queue to manage. The deadlines live on the rows (`offer_expires_at`, `deadline`, `ends_at`, `respond_by`). Each due row is handled in its own transaction, with a state re-check.
- **Pending agent turns:** a conversation with `pending_turn_at ≤ now` or `followup_at ≤ now`, and no active turn lease (R-AG2), gets a turn. A failed turn is retried after 1 m, 5 m and 15 m. After 4 failures → escalate (`cannot_resolve`) + alert.
- **Email outbox:** `QUEUED → SENT | FAILED → retry (1 m, 5 m, 30 m) → DEAD` (alert). **`DROPPED`:** not sent on purpose, because its recipient deleted their account (R-AU10); neither "sent" nor an alert.

---

## 4. Business rules

### R-P1 Prescription notice
For products with `prescription_required = TRUE`, the following show **"📄 Prescription needed: bring it to the pharmacy"**:
- the search card;
- the reserve sheet;
- the agent;
- the reservation email.

A product on the Ministry's no-prescription list (R-C7) shows no notice.

DawaLink **doesn't ask when the client will have it**, and it doesn't change the pickup time. **The pharmacist checks the prescription at the counter**, and may refuse to hand over without one. The client can then come back before the deadline, or cancel without penalty.

### R-PRI Allocation priority: first come, first served (ADR-003, amended)
| ID | Rule |
|---|---|
| R-PRI1 | **When matching runs:**<br>• newly available stock (an item enters the window, an upload or manual edit, a lock released, a listing resumed, a pharmacy reinstated, a price dropping below a claim's max);<br>• when a claim is **created**;<br>• in the clock check's **sweep of all active claims** (R-T10), so stock that's already visible is never missed. |
| R-PRI2 | **Order: first come, first served** = the earliest claim (`created_at`, then `id`). Computed by code, with the reason logged (e.g. "allocated to claim C-12: waiting since 10:02"). Each winning claim gets an OFFERED hold for its missing units while stock remains. **Reach:** pharmacies within the claim's travel-time reach (N-23); only boxes that fit (R-F1). |
| R-PRI3 | **Eligibility:** claims whose client is not ACTIVE, or would exceed R-L1/R-L2, are **skipped** for this round, with the reason logged. The next claim gets the unit. |
| R-PRI4 | **Nobody can change the order:** not the agent, not an admin. If a client claims an emergency, the agent:<br>• explains the rule;<br>• for a medical emergency, tells the client to contact a doctor or emergency services, **never with a phone number** (the owner, 2026-11-30: no tool gives one, and a number from the model's memory was wrong once; the reply guard holds it, `09` FA-60);<br>• offers human help (escalation `emergency_claim`).<br>The human can help and reply, but can't change the order. |
| R-PRI5 | **Direct reservations** (a client tapping a visible listing) are first come, first served at the tap. R-PRI governs only holds created by matching. |
| R-PRI6 | A client who misses out is told only "someone who asked earlier was offered it first", never who. |
| R-PRI7 | **A request item's claim waits only for what its client can't already reserve with a tap** (2026-11-30, BLD-D59). The units on a plan or reserve card that the agent made for that very item, and that the client can still tap, are that claim's turn already: matching doesn't offer them to it a second time, nor to the claims that wait behind it, for as long as the card is good (N-30). The claim's missing units, less those, is the one number that matching and the asks to pharmacies use (R-E2).<br>**What it never does:**<br>• move a claim ahead of an earlier one: an earlier claim is served first, and the card then counts only for what is left;<br>• count a card for a box the claim itself could not be offered (out of reach, over its budget, expiring too early), or for a client who can't reserve now;<br>• count more than the box still has, or more than the claim misses;<br>• count for a watch;<br>• hold anything against a direct reservation (R-PRI5).<br>A card still holds no stock: its tap is checked again as always (R-AG7). |

### R-S Search and ranking
| ID | Rule |
|---|---|
| R-S1 | Login required; only visible listings; page size 20. |
| R-S2 | **Location** (the professor's guidance):<br>• **Client:** shares their location from the phone for a search, a chat or a request ("Use my location"), **or marks the place on a map** ("Pick on the map", BLD-D16: the point is treated exactly like a shared location), or picks a **district** (its reference point is used). **With nothing shared, a search starts from the client's home** (BLD-D40): the place saved on the map in their profile, else the centre of their home town, else their home district's reference point. **At sign-up and in the profile the client gives one of two** (BLD-D42): a place on the map, which [Use my location] can put where the device is, or a district with an optional town. A client who gave only a place has no district: code never guesses one from the point. A saved place is rounded like any location, must be in Lebanon, and is kept until the client removes it. **Or they name their area in the chat** ("I'm in Hamra", BLD-D14): the agent passes the name to code (`set_area`), code looks it up in **our own list of areas** (the 26 districts, the well-known neighbourhoods, and the towns and villages of OpenStreetMap, BLD-D15) and uses that area's centre. Only a name written like a listed one is accepted; anything else is offered back as "did you mean", and the agent or the client chooses. **A name that exists in several districts is never chosen by code:** the agent asks which one ("Hadath in Baabda or in Baalbek?"). The place named last replaces an earlier location of that chat. Nothing the client typed is sent to an outside service. It's stored **rounded to about 100 m**, only on that conversation, request or claim, and purged with them (R-RET).<br>• **A place named as where to look is not where the client is** (the owner, 2026-11-23, BLD-D54; amends BLD-D14). "I'm in Hamra" sets the chat's location (`set_area`, above). "I need it in Beirut" or "Saida or Beirut" names **areas to look in**: up to N-58 of them are searched together, only their pharmacies are weighed, and travel times still count from where the client is. A place named to look in counts as its district ("Hamra" to look in means Beirut's pharmacies); names are looked up in our own list, exact names only, and a name in several districts is asked about. When none of the areas has the medicine, the client is told there is none in these areas, and whether it exists elsewhere. *Left open:* a watch or a request started after such a search still counts from where the client is.<br>• **Pharmacy:** sets a **map pin** at registration. An admin checks it at approval. After approval the pharmacy moves it itself (SM-1, BLD-D33); the new pin counts at once and is marked "to check" for the admins, who confirm or correct it.<br>• **Coordinates never reach the LLM** (INV-24): tools give it travel times, distances and area names. An area the client named is known to the agent **by its name only**; its times are counted from the area's centre, so the agent says "about". |
| R-S3 | **Best match:** boxes that fit (R-F1) → shortest travel time (by car, or walking when the client says so) → price ascending → expiry soonest. Other sorts: nearest, cheapest, latest expiry. Each result shows the travel time by car and on foot. |
| R-S4 | **Search shows the medicine that was searched, never another brand** (BLD-D17; the "include alternatives" filter is gone). Another brand is shown only by the assistant (R-C10). A client who wants another brand searches it by its own name. **Search by name can't lead to another brand either** (BLD-D46): a name written right that nobody stocks gets "No pharmacy has it in stock right now" and no closest name, and neither the closest name of a misspelling nor a "did you mean" is ever another brand of the medicine the words name or most likely mean (INV-26). |
| R-S5 | Availability shown exactly up to 5, then "5+". |

### R-F Expiry fit: days of use and pickup day (the professor's guidance)
| ID | Rule |
|---|---|
| R-F1 | **A box fits** a client if it's still valid on the **last day of use**: `expiry_date ≥ pickup_day + days_of_use − 1`.<br>*Examples* (today Oct 20, a box expiring Oct 21):<br>• 1 day of use, picked up today → used Oct 20 → ✅ fits;<br>• 1 day of use, picked up tomorrow → used Oct 21 → ✅ fits (still valid on its expiry day);<br>• 3 days of use, picked up today → would be used Oct 20–22 → ❌ doesn't fit.<br>*The professor's example:* 12 days of use → a box expiring in 2 days ❌, one expiring in 15 days ✅.<br>*The owner's example* (a later pickup day): a box expiring in 7 days, at a pharmacy that accepts pickups on its next 3 days. Picked up on the third day, only 5 days are left:<br>• 2 days of use → ✅ fits on every day;<br>• 7 days of use → ✅ fits if picked up today or tomorrow, ❌ not on the third day;<br>• 8 days of use → ✅ today only. |
| R-F2 | **Days of use** come from the client: the agent asks, and the search page and forms have an optional field. If the client doesn't know → **1 day** (N-44), and every card and agent message shows the expiry date with a warning: "Expires 25 Oct: make sure that's enough for your treatment; the pharmacist can check your prescription." **The agent then shows every box with its expiry date and recommends the one with the latest expiry, saying that is why** (BLD-D53); the fit is still counted with 1 day. DawaLink never judges what the right duration is (logistics only). |
| R-F3 | **Pickup day:** today (only if the pharmacy stays open at least N-42 longer), or one of its next open days within its pickup time (N-6): **3 open days at most**. Only days on which the box fits are offered. **These are the only pickup days, everywhere:** the search filter, the reserve screen and the agent's tools all take the pickup day as a **date** and check it against this rule (decision log BLD-D1). |
| R-F4 | **No match:** if no visible box fits, the client is told plainly: "No match: the available boxes expire too early for 12 days of use (the latest expires 28 Oct)." The agent can then watch for new stock or ask pharmacies (early-release boxes are 181–270 days from expiry, so they fit almost any use). |
| R-F5 | **The fit is always checked in code:** in search, in the tools, at the tap, in matching and when an offer is accepted (INV-25). |
| R-F6 | **A later pickup day leaves fewer days before the box expires** (decision log BLD-D2). When the client says which day they'll come, the search page and the agent's tools count the fit from **that day**, so a box that fits today may not fit on the last day the pharmacy accepts. Every option carries the pickup days on which it still lasts, and a flag when the expiry, not the pharmacy, is what rules a later day out. The client is then told the last day that works: "Pick it up by Wed 21 Oct: after that, it won't last your 7 days." Code does this arithmetic; the agent never works out a date (N-49). |

### R-RT Routes and travel time
| ID | Rule |
|---|---|
| R-RT1 | **Travel times** are computed in code by a routing service (OpenRouteService, built on OpenStreetMap data), **by car and on foot**, from the client's rounded location to each candidate pharmacy. Results are cached (N-43). If the service fails or is too slow (N-41), **straight-line distance** is used instead, with an estimated time labeled "about" (`source = straight`). |
| R-RT2 | **Routes for plans:** for a plan with several pharmacies, code tries every visiting order (starting from the client's location) and keeps the shortest total travel time. |
| R-RT3 | **Reach** for automatic actions (matching offers, early-release asks): pharmacies within N-23 by car from the client's location. |
| R-RT4 | **What the agent sees** is only `{pharmacy name, area, car_min, walk_min, km, source}` and, for plans, the visiting order and total time. **Never coordinates** (INV-24). |

### R-L Client limits
| ID | Rule |
|---|---|
| R-L1 | ≤ **5 open orders** per client (OFFERED + RESERVED; a claim's simultaneous offers count once, R-W3). |
| R-L2 | ≤ **3 units per equivalence group** across open orders (same counting). Anti-hoarding. |
| R-L3 | ≤ 2 open requests (≤ 5 items each) · ≤ 5 live watches · ≤ 5 open early-release requests. |
| R-L4 | Requests and watches are created only during request hours (R-T3). |

### R-N No-shows
| ID | Rule |
|---|---|
| R-N1 | Counted no-shows in a rolling 30 days: at **2** → PAUSED for 7 days; each later no-show while ≥ 2 → paused 7 more days. **A missed pickup is a trip, not a box** (BLD-D46): the boxes reserved by one tap (a plan card) and not collected count once, at the moment the first of them expired; a box reserved alone is a trip of its own. Each box still expires on its own (O4) and still tells the client (CN-7). The profile's and the admin's counts of missed pickups count trips too. |
| R-N2 | Cancellations and [Not available] marks never penalize the client. |
| R-N3 | **Contesting a no-show** (`09` FR-27): if the pharmacy forgot to press [Picked up], the client presses **[I picked it up]** on the expired reservation (while it still counts, i.e. within 30 days). This opens an escalation (`complaint`). An admin checks and can **clear the no-show** (`counts_as_no_show = false`, with a reason, audited); a pause it caused is lifted if it no longer applies. **One contest per missed trip** (R-N1): it covers every box of the trip, and [Clear] on any of them clears them all; each box keeps its own marks (INV-4). |

### R-PR Pricing
| ID | Rule |
|---|---|
| R-PR1 | **System-wide tiers** (N-4), the same for every pharmacy, not editable by pharmacies. Pharmacies can **override the price per item**: ≤ public price, ≥ 0, and 0 (a donation) allowed. |
| R-PR2 | Policy price rounded down to 1,000 LBP; snapshots on orders never change. |
| R-PR3 | **The suggested price of an ask** (BLD-D44): for a box inside the published window that the pharmacy holds back, what a client would pay if it were listed today (the pharmacy's own price if it set one, else the tier for its days left); for a box in the EARLY_RELEASE zone, public price − 25% (the mildest tier), rounded down to 1,000 LBP. **The pharmacy sets the price** (≤ public price). |

### R-AG Agent turns and events (ADR-001 and ADR-002, as amended)
| ID | Rule |
|---|---|
| R-AG1 | **Conversations live in our tables** (`kind` ∈ {chat, request}), with a structured **case state**. LangGraph is stateless per turn. |
| R-AG2 | **One turn at a time per conversation**, through a **turn lease** on the conversation row (`turn_lease_until`, N-27, renewed during a long turn). No database connection is held while the LLM thinks. A chat message that arrives during a turn shows "one moment…" and is retried automatically. An event that arrives during a turn waits for the next clock check. |
| R-AG3 | **Informational events post a template card, with no LLM call:**<br>• reserved, picked up, expired or cancelled;<br>• a matching or early-release offer;<br>• an admin reply;<br>• request closed. |
| R-AG4 | **Decision events run an agent turn:** R-RQ3 for requests; in chat, a reservation marked not available, and early release unfulfilled. The event is written as a **system message** in the conversation, and the conversation gets `pending_turn_at = now`; the clock check runs the turn. |
| R-AG5 | **Event routing:**<br>• orders from the **search page** → notifications only, **never an agent turn** (this keeps the evaluation baseline agent-free);<br>• assistant orders and agent-created watches → the client's active chat;<br>• request orders and claims → the request thread. |
| R-AG6 | Write tools (`create_watch`, `request_early_release`, `open_claim`, `escalate`) take an **idempotency key**. A failed turn is retried whole. |
| R-AG7 | **Cards come only from tools (DR2-B1).** Tools create **proposals**, stored server-side with their exact content, and return their IDs. The LLM chooses which proposal IDs to show; the server renders the cards. A tap sends the proposal ID, and the API checks the owner and expiry and **re-validates everything**. What the client sees is exactly what the button does. |
| R-AG8 | **Text typed by pharmacies never reaches the LLM**, with one exception: the pharmacy's **name**, which an admin approves at registration and only an admin can change afterwards (SM-1; `10` TM-D2). Tools return codes, numbers, IDs and that name only (e.g. reason = `not_available`). |
| R-AG9 | **The agent decides where the client should go** (the professor's guidance, ADR-004):<br>• the tools return candidate pharmacies or plans with their facts (travel time by car and on foot, opening hours vs when the client can go, price, stock, expiry fit);<br>• the agent weighs them with what the client said;<br>• it **recommends one** pharmacy or plan with a one-sentence reason, and shows up to 2 alternatives (N-45).<br>The client still taps to reserve (R-RQ4 is unchanged).<br>**It asks once, then always searches** (the owner, 2026-11-23: "Ask once, then always search"; BLD-D53, replacing BLD-D28, BLD-D29 and BLD-D27's question about car or on foot). Before its first search for a medicine, **one** message asks for what the client has not said: where they want the pharmacy (nearest to them, an area they name, or anywhere), for how many days they will take it, and when they can pick it up; it says that "I don't know" or "any" is a fine answer. Whatever comes back, the agent searches, and it never asks these a second time in a conversation. What the client wrote is never asked; a client who gave everything, or says "just find it", is searched for at once. An open or skipped answer is no preference: nearest to where they are; 1 day of use, with every box shown with its expiry and the latest expiry recommended (R-F2); every day the pharmacy allows. The agent says in one sentence what it took as given.<br>• **Never car or on foot:** by car is assumed and the walking time is shown too; a client who says they go on foot is planned on foot.<br>• **Never the box size:** every size of the name is shown, then narrowed when the client names one. A strength or a form that the name comes in several of is asked in that same message, never guessed, and is the one thing asked again if the answer leaves it out.<br>• **The day comes back only when it matters:** an option that lasts only from an earlier day says "pick it up by …" (R-F6).<br>• Where the client is, is asked in that message only when no location is known at all: it is the one answer the agent can't search without. **A profile's home district is a known location** (BLD-D28 stands on this).<br>• In a request's thread the agent asks nothing first: the request, and what the client told the agent in the chat before it, hold what it needs. |
| R-AG10 | **A reply never claims an ask, a watch or a hand-over that no tool of the turn made** (BLD-D55). How code holds it: a reply written in the same model call as other tool calls is refused and written again from their results when one of those calls failed, or when a tool whose answer the reply needs was called and a model call is left (`agent/turn.py`); the reply guard refuses a reply that says a person from DawaLink has the case when nobody was told in the turn and no case of the client's is open (`agent/guards/output.py`). Where the client's ask for a person stands, and the watches already running, are read from the tables for every turn, never from the agent's memory. **The language is decided by code:** code reads which language the client's message is in (Arabic script, Arabizi or English; `agent/language.py`), the model is told, and the reply guard asks for a correction when the reply is in another (FM-D6). |

### R-AS Assistant limits
- Message ≤ 1,000 chars.
- ≤ 20 messages per minute and ≤ 100 per day per client.
- ≤ 6 tool calls per turn.
- ≤ 20 agent turns per request.
- A daily token budget per client: **3,000,000 tokens**, counting every token a client's turns read or write, cached ones included. Measured in build step 5: a turn uses about 30,000, so this is about 100 turns, the same as the daily message limit. *Approved by the owner (2026-11-14, BLD-D12).* Over budget → degraded mode for that client until midnight.
- **Global spend caps (N-46):** a daily and a monthly cap on LLM spend for the whole system. Reaching either → degraded mode for everyone until the next day or month. The provider's own spend limit is set as a hard backstop outside our code (`10` TM-D6).
- Conversations are kept 30 days after their last activity, or after the request closes.

### R-AU Accounts and security
| ID | Rule |
|---|---|
| R-AU1 | Password ≥ 10 chars **with a capital letter, a small letter, a number and a symbol** (the owner, 2026-11-18, BLD-D40; plain ASCII letters and symbols, as Cognito counts them), not in the top-10k list, argon2id. A common word with only numbers and symbols around it is still the common word. **Hashing** (BLD-D46): argon2id with OWASP's minimum parameters (19,456 KiB, 2 passes, 1 lane), at most 4 hashes at once in one API process; a request that finds no free slot within 3 s is answered "DawaLink is busy, try again" (`503`) before anything is looked up. An older hash is replaced at the next login that works. These are technical numbers, kept in `domain/numbers.py` with the rule. |
| R-AU2 | 5 failed logins in 15 min → locked 15 min (admins: other admins are alerted). **Also per network address (N-52; the owner, 2026-11-17, Q48):** after 30 failed tries from one address in 15 minutes, on any accounts, every login from that address is refused until the 15 minutes are over. A login that works is never counted, so a room of people behind one address is not affected. **The password typed again** to change it or to delete the account (R-AU10) counts like a login: a wrong one is a failure on the same counter, and a locked account is refused there too (BLD-D46). |
| R-AU3 | **Server-side sessions (DR2-B4):** login creates a session. The browser holds only a random token, which it sends in the `Authorization` header; the server stores its hash. Valid 7 days (admins 12 h). **Logout, a password change or a suspension revokes it immediately**, and so do confirming the email (R-AU4), a new password set from a reset link (R-AU9) and deleting the account (R-AU10), which end every session of the account. Admins also enter a one-time code (R-AU6). |
| R-AU4 | Email verification link 24 h, single use, stored hashed. **Following it confirms the email and logs nobody in** (the owner, 2026-11-22: "Confirm, then log in"; BLD-D49, amends TM-D7): it ends every earlier session and every other link of the account, and the person then logs in with their password. A link for an address already confirmed is refused, and so is a suspended client's. *Why:* a client sign-up for an email that was never confirmed replaces the earlier one (R-AU7), so the password of an unconfirmed account may be a stranger's. *What it leaves:* if a stranger signs up last and the owner of the mailbox then confirms, the stranger's password is the one stored until the owner uses "Forgot your password?" (R-AU9), which ends every session. Pharmacies confirm their email too, before they enter the approval queue (R-AU7). **A pharmacy registration whose email is never confirmed is deleted by the daily clean-up once no link is good any more** (the owner, 2026-11-17, Q49): its licence number and its phone are free again, and the pharmacy simply registers again. A client's unconfirmed account is kept. *(Password reset: R-AU9.)* |
| R-AU5 | ≤ 5 sign-ups per IP per hour. The assistant and requests need a verified email. |
| R-AU6 | **Admin two-factor login** (`10` TM-D8): after the password, admins enter a TOTP code from an authenticator app. The secret is created by the `create_admin` command (the only way to create an admin, A-D1) and stored encrypted; a lost phone means re-running the script (no recovery flow). Contact-detail views (`pii.view`) are limited (N-47), and the other admins are alerted above the limit (R-AL). |
| R-AU7 | **Registration never reveals whether an email has an account** (`10` TM-D7). Client and pharmacy registration always answer "check your email". A new email gets the verification link (CN-1); an email that already has an account gets "you already have an account: just log in" (CN-18), at most once per address per day (N-47). Login computes a password hash even for unknown emails, so its timing reveals nothing. **A client sign-up for an email whose earlier client sign-up was never confirmed replaces it** (BLD-D46): the new password and details, the earlier sessions, links and last searches end, and a fresh link goes to the address within the day's cap (N-47). Otherwise whoever typed an address first would keep its owner out. A confirmed or suspended account, or a pharmacist, is untouched and gets CN-18. |
| R-AU8 | **IP-based limits** use the client address that CloudFront reports. An `X-Forwarded-For` header sent by the client is ignored (`10` TH-41). In AWS, if that header is ever missing, no limit per address is counted (sign-ups, failed logins, reset asks) and the log says so: otherwise every visitor would count as the load balancer. |
| R-AU9 | **"Forgot my password"** (built 2026-11-20 at the owner's request; BLD-D47, closes decision log D3). Asking always gets the same answer, whatever the email (R-AU7). **A link goes only to an account that could log in today:** a client whose email is confirmed and who is ACTIVE or PAUSED, or a pharmacist whose email is confirmed, whatever its pharmacy's state. Never an admin (made by the command, A-D1), never an unconfirmed email (its owner signs up again, R-AU7), never an account with no password set. The link (CN-19) carries a token stored only hashed; it works once, for N-56 of real time (R-T11), and **only the newest works**: older ones end when a newer email is written, not when one is asked for, so an ask over the limits can't take a working link away. Limits per account and per network address (N-56); over them the answer is the same and nothing is sent. Setting the new password (R-AU1) lifts the lock, **ends every session and every other link of the account**, is audited, and tells the owner by email (CN-20). Nobody is logged in after it. A link that can't be used gets one answer, whatever the reason, and the account's right to a link is checked again at use. The pages are open to anyone, logged in or not; whoever was logged in on that browser is logged out once the password is set. *What it leaves:* someone who knows an email can use up that account's reset emails for the day (N-56). |
| R-AU10 | **A client deletes their own account** (built 2026-11-20 at the owner's request; BLD-D48, closes decision log D4). From the profile, logged in, **with the password typed again** (a stolen session alone can't do it; a wrong password counts like a failed login, R-AU2, and logs nobody out). UNVERIFIED, ACTIVE or PAUSED → DELETED (SM-2); never while suspended. **Pharmacists and admins have none:** a pharmacy holds stock and the reservations of others, so an admin suspends it; an admin is managed by the command. In one transaction:<br>• what the client has going ends **in the order a suspension uses** (SM-2): requests and watches first, then reservations and offers, each as the client's own act; the pharmacy is told as for any cancel (PN-8), no missed pickup is counted, and nothing opens again (R-RQ12);<br>• **erased at once:** the name, phone, date of birth, district, town, saved place and settings; the last searches; the email becomes one nobody can type or mail, and the password one nothing matches; the network address of the sign-up; the locations on their requests and watches;<br>• every session and link ends (every device is logged out); chats are archived and their waiting turns cleared; open cards expire; open escalations close with a note (SM-9); open flags are dismissed (R-AB); emails still waiting are DROPPED (SM-12); an audit event `client.deleted` with counts only;<br>• **within seconds** a task of the clock check, under the retention login, deletes the chats and request threads, notifications, emails, sessions, links and last searches that are left (R-RET).<br>**Kept on purpose, naming nobody:** the account's row as an ID marked DELETED, the reservations, the requests and watches without their location, the audit log, the agent's measurements and the copy kept with a reported answer. An admin sees the ID and "Deleted", and the contact view says nothing is kept. No email is sent: the address is gone. *What it costs:* past reservations stay in the pharmacies' records, without the client's name; a client may delete their account and sign up again with the same email, as a new ID with no missed pickups. |

### R-NT Notifications (essential set)
- **Clients:**
  - verification (or "you already have an account", R-AU7);
  - **reserved** (order number, pharmacy, address, hours, pick up by, price, prescription notice);
  - not available;
  - pickup reminder;
  - missed pickup (CN-7; "expired" is kept for a box's expiry date, BLD-D46);
  - paused;
  - offers (matching or early release);
  - "Notify me" ended without stock (CN-11);
  - request updates (plan ready, window ending, closed summary);
  - admin reply;
  - a link to set a new password (CN-19) and "your password was changed" (CN-20), by email only (R-AU9).
- **Pharmacies:**
  - registration result;
  - **new reservation** (put the box aside);
  - early-release ask;
  - client cancelled;
  - suspension;
  - stale inventory (7 days).
- One notification per event per recipient. Templates only. A client email ends with the next step to take, where there is one (BLD-D46).

### R-AB Abuse flags (agent-related only, plus no-shows)
- No-show pause (R-N1): a low flag, raised when the pause starts.
- Guardrail triggers (injection or cross-user): low; **high at ≥ 3 in 24 h**.
- An admin dismisses a flag, records a warning, or suspends the account from it (a real suspension, SM-1 or SM-2). Each needs a reason.
- A client's suspension closes every open flag about them as actioned ("suspend"), each audited (BLD-D46). A client who deletes their account has their open flags dismissed, by nobody (R-AU10).
- One open no-show flag per client; a later pause updates its count of missed trips (R-N1).

### R-AL Alerts
- Assistant error rate > 5% over 15 min.
- LLM spend > 80% of the monthly budget.
- > 10 dead emails in 1 h.
- The clock check is more than 2 min late.
- An agent turn failed 4 times.
- LLM spend reaches the global daily cap (N-46).
- An admin goes over the contact-detail view limit (N-47): shown for a day.
- An admin's login is locked after 5 failures (R-AU2): shown for a day (`10` RR-5).
- The daily check finds a count that doesn't add up (INV-2, INV-18; `09` FO-3).
- The daily purge has failed two days in a row (`09` FO-4).

**As built:** every alert is a line on the admins' Health page (AS-10) for as long as it is true. None is sent anywhere.

### R-RET Retention
| Data | Kept |
|---|---|
| Conversations (chat and request threads) | 30 days after last activity or close |
| Proposals | With their conversation |
| Notifications | 90 days |
| Sessions | Deleted after expiry or revocation |
| Confirmation and "set a new password" links | Deleted after expiry or use (R-AU4, R-AU9) |
| A deleted client account (R-AU10) | Personal details erased at once; chats, notifications, emails, sessions, links and last searches deleted within seconds by the clean-up; the row stays as an ID marked DELETED |
| Audit log | 1 year |
| LLM traces | Provider retention (30 days, free tier); evidence exported to the repo |
| Uploaded files | **Not stored** (processed and discarded) |
| Client location | Rounded to ~100 m; deleted with its conversation, request or claim |
| A client's home place (profile) | Kept until the client removes it (BLD-D40; `10` RR-21) |
| A client's last searches | 30 days, 20 at most; deleted at once by [Clear] (N-53; `10` RR-22) |
| Travel-time cache | 24 h (N-43) |
| Application logs (CloudWatch) | 30 days |

### R-DEMO Demo clock
In **demo mode only** (a config flag: it's on in our AWS deployment, which is the demo system, and would be off in a real launch), an admin can **advance the app clock**. This shows time-based behavior live: an offer expiring, the window check, a window ending, a no-show. Every advance is audited. Because every rule reads the app clock (R-T11), nothing else changes.

---

## 5. Numbers (source of truth)

| ID | Number | Value | Status |
|---|---|---|---|
| N-1 | Publishable window | **0–180 days** to expiry (no fixed minimum; the expiry fit decides, R-F1) | **changed** (§S) |
| N-2 | ~~Minimum shelf life at pickup~~ | removed: replaced by the expiry fit (R-F1) | removed (§S) |
| N-3 | Early-release window | 181–270 days | validated |
| N-4 | Discount tiers (system-wide) | 91–180 days 25% · 31–90 days 40% · 0–30 days 60% | changed (§S) |
| N-5 | **Request hours** (creating requests and watches) | 08:00–20:00 Beirut time | **new** (review #2) |
| N-6 | **Pickup time** | Pharmacy setting: how far ahead a client may choose the pickup day: 1–3 open days, **default 1**. The deadline is the closing time on the chosen day, never after the box's expiry date. | changed (review #2, §S) |
| N-7 | ~~Max prescription wait~~ | removed: the prescription is a notice | removed |
| N-8 | Pickup reminder | **Every 12 h after the reservation, and one 2 h before the deadline.** None in the first hour after reserving, and none within an hour of the last one. So a reservation made less than 3 h before the deadline gets none, and one for the same day gets the last one only. Only a reservation still waiting is reminded: never after a cancel, a pickup or "not available". (Was: once, 4 h before the deadline.) | the owner, 2026-11-18 (Q58, BLD-D42) |
| N-9 | No-shows | 2 in 30 days → 7-day pause (a missed pickup is a trip, R-N1) | validated; counted per trip since 2026-11-22 (BLD-D46) |
| N-10 | Client limits | 5 open orders · 3 units per group · 2 requests × 5 items · 5 watches · 5 early-release requests (a claim's offers count once) | changed |
| N-11 | **Search window** (requests and watches) | **6 hours** | **changed** (was need-by ≤ 60 days) |
| N-12 | Offer and hold validity | 2 h, real time | validated |
| N-13 | Early release | 3 pharmacies open now · answer within 2 h · ≤ 10 asks per pharmacy per day · 7-day decline memory | changed |
| N-14 | ~~Pickup code~~ | removed: [Picked up] button | removed |
| N-15 | Upload | CSV fixed template · 5 MB · 10,000 rows | changed 2026-11-16: CSV only (the owner, BLD-D32) |
| N-16 | Stale-inventory reminder | 7 days without an upload or edit | validated |
| N-17 | Assistant | 1,000 chars · 20/min · 100/day · 6 tools per turn · 20 turns per request · daily token budget | changed |
| N-18 | Auth | lockout 5 / 15 min · sessions 7 days (admin 12 h) · verification 24 h · ≤ 5 sign-ups per IP per hour · admin TOTP codes (30 s, ±1 step) | changed (sessions; admin TOTP, §T) |
| N-19 | Retention | see R-RET | validated |
| N-20 | Duplicate pharmacy check | same license, email, phone or address | validated |
| N-21 | Alerts | see R-AL | changed |
| N-23 | Automatic reach (matching offers, early-release asks) | ≤ 30 min by car from the client's location | changed (§S) |
| N-24 | Window check | 1 h before the search window ends | changed |
| N-25 | ~~Admin priority override~~ | removed | removed |
| N-26 | Clock check interval | every 5 s | new |
| N-27 | Agent turn lease | 2 min, renewed during a turn | new |
| N-28 | Page polling for new messages and cards | every 3 s while a chat or request page is open | new (`06` API-D7) |
| N-29 | General API rate limit | 120 requests per minute per session | new (`06` §4) |
| N-30 | Proposal (agent card) validity | 2 h, single use | new (`06` API-D3) |
| N-31 | Maximum page size | 50 (default 20, R-S1) | new (`06` §1) |
| N-32 | Agent history per turn | last 20 messages | new (`07` §6.1) |
| N-33 | Case state size | ≤ 8 KB | new (`07` §6.2) |
| N-34 | LLM calls per turn | ≤ 8 (tool calls + reply + 1 repair) | new (`07` §8) |
| N-35 | LLM call timeout | 30 s | new (`07` §8) |
| N-36 | LLM retries | 2 (1 s, then 3 s back-off) on timeouts, 429 and 5xx | new (`07` §8) |
| N-37 | Agent turn time limit | 60 s in chat · 90 s in the worker | new (`07` §8) |
| N-38 | Circuit breaker | 3 LLM failures in 5 min → degraded mode for 2 min | new (`07` §8) |
| N-39 | Agent follow-ups | one pending per request · 15–300 min ahead · inside the window · ≤ 4 per request | new (`07` AG-D11) |
| N-40 | Database timeouts | a statement 5 s · connecting, or waiting for a free connection, 2 s | new (`09` FM-D8); connecting added in the build, the wait in hardening (`09` FX-12) |
| N-41 | Outbound HTTP timeout (non-LLM: SES, Langfuse, routing) | 10 s | new (`09` FM-D8) |
| N-42 | Same-day pickup | "Today" is offered only if the pharmacy stays open at least 1 h more | new (§S) |
| N-43 | Location and travel times | client location rounded to ~100 m (3 decimals); travel-time cache kept 24 h | new (§S) |
| N-44 | Default days of use | 1 day (with the expiry warning, R-F2) | new (§S) |
| N-45 | Agent recommendation | 1 recommended + up to 2 alternatives | new (§S) |
| N-46 | Global LLM spend caps | daily cap = 10% of the monthly budget · monthly cap = the monthly budget (alert at 80%, R-AL) · the provider's own spend limit = the monthly budget (hard backstop) | new (§T) |
| N-48 | Plan search | a plan visits at most 4 pharmacies · the planner weighs at most 16 pharmacies, plus the cheapest one for each medicine: the 16 nearest **by road, by car** (when more pharmacies than that have a box, the road times from the client to all of them are asked for first; the straight-line estimate stands in only where the routing service gave nothing), so a medicine that only a far pharmacy has is still planned | new (build step 2) |
| N-49 | Days the agent can name | today and the next 6 days (one of each weekday), given to the model with their dates and weekday names, so it never works out a date. A tool also accepts a date taken from a tool result. | new (build, §W) |
| N-50 | Straight-line travel estimate (R-RT1), used when no road time is known | road distance = straight line × 1.4 · by car 30 km/h · on foot 4.5 km/h. Shown as "about N min". | new (build step 4); kept by the owner (2026-11-13). It is only the fallback: road times come from the routing service (R-RT1). |
| N-51 | Routing timeout inside an agent turn | 4 s per call to the routing service (one call by car, one on foot). Shorter than N-41, because a tool must stay quick and the straight-line estimate is ready if the service doesn't answer. | new (build step 5) |
| N-52 | Failed logins per network address | 30 in 15 minutes, on any accounts; then every login from that address is refused until the 15 minutes are over | the owner, 2026-11-17 (Q48) |
| N-53 | A client's last searches | 8 shown · 20 kept per client · a name of 2 to 60 letters, digits and spaces that the catalog knows a medicine by · deleted after 30 days, or at once by [Clear] | the owner, 2026-11-18 (Q60, BLD-D42) |
| N-54 | A pharmacy's own listing rule | Its boxes are listed by themselves when they have **30, 60, 90 or 180 days** left or fewer, or **never** (0: it lists each box by hand). Default 180. Never past N-1 | the owner, 2026-11-19 (BLD-D44) |
| N-55 | The team holds a chat (SM-9) | **12 hours** after the team's last reply there, on the app clock; the case's close or a new chat ends it sooner | the owner, 2026-11-23 ("After 12 hours"; BLD-D52) |
| N-56 | "Forgot my password" (R-AU9) | a link lasts **30 minutes** of real time · **3** reset emails an hour and **5** a day per account · **5** asks an hour per network address (`429` above it) | Claude, reported (BLD-D47) |
| N-57 | Units of one box | at most **100,000**, typed in the form or in a stock file (a file's rows for one box added up) | Claude, reported (BLD-D46) |
| N-58 | Areas to look in (R-S2) | at most **3** per search | Claude, reported (BLD-D54). In code it is the tool's own bound (`agent/tools/read.py`, `Areas`), not `numbers.py` |
| N-59 | Rows per page on the website | **25** on every numbered list of the three portals; the API's own bound is N-31 | Claude, reported (BLD-D51). The website's number (`frontend/src/components/usePage.ts`, `PAGE_ROWS`), not `numbers.py` |
| N-47 | Security limits | location updates ≤ 10 per hour per client (the location shared from the phone; an area named in chat comes from a fixed list, so it can't burn the routing quota, `10` TH-53) · "you already have an account" email ≤ 1 per address per day · verification resend ≤ 1 per minute and ≤ 5 per day · admin contact-detail views (`pii.view`) ≤ 30 per hour per admin | new (§T) |

---

## 6. Invariants (each becomes an automated test)

| ID | Invariant |
|---|---|
| INV-1 | `0 ≤ qty_reserved ≤ qty_on_hand` (units). |
| INV-2 | `qty_reserved` = sum of `qty_locked` in the item's open orders. |
| INV-3 | No client exceeds 5 open orders, or 3 units per equivalence group in open orders (a claim's simultaneous offers count once). |
| INV-4 | Terminal orders never change (the only exception: a contested no-show can be cleared, R-N3), and every order ends in exactly one terminal state. |
| INV-5 | `0 ≤ effective price ≤ public price`; `price_snapshot` never changes. |
| INV-6 | Controlled products never appear in listings, orders, claims, requests or early release. |
| INV-7 | An order is picked up at most once, only by its own pharmacy, only while RESERVED and before its deadline. |
| INV-8 | Clients and the agent never receive private inventory, or which pharmacy holds it, except through an accepted early-release offer. |
| INV-9 | Pharmacies never receive client name, email, phone, district, location or chat content. |
| INV-10 | No LLM prompt, response or trace contains the client's account name, email, phone or date of birth. |
| INV-11 | **No agent tool creates, accepts or cancels an order, or creates or cancels a request.** Only client taps, pharmacy actions or SYSTEM rules do. |
| INV-12 | A unit is held for at most one claim at a time. |
| INV-13 | Every state change has exactly one audit event naming its actor. |
| INV-14 | Every timed open state has its deadline set: OFFERED → `offer_expires_at`; RESERVED → `deadline`; open requests and live claims → `ends_at`; ASKED → `respond_by`. |
| INV-15 | A reservation's deadline never changes. |
| INV-16 | A listing is visible if and only if the SM-3 predicate holds. |
| INV-17 | **Allocation is deterministic** (first come, first served): the same claims, stock and open cards always give the same allocation, and no agent or admin can move a claim ahead of an earlier one. A card stands only for its own client's claim (R-PRI7). |
| INV-18 | A request item is SECURED if and only if its units in RESERVED or PICKED_UP orders ≥ its quantity. |
| INV-19 | `units_per_pack ≥ 1`; with `splittable = false`, quantities are whole packs. |
| INV-20 | A claim has at most one OFFERED order per path (matching, early release); once one is accepted, none of the claim's other offers stays open. |
| INV-21 | Every card button refers to a server-stored proposal created by a tool. |
| INV-22 | Requests and watches are created only during request hours. |
| INV-23 | No text typed by a pharmacy appears in an LLM prompt, except its admin-approved name (R-AG8). |
| INV-24 | No coordinates (the client's or a pharmacy's) appear in an LLM prompt, response or trace. |
| INV-25 | No reservation or offer is created for a box that doesn't fit the client's days of use from the chosen pickup day (R-F1). |
| INV-26 | Nothing is held for a client (an order, an offer, a plan card, a claim, an early-release ask) for another brand than the medicine they asked for, unless that client asked for the brand in a message of their own (R-C10). No tool reserves another brand in a turn that no client message started. In a request, code enforces this from the item. In a chat, code takes the first product searched of a medicine as the client's medicine; what it can't know is covered by the prompt and the safety evaluation (`07` §14.7). The search page's name matching can't lead to another brand either (R-S4). |

---

## 7. Who can trigger what

| Action | CLIENT | PHARMACY | ADMIN | AGENT | SYSTEM |
|---|---|---|---|---|---|
| Reserve, accept offers, cancel own reservations; group reserve | ✅ tap | none | none | ❌ proposes only | none |
| Create or cancel a sourcing request; change constraints; remove an item | ✅ tap | none | none | ❌ prepares or proposes a card | closes the request when its window ends |
| Work a request: search, plan, claims, early-release asks, follow-ups | none | none | none | ✅ within R-RQ4 | matching (R-PRI) |
| **Decide which pharmacy or route to recommend** | none | none | none | ✅ (R-AG9) | computes the facts: travel times, routes, expiry fit |
| Set or move a pharmacy's map pin | none | ✅ at registration, and its own after approval (SM-1, BLD-D33) | ✅ (checks at approval; confirms or corrects a moved pin) | ❌ | none |
| Mark a reservation picked up or not available | none | ✅ own | none | ❌ | none |
| Expiries (offers, reservations, windows, asks), system cancellations | none | none | none | ❌ | ✅ clock check |
| Create a watch | ✅ tap | none | none | ✅ (chat) | none |
| In a chat, for one medicine listed nowhere: a watch and early-release asks | none | none | none | ✅ without asking first, then tells (R-RQ4) | none |
| Delete one's own account | ✅ client, password typed again (R-AU10) | ❌ | ❌ | ❌ | empties what is left within seconds |
| Reply to an escalation, close it | none | none | ✅ (SM-9) | ❌ | the hold ends by itself after N-55 |
| Answer an early-release ask | none | ✅ own | none | ❌ | none |
| Escalate | via the agent | none | none | ✅ | none |
| **Change priority** | ❌ | ❌ | ❌ | ❌ | the fixed rule only |
| Approve, reject or suspend pharmacies; suspend clients; lift pauses | none | none | ✅ | ❌ | pause by R-N1 |
| Upload or edit inventory; override prices; pause listings; set pickup time | none | ✅ own (APPROVED) | ❌ | ❌ | none |
| Catalog | none | none | read-only | ❌ | import script |
| Advance the demo clock | none | none | ✅ demo mode only | ❌ | none |

---

## 8. Decisions

**R-D1–R-D19 (validated 2026-10-13)** keep their meaning, **except where v3.0 changed them** (time, prescription, pickup and confirmation rules).

| ID | Decision | Status |
|---|---|---|
| R-D20 | **Units:** quantities in units; `units_per_pack = 1` by default; `splittable = false`; box splitting is add-on A3 | ✅ validated |
| R-D21 | ~~Priority: override → need-by → creation time~~ → **first come, first served; no override** (review #2) | ✅ superseded |
| R-D22 | **Sourcing requests:** lifecycle SM-8; autonomy boundary R-RQ4; a tap to create, reserve, accept or change constraints. *Updated by review #2: a 6-hour window instead of a need-by date.* | ✅ validated (updated) |
| R-D23 | **Group reserve:** per-item reporting; any subset per card; ticked items all or none; on failure, the agent names the item and offers the rest | ✅ validated |
| R-D24 | **Limits raised for requests:** 5 open orders; 2 requests × 5 items; 5 early-release requests | ✅ validated |
| R-D25 | **Multi-medicine planning** by `plan_basket`. *Updated by review #2: quantities can be split across pharmacies; area first.* | ✅ validated (updated) |
| R-D26 | **Agent-first simplifications** (decision log §K) | ✅ validated |
| R-D27–R-D38 | **Design review #2:** urgent needs (6-hour window, request hours), instant reservations, pickup time per pharmacy, the prescription notice, first come first served, district-only *(replaced by §S)*, the clock check, the claim as the single need, cards from tools, server-side sessions, evaluation and deployment changes. See decision log §N. | ✅ validated |
| R-D39–R-D48 | **The professor's guidance (2026-10-20):** the agent brings the need to the right pharmacy and decides it; real locations and road travel times; the expiry fit with days of use and pickup day; no fixed minimum before expiry. See decision log §S. | ✅ validated |
| R-D49–R-D53 | **The threat model (2026-10-22):** the admin-approved pharmacy name may reach the agent (R-AG8); admin two-factor login (R-AU6); registration never reveals an account (R-AU7); IP limits from CloudFront (R-AU8); global spend caps and security limits (N-46, N-47). See decision log §T. | ✅ validated |
| R-D54–R-D56 | **Step 12 (2026-11-02):** the login token in a header (R-AU3); application logs kept 30 days (R-RET); demo mode on in our AWS deployment (R-DEMO). See decision log §V. | ✅ validated |
| R-D57–R-D58 | **Pickup days (decided during the build, 2026-11-10):** one set of pickup days everywhere, as dates, 3 open days at most (R-F3, N-49); a later pickup day leaves fewer days before the box expires (R-F1, R-F6). See decision log §W. | ✅ validated |
| R-D59 | **Catalog sources (build step 3, 2026-11-12):** two Ministry sources joined; the salt is part of an ingredient; the controlled list's basis; the no-prescription list starts empty. See decision log BLD-D3, O6, O7. | ✅ applied; O6 closed (BLD-D8); O7 closed (BLD-D50: the Ministry's own no-prescription list, R-C7) |
| R-D60–R-D62 | **The owner's answers of 2026-11-13:** the agent may start waiting for a medicine of an open request after 20:00 (R-W1); a client's own cancel or no-show ends that medicine in its request (R-RQ11); the controlled list is final as built (R-C6). See decision log BLD-D6 to BLD-D8. | ✅ validated |
| R-D63–R-D64 | **The owner's answers of 2026-11-14:** the daily token budget of 3,000,000 per client is approved (R-AS); a client may name their area in chat, and the agent sets it from our own list of areas (R-S2, R-RQ4). See decision log BLD-D12 and BLD-D14. | ✅ validated |
| R-D65 | **The list of areas is filled from OpenStreetMap** (2026-11-14): towns and villages from the map, our own list for the districts and well-known neighbourhoods; a name in several districts is asked about, never chosen (R-S2). See decision log BLD-D15. | ✅ validated |
| R-D66 | **A client can mark their place on a map** (2026-11-14): the point is a shared location like the phone's, rounded and never sent to the LLM (R-S2). See decision log BLD-D16. | ✅ validated |
| R-D67 | **Another brand is shown with "ask the pharmacist first", never reserved for the client** (2026-11-14): R-C10, INV-26. See decision log BLD-D17. | ✅ validated |
| R-D68 | **A closed request opens again when a reserved box is lost before its 6 hours are over** (2026-11-15): R-RQ12. See decision log BLD-D21. | ✅ validated |
| R-D69 | **The agent asks what it doesn't know** (2026-11-15): car or on foot, the day, the area. R-AG9; see decision log BLD-D27. | ✅ superseded by R-D76 (BLD-D53) |
| R-D70 | **The agent asks first and waits; a home district needs no question** (2026-11-15). R-AG9; see decision log BLD-D28. | ✅ superseded by R-D76 (BLD-D53), except that a home district needs no question |
| R-D71 | **The agent asks until it knows; one brand may have several catalog rows** (2026-11-15). R-AG9, R-C10; see decision log BLD-D29. | ✅ the asking superseded by R-D76 (BLD-D53); "same name, same medicine" (R-C10) stands |
| R-D72 | **A request starts only in the chat; no cart on the search page** (2026-11-15). R-RQ1; see decision log BLD-D30. | ✅ validated |
| R-D73 | **Accounts** (2026-11-20 to 2026-11-22): "Forgot my password" (R-AU9, N-56); a client deletes their own account (R-AU10, SM-2); the confirmation link confirms and logs nobody in (R-AU4). See decision log BLD-D47 to BLD-D49. | ✅ validated (the owner asked for the first two; decided the third) |
| R-D74 | **The two reviews of the finished website** (2026-11-22): a missed pickup is a trip (R-N1, R-N3); a box holds at most N-57 units (R-U1); search by name never leads to another brand (R-S4); the Ministry's no-prescription list (R-C7). See decision log BLD-D46 and BLD-D50. | ✅ applied (Claude, reported; the trip told to the owner) |
| R-D75 | **After a team reply the chat is with the team** (2026-11-22): SM-9, N-55. See decision log BLD-D52. | ✅ validated |
| R-D76 | **The agent asks once, then always searches; areas to look in; in a chat, a watch and asks without asking first; a reply never claims what no tool did** (2026-11-23): R-AG9, R-F2, R-S2, N-58, R-RQ4, R-W1, R-AG10. See decision log BLD-D53 to BLD-D55. | ✅ validated |
| R-D77 | **A claim and its own client's card; never a number for emergency services; "not sold here"** (2026-11-30): R-PRI7, INV-17, R-PRI4, R-C6. See decision log BLD-D59. | ✅ 2026-11-30 (the owner: fix the case, never a number; how: Claude, reported) |
