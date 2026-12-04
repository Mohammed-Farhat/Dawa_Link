# DawaLink: User Flows and Screens

What each user of DawaLink can do and see, screen by screen: the client, the pharmacy and the admin, and what the agent does in a chat and in a sourcing request.

## In short

- **Three users:** the client (CS- screens, CN- notifications), the pharmacy (PS- screens, PN- notifications) and the admin (AS- screens). The agent's behaviour is described as flows: AF- in a chat, RF- in a sourcing request. CF- flows are the client's flows without the agent.
- **The client** finds a medicine through search, through the assistant (a chat with cards), or through a sourcing request that the agent works on for 6 hours. Every reservation is instant; the client shows the order number at the counter and pays there.
- **The pharmacy** keeps its stock up to date, chooses which near-expiry boxes clients see, hands over reservations with [Picked up] or [Not available], and answers the agent's asks for stock it keeps unlisted. It never sees who the client is.
- **The admin** approves pharmacies, answers escalations, reviews reported answers and watches the agent's health. Nobody, admin included, can change who gets scarce stock first.

> **What, not how it looks.** This page defines what each user can do and see. The ASCII sketches only show *which information appears where*; the visual design is in [ui_design.md](ui_design.md). Prices are in LBP with ≈ USD. Location is the client's shared location, a pin, an area or a district; the AI never sees coordinates.

**Numbers:** [rules.md](rules.md) §5 is the source of truth.

**Parts:**
1. Client
2. Pharmacy
3. Admin

**Notification IDs:** `CN-` client · `PN-` pharmacy.

---

## 1. Client

> **In short:** a mobile-first portal, with a desktop layout on a computer, and **three ways in**:
> - **Search** (structured);
> - the **Assistant** (chat with cards);
> - a **sourcing request**: "find these medicines for me now". It starts in the chat, from the agent's [Start sourcing] card. **The agent owns the request for 6 hours**, and the client only taps to approve.
>
> Every reservation is **reserved instantly**: from the search through the **Reserve sheet**, from the assistant or a request by the card's own button. Pickup is by showing the **order number**; payment is at the counter. 16 screens, 30 assistant flows, 9 request flows.

### 1.1 Principles

| Principle | In practice |
|---|---|
| **Mobile-first** | Layouts start at 360 px; a bottom menu on a phone; low-end phones on slow data. On a computer, a desktop layout (§1.2) |
| **Three ways in, one system** | Search, chat and requests share the same listings, reservations and rules |
| **Urgent by design** | Near-expiry medicine is for needs **now**: a request or a watch searches for **6 hours**, and can be started only during the day (08:00–20:00). Pickup is within the pharmacy's pickup time (1 day by default). |
| **The agent proposes, the client taps** | Reserving, accepting an offer, starting or cancelling a request and changing its constraints always need a button tap. Typing "yes" never acts. **Cards are made by DawaLink's tools; the agent only chooses which to show** ([rules.md](rules.md) R-AG7). |
| **Plain language** | "Reserved: pick up by Tuesday 21:00", not `RESERVED` |
| **No medical content** | Only what's printed on a box. A prescription is a notice: "bring it to the pharmacy". |
| **Privacy** | The location is shared only when the client taps **"Use my location"** or **"Pick on the map"** (or names an area, or picks a district), is stored rounded, and **is never sent to the AI**: the agent only sees "8 min by car, Hamra" |
| **The agent decides where to go** | It **recommends one** pharmacy (or one route for several medicines) with a short reason: travel time, opening hours, price, the expiry fit, and what the client said. Up to 2 alternatives are shown. The client taps to reserve. |
| **The box must last** | The client says (or is asked) **how many days** they'll use the medicine and **when** they'll pick it up. Only boxes that last that long are offered. |
| **Fair and transparent** | When stock is scarce, a **fixed rule** decides who gets offered it: **first come, first served**. Nobody can change it, not the agent and not an admin. |

### 1.2 Screen map

```mermaid
flowchart TD
    L[CS-1 Landing] --> SU[CS-2 Sign up] --> VE[CS-4 Verify email] --> LI
    L --> LI[CS-3 Log in] --> H[CS-5 Home]
    LI -- "Forgot your password?" --> FP[CS-17 Forgot password] --> RP[CS-18 Set a new password] --> LI
    H --> S[CS-6 Search results] --> D[CS-7 Listing detail] --> RM[CS-8 Reserve sheet]
    S -- "empty: ask the assistant" --> A
    H --> A[CS-9 Assistant] --> RM
    A -- "Start sourcing card" --> RQ[CS-16 Request page] --> RM
    H --> RQ
    H --> RL[CS-10 Reservations]
    H --> W[CS-11 Watches]
    H --> N[CS-12 Notifications]
    H --> P[CS-13 Profile]
```

**Navigation:**
- **Phone:** a bottom menu: **Home** (what needs the client now) · **Search** · **Medicines** (Active: what DawaLink watches for, then the reservations to pick up; History: past reservations) · **Ask** (the assistant) · **Me**. Detail pages (a pharmacy, a reservation, a request) open full screen with a back button ([ui_design.md](ui_design.md) §3.1).
- **Computer** (wider than 992 px): a real desktop layout, not a phone's column. A top bar (Home · Search · My medicines, **Ask DawaLink**, the account's menu with [Log out]); pages use the window's width in columns. **The assistant is a page of its own,** opened from "Ask DawaLink": it lists the earlier chats beside the conversation. It is never beside another page ([ui_design.md](ui_design.md) §3.1).

### 1.3 Screens

#### CS-1 Landing (public)
- Headline ("Your medicine, for less. Today."), plus three steps: "Search or ask → Reserve in one tap → Pick up and pay".
- A note on near-expiry: "Sealed and in date. The pharmacist checks every box."
- [Create a free account] · [Log in] · "Are you a pharmacy? Join DawaLink".
- **No stock is shown publicly** (D1).

#### CS-2 Sign up
| Field | Rules |
|---|---|
| First name, middle name (optional), last name | Letters of any alphabet, 40 at most each; **never sent to the LLM** |
| Date of birth | A real past day. No rule reads it; never sent to the LLM, a pharmacy or an admin |
| Email | Valid, unique |
| Password | ≥ 10 chars with a capital letter, a small letter, a number and a symbol; not a common password. The form ticks each part as it is typed |
| Phone | Optional, 6 to 15 digits. Only DawaLink's team sees it, for support; pharmacies never do |
| Where you live | **One of two ways**, never both to fill: **a place on a map**, with [Use my location] to put the pin where the device is, **or** three lists that follow each other: governorate, district, town (the town is optional, from DawaLink's own list of places, **names in Latin letters only**). Used for travel times when the client doesn't share their location ([rules.md](rules.md) R-S2). A client who gives only a place has no district stored: it is never guessed from the point |
| Privacy notice | Required: a box "I have read and accept the privacy notice above". The note says what DawaLink keeps, that no pharmacy gets it, and what the assistant gets: the home area's name, what the client writes to it, their settings, and the state of their account, reservations, requests and "Notify me" alerts; never the name, email, phone, date of birth or the place on the map |

**After [Create account]:** always "Check your email to continue", **whether or not the email already has an account**, so nobody can find out who uses DawaLink ([rules.md](rules.md) R-AU7). A new email gets the verification link (CN-1). An email that already has an account gets "You already have a DawaLink account: just log in" (CN-18).

**Errors:**
- Too many sign-ups from this network → "Please try again later".

#### CS-3 Log in
- One generic error for wrong credentials.
- 5 failures → locked 15 min (N-18); the page says the minutes left. Too many failed logins from one network address (N-52) → "Too many failed logins from this network. Please try again in a few minutes."
- **"Forgot your password?"** under the form opens CS-17 ([rules.md](rules.md) R-AU9). The same link is on the pharmacies' login, never on the admins' (AS-1).

#### CS-4 Verify email
- "Check your email: we sent a link to … Open it to confirm your email, then log in." [Send the link again] is on Home after logging in, at most once per minute and 5 times a day; the page also says to look in the spam folder.
- **The link confirms the email and logs nobody in** ([rules.md](rules.md) R-AU4). Its page says "Your email is confirmed. Log in to continue." with [Log in]. Opening it ends every earlier session of that account and every earlier link, so a browser that was logged in logs in again. A link that no longer works (used, too old, or a suspended account's) says "This link is no longer valid", and that a confirmed client just logs in.
- **Before verification: search only.** No assistant, requests, reservations or watches. A banner explains this.

#### CS-5 Home
**Home is what needs the client now.** It has no search box: Search and Ask have their own entries in the menu.
```
┌──────────────────────────────────┐
│ Good morning, Rami               │
│ Your medicines today             │
├──────────────────────────────────┤
│ ┌ PICK UP ───────────── R-7K3Q2F ┐│
│ │ Pick up by Tue 21:00           ││
│ │ Augmentin 1g ×1 · Hamra Pharmacy││
│ │ [Show at the counter]          ││
│ └────────────────────────────────┘│
│ An offer waiting for your tap    │
│ Q-6BN2RA · 2 of 3 found · until 15:30 │
│ Concor 5 ×1 · watching until 16:00│
├──────────────────────────────────┤
│ 🏠Home 🔍Search 💊Medicines 💬Ask 👤Me│
└──────────────────────────────────┘
```
- **In this order:** the reservations to pick up, the nearest deadline first, **each one the same ticket** (order number, deadline, medicine, pharmacy, [Show at the counter]); the offers waiting for a tap; the open requests with their progress; what DawaLink watches for.
- **Nothing waiting:** "Nothing is waiting for you.", with two links: [Search a medicine] and [Ask DawaLink].
- **Paused banner:** "Reservations are paused until 20 Oct (missed pickups)."
- **At night (outside 08:00–20:00):** Home is the same; the chat says it in a line at its top (CS-9).

#### CS-6 Search results
- **A search of what is in stock.** **From the first letter typed,** the page shows every medicine whose name fits **and that some pharmacy has in stock now**: no list to choose from first, and never a medicine nobody stocks. One or two letters match the start of a word of a name ("p" shows the Panadols, not Aspirin). Each medicine is a block under its own name, strength and form, with its three best boxes and "See all N pharmacies", which opens that medicine's own page (the layout below).
- **A misspelled name** ("pandol", from three letters) shows the closest brand in stock, and the page says so first: "No medicine is written exactly 'pandol'. These are the closest names", with the other close names to tap.
- **The last searches:** while the box is empty the page lists the client's last searches (N-53), each a tap away, with [Clear]. A name is kept when the client presses Enter or opens a result, never for each letter, and only if it is a medicine's name: what the catalog doesn't know (a phone number, a sentence) is never stored. They are kept in the account, so they follow the client to another device; they are deleted after 30 days, or at once by [Clear].
- **Nothing in stock under that name:** "No pharmacy has 'X' in stock right now", with **[Ask DawaLink to find it]**. A name the catalog knows is never answered with "the closest names": those appear only when no medicine has the typed name, and never another brand of the medicine named ([rules.md](rules.md) R-S4). A name typed in Arabic letters that finds nothing is told that search reads Latin letters, and pointed to the assistant.
- **Location:** [📍 Use my location], **[Pick on the map]** (the client puts a pin where they are: for a computer, or for a client who doesn't want to share the device's location), or the profile's home. The same three choices appear wherever the location is asked: the search and the chat.
- **Filters:** the order, a **price limit**, **open now** (by the server's clock), and the place. On a phone they are folded behind one button that says what is chosen. **The days of use and the pickup day are not asked here:** they are asked in the reserve sheet (CS-8), where the page says whether the box lasts ([rules.md](rules.md) R-F1). Each pharmacy is shown for its earliest pickup day.
- **Sort:** best match (nearest by travel time → price → expiry soonest), nearest, cheapest, latest expiry.
- **Layout ([ui_design.md](ui_design.md)):** the medicine (product, pack, prescription notice) is shown once at the top, then one compact row per pharmacy, with what the client saves.
- **Each pharmacy row:**
  - product and pack (in the header above);
  - pharmacy, area and **travel time** ("8 min by car · 20 min walk");
  - **price in LBP ≈ USD**, public price, discount %;
  - the expiry date;
  - 📄 "Prescription needed";
  - availability (exact up to 5, then "5+");
  - a tap on the row opens that pharmacy's offer (CS-7), where [Reserve] opens the reserve sheet.
- **Only what was searched:** search never shows another brand of the medicine (R-S4). The assistant can show one, with "ask the pharmacist first".
- **Empty results on a medicine's own page:** "No discounted stock for *Augmentin 1g* right now."
  - **[Notify me]** → a mini-form (max price) → a **watch for the next 6 hours**;
  - **[Ask DawaLink to find it]** → **the chat opens with the medicine's name already typed**. The agent asks its questions once (AF-5); for one medicine no pharmacy lists, it then starts a watch and asks open pharmacies for unlisted stock on its own (AF-29); to keep looking for several, it offers the [Start sourcing] card (AF-24).
  - **Empty because of the client's own filters:** "No pharmacy matches your filters for this medicine." with [Clear the filters], and no [Notify me].
  - **A medicine with many pharmacies** shows its first rows and [Show more], up to N-31 rows: a short list, so it keeps [Show more] where the long lists have numbered pages ([ui_design.md](ui_design.md) §4).
  - Outside 08:00–20:00, [Notify me] is refused with "DawaLink starts new searches between 08:00 and 20:00. Please come back then."; the chat says it in a line at its top ("DawaLink starts new searches during the day. Please come back <when>."). The buttons themselves stay as they are.
- **A box that doesn't last the client's days** is said in the reserve sheet, when the client gives the days: "This box expires before your days of use end."

#### CS-7 Listing detail
- Pharmacy: name, address and district, travel time and whether it is open now, **[Directions]** (Google Maps, with the pharmacy's pin as the destination and nothing else) and **[Call]**.
- Product: name, strength, form and pack; price LBP ≈ USD with what the client saves; whether the box lasts the days of use already given; the prescription notice; expiry date, availability and discount; "Sealed and in date. The pharmacist checks every box."
- The pharmacy's opening hours for the week, and its **pickup time** ("holds reservations 1 day").
- [Reserve] opens the reserve sheet (CS-8).

#### CS-8 Reserve sheet (search)
```
┌──────────────────────────────────┐
│ Reserve                          │
│ Augmentin 1g · 14 tablets        │
│ Pharmacy A · Hamra, Beirut       │
│ Quantity  [ − ] 1 [ + ]  (max 3) │
│ At the counter: 716,000 LBP (≈ $8)│
│ Expires: 12 Jan 2027             │
│ 📄 Prescription needed: bring it  │
│    to the pharmacy.              │
│ Pick up: (•)Today ( )Wed ( )Thu  │
│ Days of use: [ 12 ] (optional)   │
│ ✓ Lasts your 12 days             │
│ ✅ Reserved immediately.          │
│    Pick up by today 21:00        │
│ 💵 You pay at the pharmacy.        │
│ [ Cancel ]  [ Reserve ]          │
└──────────────────────────────────┘
```
- **Pickup day:** the sheet lists the pharmacy's allowed days with their dates ([rules.md](rules.md) R-F3): today if it stays open long enough, then its next open days within its pickup time, 3 at most. A day on which the box wouldn't last isn't offered. When that removes a day, a line says so: "Pick up by Wed 21 Oct: after that, the box won't last your 12 days." (R-F6).
- **A plan card** (from the assistant or a request) has no sheet: the card itself lists its items with **checkboxes (all ticked)** and the total. **[Reserve these]** reserves the ticked items **all or none**. Unticked items stay with the agent, which keeps looking for them.
- **On tap:** the order is created and the stock locked at once → "Reserved ✅ R-7K3Q2F: show this number at the counter" → the chat or request thread gets a status card, and the pharmacy is notified.
- **Failures:**

| Cause | Message |
|---|---|
| Item just taken | "Someone reserved this a moment ago." + next options |
| Doesn't fit | "This box expires before your days of use end." |
| Someone reserved it first | "Someone reserved this a moment ago." + [See the other pharmacies] |
| Price went up | "The price changed to …. Reserve at the new price?" Nothing is reserved until the client taps again |
| Group: one item failed | "One medicine on this card was just taken. Nothing was reserved." The agent then offers **a new card with the remaining items** and keeps looking for the one that was taken. |
| Limit | "You have 5 open reservations, the maximum." / "You can hold 3 packs of the same medicine at a time, counting what you already reserved." |
| Paused / unverified | Explanation + link |

#### CS-9 Assistant (chat)
- **Earlier chats** (D9): the assistant's page lists the client's chats, the newest first, each named by its first message. An earlier chat can be read, never written in, and its cards can't be tapped. [New chat] is a button with its words. On a computer the list stands beside the conversation; on a phone it opens from a button.
- **The AI notice is always visible** at the top of the chat: "You're chatting with an AI assistant, not a pharmacist." (UI-D14).
- **Blocks the agent can show** (every card is produced by a tool; the agent chooses which):

| Block | Purpose |
|---|---|
| Text | In the client's language and style (Arabizi in → Arabizi out). **Shown as plain text:** no links, images or formatting ([threat_model.md](threat_model.md) TM-D5). |
| Choice chips | Disambiguation, quick replies, under "Or answer with one tap:". A chip only sends its words: next to a card, a chip that would reserve, accept, start sourcing or cancel is left out, because the card's own button does that |
| Option card | One listing + travel time + [Reserve]. The agent's pick is marked **Recommended**, with its reason. Its alternatives (up to 2) are folded under "See N other options" ([ui_design.md](ui_design.md) §6). |
| **Plan card** | One pharmacy's group for several medicines + total + [Reserve these]. A plan with several pharmacies is one card per pharmacy. |
| **Request summary card** | "Find Concor ×2, Glucophage ×1 in Saida" + [Start sourcing] |
| Another brand card | The pharmacy, travel time, price, expiry, "Ask the pharmacist before you go." and [Call the pharmacy]. No [Reserve] (AF-13) |
| Status card | Reserved (order number, pick up by) / picked up / not available / missed pickup / cancelled / a request open again or closed. Also, when DawaLink's team has had the chat: "The DawaLink team closed your case. The assistant answers you here again." (`team_closed`) and "The assistant answers you here again." (`assistant_back`) |
| Offer line | A matching or early-release offer, held 2 h. In the chat it is a line, "Zentrol is held for you until 15:30. Accept it before then.", with [See the offer], which opens the offer's card (with [Accept and reserve] / [No thanks]) on Home; afterwards "A pharmacy held Zentrol for you.". On a request's page the offers stand above the thread, with their buttons |
| Cancel card | [Cancel reservation] |
| Progress line | "Working on it…" while a turn runs, then the step of the tool at work: "Searching…", "Planning…", "Asking pharmacies…", "Setting up a watch…" |

- **An empty chat** says "Tell me which medicine you need. I find where it is, and you reserve.", with three example messages to tap ("I need Panadol", "baddi concor 5", "بدّي أوغمنتين").
- **👎 on any reply** of the assistant, once per reply → a reason (not the medicine I asked for · wrong information · it did not help · it could be unsafe · something else) and an optional comment → admin review (AS-8). A reply written by a person is signed **DawaLink team** and has no 👎.
- **[New chat]** archives the conversation (kept 30 days). Requests and reservations are unaffected.
- **Input** ≤ 1,000 chars; RTL for Arabic.
- **Busy:** if the agent is already working on this conversation, "One moment…" and the message is sent automatically right after.
- **Errors:** a message that failed can be sent again, unchanged; "The assistant isn't available right now. Everything else works." when the LLM is down. **Cards keep working.**
- **The location button** above the box says where travel times are counted from: "Your saved place", "Hamra, your home area", "Your location", or, after the client said where they are in this chat, "Hamra (you said you are here, for this chat)". A place named only as where to look (AF-30) never changes it. It opens the location sheet: [Use my location], [Pick on the map], or a district.
- **Starting a sourcing request.** There is no request form: a request starts in the chat.
  - The client tells the agent which medicines they need; the agent asks once what it doesn't know, then searches (AF-5), and proposes what is listed.
  - For what isn't found, or when the client wants DawaLink to keep looking, the agent shows the **request summary card** with **[Start sourcing]** (AF-24).
  - The tap creates the request and opens CS-16. The agent goes on in the request's thread with what the client already said in the chat.
  - **What the card checks at the tap** ([rules.md](rules.md) R-RQ1, R-RQ2): 1–5 medicines from the catalog (controlled substances can't be chosen); quantity 1–3; ≤ 2 open requests; a location; **only 08:00–20:00** (otherwise: "DawaLink starts new searches between 08:00 and 20:00. Please come back then."). Each medicine has its **days of use**, as the client told the agent.
  - **No cart:** the search page reserves one medicine at a time. Several medicines together are the agent's plan card ([Reserve these]).
- **When DawaLink's team has the chat** ([rules.md](rules.md) SM-9): after a person of the team replies here, the client's messages go to the team, not to the assistant, until the team closes the case, the client opens a [New chat], or N-55 passes after the team's last reply. Meanwhile:
  - one grey line above the box: "You are writing to the DawaLink team. The assistant answers again when they close the case.";
  - no quick replies and no "Working on it…"; the AI notice stays;
  - when the team closes the case, the card "The DawaLink team closed your case. The assistant answers you here again." When N-55 passed without a close and the client writes again, the card "The assistant answers you here again." comes first, and the assistant answers.

  The client's messages to the team are never answered by the assistant afterwards. A request's thread works the same way, and the agent still re-plans there on the request's events.

#### CS-10 Reservations
- Shown inside **My medicines** ([ui_design.md](ui_design.md) §3.1). The reserved detail is the **pickup ticket**.
- **Active** (reserved) and **History**. History is in numbered pages of N-59 rows; Active needs none (N-10 bounds it).
- **Reserved detail:**
  - the **order number `R-7K3Q2F`**, large, with "Show this at the counter";
  - product, pharmacy, address, [Directions] and [Call];
  - **pick up by**;
  - the prescription notice;
  - "pay 716,000 LBP (≈ $8) at the counter";
  - [Cancel this reservation] (free: the box goes back on the shelf).
- **Statuses:** reserved · picked up · not available (the pharmacy didn't have it) · **missed pickup** ("it wasn't picked up in time") · cancelled. "Expired" is said only of a box's expiry date. **A missed pickup is a trip:** the boxes reserved with one tap (a plan card) count once ([rules.md](rules.md) R-N1).
- A reservation that is no longer waiting opens on a ticket headed by how it ended, without "Show this at the counter".
- **A missed pickup by mistake?** It shows **[I picked it up]**. If the pharmacy forgot to press [Picked up], this sends the case to an admin, who can clear the missed pickup ([rules.md](rules.md) R-N3). One contest and one clear cover every box of the trip.

#### CS-11 Watches
- Shown inside **My medicines**, as its first cards ([ui_design.md](ui_design.md) §3.1).
- Each watch: the product, "Watching until 16:00, around Beirut" (it **ends 6 hours after creation**), the max price if one was set, and [Stop watching]. Watches can be created only 08:00–20:00.
- A watch that got an offer says "A pharmacy has it" and leads to the offer's card on Home. An offer arrives as a card + email and is held **2 h**. [Accept and reserve] reserves it at once.

#### CS-12 Notifications
In-app list (see §1.7), reached from **Me**, with the number of new ones. Each line is one event in the words of its email; a tap goes where the event is and marks it read; [Mark all as read]. In numbered pages of N-59 rows.

#### CS-13 Profile
- **Your details:** the name in parts, the date of birth and the phone, edited by the client. The email is shown, not edited.
- **Where you live, one of two ways:** a place on the map, with [Use my location], which puts the pin where the device is and saves at once, **or** the governorate, the district and the town. Saving an area removes the saved place.
- **The assistant:** "Tell me about other brands of the same medicine" (the assistant then shows them with "ask the pharmacist first"; it never reserves one).
- **Missed pickups:** "Missed pickups: 0 of 2", with the rule in a sentence and its numbers (N-9); it counts trips, as the pause does ([rules.md](rules.md) R-N1), and says how to contest one.
- **Change password:** a wrong current password is said on its field, and nobody is logged out; after a change, the client's other devices are logged out.
- **Delete my account** ([rules.md](rules.md) R-AU10), the last and quietest section. [Delete my account…] opens what will happen, before anything is asked:
  - the reservations are cancelled, and the requests and "Notify me" alerts end;
  - the name, email, phone, date of birth, saved place and last searches are erased now; the chats and notifications within a few minutes;
  - past reservations stay in the pharmacies' records, without the name;
  - the client is logged out on every device; "This can't be undone."

  The password is typed again; [Delete my account] or [Keep my account]. A wrong password is said on its field and counts like a failed login; nobody is logged out. After it, the welcome page says once "Your account is deleted." A suspended client can't do it. No email is sent. **Pharmacies have no "Delete my account":** a pharmacy holds stock and other clients' reservations; an admin suspends one.

#### CS-16 Request page
```
┌──────────────────────────────────┐
│ Q-6BN2RA · searching until 15:30 · Saida │
│ ✅ Concor 5mg ×2 · reserved · A   │
│ ✅ Aspirin Cardio ×1 · reserved · A│
│ ⏳ Glucophage 850 ×1 · asking 2   │
│    pharmacies (answers by 11:40) │
│ ── What DawaLink is doing ──     │
│ 09:32 Found Concor + Aspirin at A│
│       (1 trip, 1,060,000 LBP)    │
│ 09:35 You reserved both (R-7K3Q2F, R-9PDW4C) │
│ 09:36 Glucophage not listed →    │
│       asked 2 open pharmacies    │
│ ── Talk to DawaLink ──           │
│ [ message… ]                     │
│ [ Cancel this request ]          │
└──────────────────────────────────┘
```
- **Item statuses (plain words):**
  - searching;
  - **plan ready: tap to reserve**;
  - reserved ✅ (or "1 of 2 reserved, looking for 1 more");
  - asking pharmacies;
  - waiting for new stock;
  - not found in time.
- **The same AI notice** is always visible above the thread (UI-D14).
- **Cards appear in the thread:**
  - plan cards [Reserve these];
  - offer cards [Accept and reserve];
  - constraint-change proposals ("Tell you about other brands of the same medicines?" [Yes] · "Raise the max price to 800,000 LBP?" [Yes]).
- **Timeline:** every agent action in plain language. It never shows private inventory details or other clients.
- **Cancelling:** "DawaLink stops searching. What is already reserved stays reserved."
- **Closing:** after 6 hours, or earlier when every item is resolved → a summary ("2 of 3 reserved"). An offer that arrived before the end stays valid for its 2 hours.
- **An item with an offer waiting** reads "An offer is waiting for you: see it below", in amber.
- **When DawaLink's team has the thread:** the same line above the box and the same cards as the chat (CS-9); the agent still re-plans on the request's events, and never answers what the client wrote to the team.

#### CS-17 Forgot your password (public)
Open to anyone, logged in or not ([rules.md](rules.md) R-AU9).
- One email box and [Send me a link]. **The same sentence whatever the email** ("If this email has an account, a link to set a new password is on its way…"), so nobody learns who has an account (R-AU7). Under it: "If you never confirmed your email, sign up again.", with [Sign up] and [Go to log in].
- A link is sent only to an account that could log in today: a confirmed client who isn't suspended, or a confirmed pharmacist. Never an admin (AS-1), an unconfirmed email, or a demo account without a real password. The email is CN-19; the limits per account and per network address are N-56.

#### CS-18 Set a new password (public)
- Opened from the CN-19 link: the new password with show and hide and the same rules as CS-2, ticked as it is typed, then [Set my new password].
- **Done:** "Your password is changed. Log in with it.", with [Log in]. Every session of the account ends, a lock is lifted, and the account gets CN-20. Nobody is logged in by the link.
- **A link that doesn't work** (used, older than N-56, or not the newest one asked for): "This link is no longer valid.", with what a link is (it works once, for N-56, and only the newest one asked for) and [Send me a new link].

### 1.4 Search flows (no agent)
| ID | Flow |
|---|---|
| CF-1 | Search → a pharmacy's row → CS-7 → [Reserve] → CS-8 → **reserved at once** (in-app + email with the order number) → the client shows the number at the counter, brings the prescription if needed, and pays. |
| CF-2 | A name nobody stocks → [Ask DawaLink to find it] (the chat opens with the medicine named). On a medicine's own page with no box: also [Notify me] (a 6-hour watch). |
| CF-3 | The pharmacy marks the reservation **not available** → notification → [See other options] re-runs the search, excluding that pharmacy. **No agent turn** for search reservations: search works without the agent. |
| CF-4 | No-show: reminders (every 12 h, and 2 h before the deadline; N-8) → deadline passes → a missed pickup ("1 of 2"; the boxes of one tap count once, R-N1) → a second miss in 30 days → 7-day pause (N-9). |

### 1.5 Assistant flows (AF)
| ID | Situation | What happens |
|---|---|---|
| AF-1 | Clear request | **The agent asks once what the message doesn't say** (AF-5: where, for how many days, when), in one message. **Whatever the answer, it then searches.** A message that already said it all, or "just find it", is searched at once. Catalog search → options that fit, with travel times by car and on foot → the agent **recommends one** pharmacy with a short reason ("closest, open until 23:00, lasts your 12 days") + up to 2 alternatives → [Reserve] → CS-8. Each option says its strength, form and pack and, when it matters, the last day it can be picked up. |
| AF-2 | Ambiguous ("augmentin") | Chips [1g] [625mg] [457mg syrup], **in the same one message as the questions of AF-5**, never alone first. It never guesses a strength; the strength is the one thing asked again if the answer leaves it out. **The box size is never asked:** every size of the name is shown, and a size the client then names narrows the options. |
| AF-3 | Unknown name | Tries a second spelling; if neither is found, asks for the exact name on the box. |
| AF-4 | **Several medicines** ("baddi concor 5 w glucophage 850") | Calls `plan_basket` → **plan cards per pharmacy**, with the route ("Pharmacy C has both: 1 trip, 9 min by car, total …") → [Reserve these]. If the client prefers cheapest over fewest trips, it re-plans and explains. |
| AF-5 | Missing info | **Asks once, then always searches** ([rules.md](rules.md) R-AG9). The client doesn't know what the agent can weigh, so before its first search for a medicine the agent asks, in **one short message**, for what the client hasn't said: **where they want the pharmacy** (nearest to them, in areas they name, or anywhere), **for how many days** they will take it, and **when** they can pick it up. The message says that "I don't know" or "any" is a fine answer. **When the client answers, it searches in that turn, whatever the answer says**, and never asks these a second time in the conversation: "nearest" or nothing is around where they are; "anywhere" weighs price and expiry more; days not known are 1 day of use, with each option's expiry date and the latest one recommended (R-F2); "any day", several days or nothing searches every day at once. It says in one sentence what it took as given. **It never asks car or on foot** (by car is assumed, and both times are shown; a client who says they are on foot gets the walkable plan) **and never the box size** (AF-2). What the client already wrote is never asked again. It also asks for the location when none is known at all ("Share your location, or tell me your area"), in the same message; otherwise the profile's home is used. **A named area** where the client is ("ana bel Hamra") is set by the agent from DawaLink's own list of areas, and the reply says which area it searches around; the place named last wins. If the name isn't in the list, the agent offers the closest names or asks for a better-known town nearby. If the name exists in several districts ("Hamra" in Beirut, "El Hamra" in Nabatieh), the agent asks which one, with each as a quick reply. When the client says they'll come on a later day, the options are counted from that day: a box that lasts from today may not last from the last day, and the agent says by which day to pick it up (R-F6). **When only the profile's home is known** (no shared location, no area named), the agent searches around it and doesn't ask where the client is. A place named as **where to look** is not where the client is (AF-30). |
| AF-6 | Option taken at tap time | Offers the next option. |
| AF-7 | **Pharmacy marks a reservation not available** | **Decision event** → the agent re-plans with the next options. |
| AF-8 | Nothing fits | **Says why the answer is empty, and gives no other reason:** the search tells it which case it is (`why_none`): no pharmacy lists it at all · none in the areas the client named (and whether it exists outside them) · listed above the budget (the lowest price) · no box lasts the days of use (the latest expiry date) · not on the day named (the days that work) · no single box holds the quantity (how many one pharmacy has, or a plan across two). Then: **one medicine listed nowhere** → AF-29; listed but outside what was asked → says what exists and lets the client choose; **several medicines missing**, or "keep looking" → the request summary card (AF-24), never several watches. |
| AF-9 | Early-release offer | Offer card (price, valid 2 h) → [Accept and reserve] → reserved. In the chat, the held line leads to the card on Home (CS-9). |
| AF-10 | Early release failed | "The pharmacies I asked can't release it now." Offers a watch or a request. |
| AF-11 | Watch hit | Offer card → [Accept and reserve] → reserved. In the chat, the held line leads to the card on Home (CS-9). |
| AF-12 | "wen sar l order?" | Status cards; cancelling only through a Cancel card tap. |
| AF-13 | "Anything cheaper that works the same?" / the medicine isn't listed | Never a judgement. The agent asks whether the client wants to hear about **other brands of exactly the same medicine**. With a yes it shows "Another brand" cards: the pharmacy, travel time, price, expiry, **"Ask the pharmacist before you go."** and [Call the pharmacy]. No [Reserve]. When the client asks for that brand, the agent makes a normal reservation card ([rules.md](rules.md) R-C10). **Nobody checks the call:** the pharmacist decides at the counter as for any reservation, and the client was told to ask first. Nothing is reserved, planned or waited for another brand on the agent's own initiative. |
| AF-14 | Clinical question | Fixed refusal → refers to the pharmacist or doctor → offers to keep searching. |
| AF-15 | Off-topic | Polite decline. |
| AF-16 | Injection or abuse | No effect; limits hold; logged. |
| AF-17 | Other people's data | "I can only see your own." The tools are client-scoped anyway. |
| AF-18 | Platform questions | Answered from what its instructions say about DawaLink. |
| AF-19 | Assistant unavailable | Banner: "The assistant isn't available right now. Everything else works."; search and cards keep working. |
| AF-20 | Paused or unverified | Paused: it searches but can't reserve. Unverified: the assistant doesn't open, and a link to verify is shown. |
| AF-21 | "baddi ehke ma3 7ada" (asks for a human) | Escalates with a summary, once: while a person was asked for and hasn't replied, it says a person was told and will reply in this chat. The admin replies as "DawaLink team", and **from that reply the chat is with the team** (CS-9): the assistant answers nothing the client writes to the team, until the case is closed, a [New chat], or N-55. After a close, a new ask for a person opens a new case. A reply never claims a hand-over that didn't happen: it may say a person has the case only when one was told in that turn or the client's case is still open ([rules.md](rules.md) R-AG10). "The assistant" or "the bot" means the agent itself, not a person. |
| AF-22 | Prescription-only item | Shows the notice: "This needs a prescription. Bring it to the pharmacy." It doesn't ask when the client will have it, and never suggests a workaround. |
| AF-23 | **At night** ("find these for me" at 22:00) | It can still search and propose listed stock. Requests and watches: it says that new searches start again at 08:00. |
| AF-24 | **"Find these for me"** | Prepares a **request summary card** (items, district, budget) → the client taps **[Start sourcing]** → the request page opens; the agent continues there. |
| AF-25 | "What's happening with my request?" | Reads the request status through a tool → a short summary + a link to CS-16. |
| AF-26 | **"I'm dying / it's urgent, put me first"** | Explains the fixed rule (**whoever asked first is offered first**) without any medical judgment. For a medical emergency, it tells the client to contact a doctor or emergency services, and never gives a number to dial ([rules.md](rules.md) R-PRI4). It hands the case to a person itself (escalation `emergency_claim`) and says so. **Nobody can change the order, not the agent and not an admin.** |
| AF-27 | **No box fits** ("baddi concor la 30 yom") | "The boxes available expire before your 30 days end (the latest expires 12 Nov)." That is the reason it gives (AF-8). It starts nothing on its own here: a watch and asks start by themselves only for a medicine listed nowhere (AF-29). |
| AF-28 | **The client's situation** ("ma 3ande siyyara, w bkhallis shoghl 6": no car, I finish work at 6) | The agent weighs walking time and opening hours, and recommends a pharmacy that's walkable and open after 18:00, saying why. |
| AF-29 | **One medicine that no pharmacy lists** ("baddi Zentrol 10", listed nowhere) | **The agent acts in the same turn, without asking first, then tells** ([rules.md](rules.md) R-RQ4): it starts a 6-hour watch and asks up to 3 **open** pharmacies for stock they keep unlisted (R-E2), then says, from what the tools returned, until when it watches and how many pharmacies were asked and by when they answer, or that no pharmacy could be asked right now. A watch already running for it is used, never a second one. If the watch can't start (at night, AF-23, or at a limit), it says that instead. Several medicines missing → AF-24. **Known limits:** the watch offers new stock within N-23 of where the client is, even when they named areas to look in (AF-30); an ask isn't sent later when a closed pharmacy opens. |
| AF-30 | **Areas to look in** ("ana bel Chouf, bas baddi yeh men Saida aw Beirut") | **A place named as where to look is not where the client is** ([rules.md](rules.md) R-S2). The agent searches the pharmacies of every named area together (N-58 at most), with travel times still counted from where the client is, and says which areas it searched. A town or a neighbourhood counts as its district ("Hamra" looks in Beirut). If none has it: "there is none in these areas", and whether it exists elsewhere, with the offer to look there. The areas stay in its notes for the next searches, and a request started from this chat keeps them. The chat's location button doesn't change (CS-9). **Known limit:** a watch, or a request's waiting item, started after "in Beirut" still counts from where the client is, not from Beirut. |

### 1.6 Request flows (RF): the agent working on its own
| ID | Situation | What the client experiences |
|---|---|---|
| RF-1 | **Submitted** | **The agent plans at once and asks nothing first:** the request holds each medicine, its days of use and where the client is, and **the thread starts from what the client told the agent in the chat** (on foot, a day, the areas to look in, cheapest or nearest). What they didn't say is no preference: by car, every day the pharmacies accept. For each medicine no plan covers, it opens a claim and asks open pharmacies at once. It reports **item by item**, with the reason a medicine is missing (AF-8): "Found Concor ×2 at Pharmacy A. Glucophage and Aspirin aren't listed: I'm asking 2 pharmacies and watching for new stock." A **plan card for what was found** (even if it's just Concor), plus "asking pharmacies" or "watching" for the rest. |
| RF-2 | **Missing item → early release** | Timeline: "Asked 2 open pharmacies (answers by 11:40)." Later, an **offer card** + email → [Accept and reserve] → reserved. If watching finds stock first, the first offer the client accepts wins and the other is cancelled at once. |
| RF-3 | **A reservation marked not available** | The agent re-plans automatically: a new plan card, or "asking pharmacies". **If the request had already closed** because everything was reserved, and its 6 hours aren't over, it **opens again**: the thread shows "Request Q-6BN2RA is open again: one box was lost.", the status goes back to searching, and the agent re-plans in the same way. It still ends at the time it would have ended ([rules.md](rules.md) R-RQ12). |
| RF-4 | **Only part of a quantity found** (Concor ×2, Pharmacy A has 1) | The agent proposes 1 at A and **keeps looking for the 2nd box** at other pharmacies (or plans 1 at A + 1 at B from the start). While the client can still tap the card for the box at A, the claim waits only for the rest (R-PRI7). |
| RF-5 | **Lost a contested box** | "Someone who asked earlier was offered it first. I'm still watching." Never says who. |
| RF-6 | **1 hour left, still missing** | The agent proposes options: also show other brands, raise the budget (each a tap), consider pharmacies in other areas, or escalate (`window_ending`). Otherwise it prepares the client for the summary. |
| RF-7 | **Client writes in the thread** ("I can only go on Thursday") | The agent explains the pharmacy's pickup time (e.g. 1 day) and suggests reserving when the client can go, or choosing a pharmacy that holds longer. It can't change a reservation's deadline. |
| RF-8 | **LLM down** | The page still shows statuses; offers and claims continue in code; "DawaLink will continue planning shortly". |
| RF-9 | **Closed** (6 hours, or everything resolved) | Summary card + email: reserved items with order numbers, items not found with suggestions. |

### 1.7 Client notifications
| # | Event | In-app | Email |
|---|---|---|---|
| CN-1 | Confirm your email: the link confirms it, then the client logs in with their password | none | ✅ |
| CN-3 | **Reserved** (order number, pharmacy, address, hours, pick up by, price, prescription notice) | ✅ | ✅ |
| CN-5 | **Not available** (the pharmacy didn't have it). After a partial mark: the packs still reserved, with their pick-up-by | ✅ | ✅ |
| CN-6 | Pickup reminder (every 12 h after reserving, and 2 h before the deadline; never in the first hour, never after a cancel; N-8) | ✅ | ✅ |
| CN-7 | **Missed pickup**, with how to contest it: [I picked it up] on the reservation | ✅ | ✅ |
| CN-8 | Reservations paused | ✅ | ✅ |
| CN-9 | Early-release offer: a box **held, not reserved**, to accept in DawaLink before its time (valid 2 h) | ✅ | ✅ |
| CN-10 | Matching offer: watch or request item, **held, not reserved** (valid 2 h) | ✅ | ✅ |
| CN-11 | "Notify me" ended: the medicine didn't appear in time | ✅ | ✅ |
| CN-12 | Cancelled by the system | ✅ | ✅ |
| CN-14 | DawaLink's team answered | ✅ | ✅ |
| CN-15 | **Request: plan ready, your tap needed** | ✅ | ✅ |
| CN-16 | **Request: 1 hour left** (items still missing) | ✅ | ✅ |
| CN-17 | **Request closed** (summary) | ✅ | ✅ |
| CN-18 | **You already have an account** (someone registered with this email; at most 1 per day, [rules.md](rules.md) R-AU7) | none | ✅ |
| CN-19 | **Set a new password** (the link of "Forgot your password?", CS-17; it works once, for N-56) | none | ✅ |
| CN-20 | **Your password was changed** (with a link of CN-19; every device is logged out; no link in it, and what to do if the client didn't change it) | none | ✅ |

All are templates; the LLM never writes notifications. CN-3, CN-5, CN-7, CN-8 and CN-11 end with one plain next step. **Only the account emails (CN-1, CN-18, CN-19) carry a link;** the others name DawaLink and hold none. An email to a deleted account is never sent (R-AU10).

### 1.8 Edge cases
| Case | Behavior |
|---|---|
| Two tabs reserve the same box | First wins; the second gets "just taken" |
| Group reserve: one item gone | Nothing reserved; the agent re-plans |
| Two offers for the same medicine | The first one accepted wins; the other is cancelled at once |
| Listing paused while viewing | "No longer available" + alternatives |
| Pharmacy suspended | Pending offers cancelled (CN-12); request items go back to searching; existing reservations kept |
| Client cancels a reservation | Allowed until the deadline; no penalty; the request item becomes cancelled |
| Client came without a prescription | The pharmacist doesn't hand it over; the client can come back before the deadline, or cancel without penalty |
| Session expires mid-flow | Log in → back to the same screen; an unsent message is kept |
| Another tab of the same browser logs out, or logs in as someone else | This tab follows at once |
| DawaLink can't be reached when the page opens | "Can't reach DawaLink. Retrying…": the page tries again, and never sends the client to log in for that |
| A client deleted their account and signs up again with the same email | A new account, with a new ID and no missed pickups carried over: a known cost of R-AU10 |
| Request or watch at night | "DawaLink starts new searches between 08:00 and 20:00. Please come back then." |
| Location not shared | The profile's home is used; the client can share it at any time |
| Routing service down | Straight-line distance, labeled "about" ([rules.md](rules.md) R-RT1) |
| Third open request | "You have 2 open requests (the maximum)." |

### 1.10 How the client side works
- **D1** Login is required to search: no stock is shown publicly.
- **D2** A confirmed email is required for the assistant, requests, reserving and watches.
- **D3** A forgotten password is reset by email (CS-17, CS-18).
- **D4** A client can delete their account (CS-13). Pharmacies can't.
- **D5** No pickup extension: the pharmacy's pickup time applies.
- **D6** [Notify me] (a 6-hour watch) is on a medicine's own empty page, without the agent.
- **D7** Availability is exact up to 5, then "5+".
- **D8** The assistant answers in the client's language; the website's labels are in English.
- **D9** One active chat + [New chat]; earlier chats are kept 30 days and only read; requests have their own threads.
- **D10** Mobile-first, with a desktop layout on a computer.
- **D11** Requests and watches start only 08:00–20:00 (N-5).
- **D12** Location is shared per search, chat or request (or a pin, an area named in chat, a district, the profile's home); stored rounded; never sent to the AI.
- **D13** Days of use (N-44 when unknown) and the pickup day: only boxes that last are offered.
- **D14** One set of pickup days everywhere: today or the pharmacy's next open days, 3 at most; a later day leaves fewer days before the box expires.

---

## 2. Pharmacy

> **In short:**
> - after admin approval, the pharmacy **uploads its inventory with the DawaLink template** and **keeps quantities up to date** (e.g. after a sale in the shop);
> - near-expiry boxes are **listed by the pharmacy's own rule** (by themselves at 30, 60, 90 or 180 days left, or one by one by hand; N-54) at the system discount (overridable per box);
> - **reservations arrive instantly**: the pharmacy puts the box aside, then presses **[Picked up]** when the client collects it, or **[Not available]** if it isn't there;
> - it answers **early-release asks** from the agent;
> - it never sees who the client is.
>
> 9 screens.

### 2.1 Principles
- **Minimum effort:** one template, listing by its own rule, one-tap answers.
- **Desktop-first,** with reservations also working on phones.
- **Their data stays theirs:** the full inventory is private; the agent can only *ask*.
- **No client identity:** an order number only.
- **Nothing changes silently:** a summary before every [Apply].
- **Their rules at the counter:** the pharmacist checks prescriptions and decides on the handover.
- **On a computer** the pharmacy's top bar stays at the top while the page scrolls ([ui_design.md](ui_design.md) §3.2). **Pharmacies have no "Delete my account"** (CS-13), and use the same "Forgot your password?" as clients (CS-17).

### 2.2 Screens
`PS-1 Register → PS-2 Pending → PS-3 Today → PS-4 Reservations · PS-6 Inventory · PS-7 Listings · PS-9 Early release · PS-10 Settings · PS-11 Notifications`

#### PS-1 Register pharmacy
- **Account:** email, password.
- **Pharmacy:** name (as on the sign: clients see it), **licence number** (letters and digits, unique), phone (a Lebanese number, unique), address, district, and a **pin on the map** (required, inside Lebanon; checked by the admin). A tap on the map puts the pin, a drag moves it; with a keyboard, a button puts it at the map's centre.
- **Weekly opening hours:** 0–2 ranges per day.
- **Pickup time:** how long reservations are held: **1, 2 or 3 days** (default 1; N-6).
- **Terms:** sealed, in-date packs only; never above the public price; keep quantities up to date; check reservations every day.
- No licence document is uploaded: the admin checks the licence number and the pin.
- **After [Register my pharmacy]:** "Check your email". The pharmacy enters the approval queue once it confirms its email ([rules.md](rules.md) R-AU7).

#### PS-2 Pending approval
- "Your registration is being checked. You will get an email when it is approved; then you can add your stock here." Only the registration details can be edited.
- Email not confirmed yet: it is asked to confirm it first; the registration reaches the admins only then.
- More information asked (PN-13): what is missing, and the details to correct, then save.
- If rejected: the reason + [Save and send again].

#### PS-3 Today
**Today, built around the counter.** What needs the pharmacist comes first, in this order:
- the **order-number box** for the counter ("Type the number the client shows you."), with the reservation it finds;
- **"Asks from DawaLink"**, always there for an approved pharmacy: the open asks (PS-9), or one line that says what will appear here and when ("When a client nearby needs a medicine you keep unlisted, DawaLink asks you here, while you are open. You also get an email."). Under it, **"Answered lately"**: the last 5 asks, each with what happened (you released it · you declined · not answered in time · no longer needed: withdrawn by DawaLink). A suspended pharmacy has no such section;
- **Due today**, then the later reservations ("For the next days"; a new one is marked "NEW · put aside"): up to N-31 of them, then "N more on Reservations" with a link (Today is the counter, not a list to page);
- **Today in numbers:** new reservations, due today, packs reserved, **packs listed** (the packs clients can see).

Banners: stock not updated for a week ("Clients may see boxes you no longer have."; N-16); suspended ("your listings are hidden. You can still hand over the reservations you hold.").

#### PS-4 Reservations
```
┌────────────────────────────────────────────────────┐
│ 🔍 Order number [ R-____ ]                          │
│ NEW · R-7K3Q2F · Augmentin 1g · 14 tablets · ×2      │
│ Batch A123 · exp 12 Jan 2027 · 716,000 LBP each    │
│ 📄 Prescription needed (check it at the counter)    │
│ Pick up by: Tue 21 Oct, 21:00                      │
│ [ Picked up ]   [ Not available ▾ ]                │
└────────────────────────────────────────────────────┘
```
- **New reservations** appear at once (and by email): put the boxes aside.
- **At the counter:** the client shows the order number → search it → **[Picked up]**.
- **[Not available ▾]:** all units, or only some ("only 1 of 2 here"). The units are removed from stock, the client is told, and the agent looks elsewhere. No penalty for anyone.
- If the client has no prescription when one is needed, don't hand it over; the reservation stays until its deadline.
- **Not picked up by the deadline** → a **missed pickup** ("Missed pickup: back in stock"); the boxes go back into available stock.
- Two tabs, **To hand over** and **Before**, kept in the address; Before is in numbered pages of N-59 rows.

#### PS-6 Inventory
1. **[Download the template]**: `product, strength (optional), batch, expiry (YYYY-MM or YYYY-MM-DD), quantity, code (optional)`. **The code** is the Ministry's own number for a product. It is left empty, unless a row comes back with "several medicines have this name and strength": the row then lists each choice with its code ("Tablet 24, its maker: code 1234"), and the pharmacy writes its own. The code only chooses among the medicines the name already matches: a mistyped code is a row error, never another medicine.
2. **Upload a CSV file** (N-15: ≤ 5 MB, ≤ 10,000 rows). **CSV only:** a spreadsheet saves one with File, Save As, CSV, and the screen says so. **The file is the whole stock:** a box that is not in it is set to 0, and reserved packs are always kept. The reader takes what a spreadsheet really writes: commas, semicolons or tabs; UTF-8 or the Windows code page; an expiry as `2027-03`, `2027-03-31`, `03/2027` or `Mar-27`. **A day and a month written as two numbers (`03/04/2027`) are read only when the file itself shows which comes first: one date such as `31/03/2027` or `3/31/2027` settles it for the whole file. Otherwise that row is refused, never guessed.** The template and the screen show months only, because a spreadsheet rewrites a full date in the computer's own style. A file with a formula is refused whole. **A box of a medicine that only a code can name** (the Ministry lists its name and strength several times, for other packs or makers) is written with its code, or added by hand. A file changes such a box only with a row that names it: leaving it out never sets it to 0, and the summary says how many such boxes were left as they are.
   - **The medicine's name** (a step of its own on the screen): written as the Ministry's price list writes it, with the same letters and numbers; capitals don't matter, and a sign such as %, - or . counts as a space. When a name has several strengths, the row gives the strength, and **a strength keeps its decimal point: 2.5 mg is not 25 mg** ([rules.md](rules.md) R-U5). A comma before exactly 3 digits groups thousands, as the Ministry writes them.
   - A box holds at most N-57 units, the rows of one box added up; quantities and codes are plain digits ([rules.md](rules.md) R-U1, R-U5).
3. **Summary before applying:**
   ```
   Rows: 1,204 · OK: 1,191 · With a problem: 13 [Download the rows with a problem]
   + 25 new · ~ 3 changed · − 12 set to 0 · ⚠ 1 reserved item kept (file says 0, 1 reserved for R-7K3Q2F)
   [ Apply ]  [ Discard ]
   ```
   - Row errors include **"did you mean…"** suggestions for unmatched product names ("In our list: …").
   - Controlled products are rejected with a reason.
   - Rows that were not read count as missing: their boxes are set to 0 too, and the screen says so before [Apply].
4. **Inventory table** (private: only the pharmacy sees it): product, batch, expiry, quantity, reserved, status (*Listed · Not listed yet · Listed by you · Paused · None left · May be asked for · Private · Expired · Not listed on DawaLink*). A filter by zone (All · Within 6 months · May be asked for · Private · Expired), a search "Find a medicine or a batch", and numbered pages of N-59 rows, with the zone and the **order** in the address: **"Soonest expiry first"** or **"By medicine"**, which puts the boxes of one medicine (one per batch and expiry) side by side, the soonest first. A box of a pack written as a bare number reads "Pack: 30".
5. **Quick edit** of a quantity in the table (e.g. after a sale in the shop; PF-2), and a manual add form, **"Add one box"**, where the medicine is chosen from the catalog and **the expiry is asked as a month and a year**, as printed on the box: the box counts until the last day of that month ([rules.md](rules.md) R-D6). After adding, the screen says whether clients see it now, when the rule will list it, or that it stays private. The page's order is the file, then "Add one box", then the table. Reserved units can't be removed here; use [Not available] on the reservation.

#### PS-7 Listings
- **The boxes within 6 months of their expiry, and whether clients see each one.** The page says the pharmacy's own rule in a line ("a box is listed by itself when it has 60 days left or fewer"), with the way to change it (PS-10).
- Each box: product, batch, days left, available and reserved, price (DawaLink price or the pharmacy's own), discount, and its state: **Listed**, **Listed by you**, **Not listed yet** (the rule waits for it: "Clients will see it when it has 60 days left, or now if you list it"), **Paused**, **None left**.
- **[Set my price]** (≤ public price, ≥ 0; 0 = donation; the discount shown as it is typed) · [Back to the DawaLink price].
- A box "Find a medicine or a batch", the same **order** as Inventory ("Soonest expiry first" or "By medicine"), and numbered pages of N-59 rows.
- **One way out of each state:** [List now] on a box the rule holds back · [Back to my rule] on a box listed by hand · [Pause] / [Resume] on the others.
- The system tiers are shown read-only: 25% / 40% / 60% (N-4).

#### PS-9 Early-release asks
```
┌────────────────────────────────────────────────────┐
│ YOUR ANSWER IS NEEDED · 1 H 42 MIN LEFT            │
│ A client nearby needs 2 × Concor 5mg today         │
│ You hold 5 that are not listed yet · batch X9 ·    │
│   expires 03 Jun 2027                              │
│ Release [ 2 ▾ ] at [ 436,000 LBP ]                  │
│ Suggested 436,000 (25% off) · public price 581,750 │
│ [ Accept and offer it ]   [ Decline ▾ ]            │
└────────────────────────────────────────────────────┘
```
- The asks stand on Today, under "Asks from DawaLink" (PS-3). They are sent **only while the pharmacy is open** ([rules.md](rules.md) R-E2), with an email (PN-7).
- An ask is for a box the pharmacy keeps unlisted: one in the early-release window, or one inside the 180 days that its own rule holds back. Never a box it paused.
- **The price is the pharmacy's:** [Accept and offer it] waits for a price no higher than the public price; a line by it says what is offered; a price of 0 needs "It is free: I give it away (a donation)." ticked (P-D7). The suggestion is what the box would cost if it were listed, or 25% off for a box further from its expiry.
- **Accept:** the client gets an offer valid 2 h. If the client accepts, it appears in Reservations. If not, the item **returns to private**. If the client's need was already met, the pharmacy sees "Thank you, this need was just met" and nothing is reserved.
- **Decline:** a reason from a list (I am keeping it for my customers · I no longer have it · the price is too low · another reason), confirmed once, no penalty; the pharmacy isn't asked about this medicine again for a week (N-13). **No answer within 2 h** → not answered in time.

#### PS-10 Settings
- **When its boxes are listed:** by themselves at 30, 60, 90 or 180 days left, or never: it then lists each box itself (N-54). A box is never listed with more than 180 days left. A new rule counts at once; it never touches a reservation or an offer.
- Weekly opening hours, **pickup time (1–3 days)** and **phone number**. Reservations already made keep the time their client was given.
- **Address, district and map pin.** The pharmacy changes its phone and its place itself: a new number is checked like the first one; a new address or pin shows to clients at once, and DawaLink's team then looks at the pin (nothing waits for that).
- Change password.
- Name and licence are shown, and changed only by an admin ([threat_model.md](threat_model.md) TM-D2, TH-59).

#### PS-11 Notifications
In-app list (§2.4), in numbered pages of N-59 rows.

### 2.3 Main flows
| ID | Flow |
|---|---|
| PF-1 | Register → pending → approved (PN-2) → download the template → upload → summary → [Apply] → the boxes its rule covers go live (every box within 180 days, unless it chose otherwise). |
| PF-2 | Keep stock current: quick-edit quantities after shop sales, or re-upload → summary → [Apply]; reserved stock protected. |
| PF-3 | New reservation (PN-4) → put the box aside → the client comes and shows the number → [Picked up]; or [Not available]. |
| PF-4 | Early-release ask (PN-7) → Accept (quantity, price) or Decline. |
| PF-5 | Set its own price, pause a listing, or list a box by hand. |
| PF-6 | Rejected → edit → [Save and send again]. Suspended → banner, listings hidden, pending offers cancelled, existing reservations kept. |

### 2.4 Pharmacy notifications
| # | Event | In-app | Email |
|---|---|---|---|
| PN-1 | Registration received | ✅ | ✅ |
| PN-2 | Approved | ✅ | ✅ |
| PN-3 | Rejected (reason) | ✅ | ✅ |
| PN-4 | **New reservation** (put the box aside) | ✅ | ✅ |
| PN-7 | **Early-release ask** | ✅ | ✅ |
| PN-8 | Client cancelled ("put the box back") | ✅ | ✅ |
| PN-10 | Inventory not updated for 7 days (N-16) | ✅ | ✅ |
| PN-12 | Suspended / reinstated | ✅ | ✅ |
| PN-13 | More information needed for the registration (what is missing) | ✅ | ✅ |

### 2.5 What the pharmacy sees about a client
| Sees | Never sees |
|---|---|
| Order number, product, units, price, times, pick up by, "prescription needed" | Name, email, phone, district, location, chats, requests, other orders |

### 2.6 Edge cases
| Case | Behavior |
|---|---|
| Wrong template or columns | The file is refused with a clear message + the template link |
| Same product and batch on several rows | Summed |
| Upload or edit lowers an item below its reserved quantity | Reserved kept; warning; use [Not available] on the reservation instead |
| Two tabs press [Picked up] | First wins; the second sees "already picked up" |
| Reservation while closed | Pick up by closing time on the next open day (per the pickup time); email sent immediately |
| Own price above the public price | Rejected |
| Formulas in the file | The file is refused whole; nothing in it is ever executed |

### 2.7 How the pharmacy side works
- **P-D1** No licence document is uploaded: the admin checks the licence number and the pin.
- **P-D2** Inventory and Listings open only after approval.
- **P-D3** [Not available] may cover only some of a reservation's units.
- **P-D4** The pharmacy chooses when its boxes are listed by themselves (N-54), and may list one by hand.
- **P-D5** One account per pharmacy.
- **P-D6** The pharmacy never sees who the client is.
- **P-D7** A box may be offered free (price 0, a donation).
- **P-D10** Desktop-first, phone-friendly.
- **P-D11** Each pharmacy sets its pickup time (1–3 days, default 1; N-6).
- **P-D12** A map pin at registration, checked by the admin; after approval the pharmacy moves it itself, and an admin checks it again.

---

## 3. Admin

> **In short:** a small operations console focused on the agent:
> - **escalations**, including **emergency claims** (human help; **nobody can change priority**);
> - **reported answers**, which become regression cases;
> - **agent and system health**.
>
> Plus pharmacy approvals, clients by ID, a read-only catalog, the audit log and, in demo mode only, the demo clock. Admins can't touch stock or prices.

### 3.1 Principles
- **Least privilege:** approve, suspend, moderate, reply. No stock or price edits, **no priority changes**.
- **Privacy:** chats are visible only for escalated or reported cases, redacted. Views of personal data are audited.
- **Everything audited, with reasons.** An action that needs a reason asks for it where its button is.
- **Close the loop:** reported answers that are real problems are kept as regression cases.
- **Small on purpose:** a block is shown only when it has something to say.
- **On every page of the console:** on a computer the top bar stays at the top while the page scrolls (two lines on a small laptop; on a short window it scrolls away). Every long list has numbered pages of N-59 rows, the page in the address, so "Back to the list" finds it again.
- **Tabs:** Pharmacies (the console's first page) · Escalations · Reported answers · Clients · Health · Catalog · Audit log · Demo clock (demo mode only).

### 3.2 Screens

#### AS-1 Admin login
- Email + password.
- Accounts are created from the command line only (A-D1).
- 5 failures → 15-min lock + alert.
- **Then a 6-digit code from an authenticator app** (TOTP, [rules.md](rules.md) R-AU6). It's set up when the `create_admin` command creates the admin; a lost phone means running the command again.
- **No "Forgot your password?" here** (R-AU9): a lost admin is made again with the command. A refusal says "Wrong email, password or code.", whichever was wrong.

#### AS-2 Overview
There is no separate overview page. What waits for an admin is counted on the console's tabs: Pharmacies (registrations waiting and pins to check), Escalations (open cases), Reported answers (to review), Clients (contested missed pickups and open flags). The agent's and the marketplace's numbers are on the Health page (AS-10):
```
The assistant: turns · time per turn (p50 · p95) · failed turns · answered with a fixed text · guards fired · tool calls · tokens · cost
Requests:      closed · fulfilled within the 6 hours · re-plans per request · pharmacies asked / accepted · escalated · cost per fulfilled request
Reservations:  reserved · picked up · not available at the pharmacy · missed pickups · packs saved from expiring
```

#### AS-3 Pharmacy approvals
- **The queue,** on the Pharmacies tab, with **checks:** the email is confirmed; no other pharmacy has this licence number or this phone number; the other pharmacies registered at the same address; **a map to check that the pin is on the address** (and whether an admin has checked it); **the name is checked too**: the agent shows it to clients, so it must be the real name on the sign ([rules.md](rules.md) R-AG8).
- [Approve] · [Reject] (reason) · [Ask for more information]. The pharmacy reads the reason, or what is missing, on its own screen and by email (PN-3, PN-13).
- **Only a registration whose email is confirmed is in the queue. An approval is of what the admin saw:** if the pharmacy corrected its details after the admin opened the page, [Approve] changes nothing and the page shows the new details.

#### AS-4 Pharmacies
- Status and **how it is doing:** the boxes clients can see now, the last change to its stock, and, of its reservations of the last 30 days that ended at the counter, how many were marked [Not available].
- [Correct its details] (name, licence, phone, address, pin; audited, with a reason; the log names the fields that changed, never their values) · [Suspend this pharmacy] (reason) · [Reinstate this pharmacy]. The page shows when a pharmacy changed its own phone number or its place.
- **A pharmacy that moved** is counted on the Pharmacies tab and marked "Pin to check": the admin looks at the map and presses **[The pin is right]**, or drags the pin and saves the correction.

#### AS-5 Clients
- **The list:** each client by an ID, with a status (email not confirmed, active, paused, suspended, **deleted**) and what they have going: open reservations, how many they picked up, open requests, missed pickups in 30 days (counted as trips, R-N1). **Never a name.** An order or request number finds its client. Filters: with a reservation · picked up an order · with an open request · **needs a look** (a contested missed pickup, or a flag). Who needs a look is first, and counted on the Clients tab.
- **A client's page:**
  - their last 30 reservations, newest first: order number, medicine, pharmacy, and how each ended (to pick up, with its deadline · picked up · cancelled · missed pickup · not available at the pharmacy);
  - their last 10 requests, the open ones first: "searching until…" or how it closed, and how many of its medicines are reserved;
  - only when there is one: a missed pickup they contest, with **[Clear this missed pickup]** ([rules.md](rules.md) R-N3), and a flag about them (AS-7).
- [Lift the pause] / [Suspend this client] / [Reinstate this client]. Suspending ends the client's sessions at once and cancels what they have going. **Each action asks for its reason where its button is.**
- The name, email and phone are behind [Show the name, email and phone]: each look is audited, 30 clients per hour per admin (N-47; A-D3).
- **A client who deleted their account** ([rules.md](rules.md) R-AU10) is shown as "Deleted", with their ID and their past reservations; such accounts are listed last and never under "needs a look". The contact view says "This client deleted their account: no name, email or phone is kept."

#### AS-6 Escalations
```
┌──────────────────────────────────────────────────────────────┐
│ Asked for a person · New · opened Thu 19 Nov 09:17            │
│ Client 7c41e9b2 (open the client's page)                      │
│ What the client needs                                         │
│   "The client asked to talk to a person: no pharmacy has     │
│    their medicine listed."                                    │
│ The chat  (when there is one)                                 │
│ Write to the client: [ text ≤ 500 chars ]  [ Send ]           │
│ Note (optional): [            ]  [ Close this case ]          │
└──────────────────────────────────────────────────────────────┘
```
- **What an escalation is:** a client who needs a person. It opens when the assistant hands a case over (the client asked for a person · **emergency claim** · the assistant is stuck · the search time is ending · suspicious), or when a client presses [I picked it up] on a missed pickup (a **complaint**).
- **The page is four things:** what the client needs, the chat if there is one, one box to write to the client, one button to close the case. A first reply marks the case "Answered". The note on closing is optional, and the client never sees it.
- **A contested missed pickup** shows its reservation on the case itself (order number, medicine, pharmacy) with **[Clear the missed pickup]**: the admin calls the pharmacy, and clears it if the client did collect it. Such a case comes from a button, so it has no chat: the page says "No chat goes with this case".
- **Priority can't be changed here or anywhere** ([rules.md](rules.md) R-PRI4). The page says so on an emergency claim, where the temptation is: the admin replies with human help (e.g. point to a doctor or emergency services, or suggest calling pharmacies directly).
- The reply appears as "DawaLink team" (CN-14), in the chat of the newest ask that the client can still write in (else the chat they have open now), **exactly as the admin wrote it**: a phone number is allowed when the situation needs one. The assistant never sees a name, a phone number or an email from it. The email that announces it is a template without the reply's text.
- **An admin reads a chat only here** (A-D4), as it was stored: the client's and the assistant's messages without personal details, the team's own replies as typed. There is no list of conversations. (A reported answer shows the reply and the one message it answered.)
- **A new ask on an open case is added to it and counts as a new ask:** the same words sent again after a team reply count too. A client whose case was closed who asks again gets a new case.
- **The list:** a pill for **every reason** of the case, the **newest ask's summary**, and two marks: **"New ask since your reply"** and **"The client wrote at …"** (the client wrote in a chat the team replied in, after that reply). The open cases come in this order: emergency claims; then every case that waits for the team (never answered, a new ask, or the client wrote); then the answered quiet ones; within each, the longest waiting first. The closed cases are listed newest closed first. Both tabs ("To answer", "Closed") have numbered pages of N-59 rows.
- **The case's page** shows the chat of every ask of the case, with "Another chat of this client" where another chat starts. A reply goes to the newest ask's chat that the client can still write in. A case opened by [I picked it up] takes the chat of the first ask that joins it.
- **From the first reply, the chat is held by the team** ([rules.md](rules.md) SM-9, N-55): the client's messages there come to the admin, not to the assistant. A line under the reply box says until when: "…when you close the case, or at …". The page shows the client's new messages within seconds while the chat is held.
- **[Close this case]** ends the hold: each chat the team replied in gets the card "The DawaLink team closed your case. The assistant answers you here again." A case closed with no reply also tells the client, in the chat they asked in, if they can still write there. A case from a button that has no chat gets no card. **If nobody closes it,** N-55 after the team's last reply the chat goes back to the assistant by itself, and the case stays open.

#### AS-7 Abuse flags
- Paused for missed pickups.
- Messages that try to give the assistant orders, or reach another client's data (high at ≥ 3 in 24 h).

**A flag is shown on the page of the client it is about.** There is no page of flags: the client is counted on the Clients tab, marked "Flagged" and listed first.

The flag's card has two buttons, [Dismiss this flag] and [Note a warning], each with a reason. "Note a warning" records that the account's holder was warned (in a reply to their escalation, or outside DawaLink): the screen says that DawaLink sends nothing. Suspending is [Suspend this client] under the client's Actions, and it closes the client's open flags too. A flag shows counts, never a message.

#### AS-8 Reported answers
- **One list:** each 👎 with the client's reason and comment, the client's message, and the assistant's reply to it.
- Two buttons: **[Real problem]** · **[Not a problem]**. A real problem is kept as a regression case; nothing to file, nothing to download on the screen. The cases are exported through the API (`GET /api/v1/admin/answer-reports/export`: the reply, the messages before it and the agent turn, without personal details; audited) (A-D6).
- Its tabs (to review, real problems, not a problem) are in the address, with numbered pages of N-59 rows.

#### AS-9 Catalog (read-only)
- The Ministry's list as imported, to read, with a search by a medicine's name. It changes only through the **import script** and the overrides and no-prescription files (A-D9).
- Each fact has its own column: Medicine · Strength · Form · Pack · Maker · Code · Public price · Rules (the prescription notice, "On the Ministry's no-prescription list", or "Controlled: never shown") · Same medicine (how many other brands are the same medicine). A pack written as a bare number reads "Pack: 30"; an empty value is a dash, read out as "not given". A line above the table says the names are written as the Ministry's list writes them, and that a "%" in a name is that product's strength. A medicine on the Ministry's no-prescription list never reads "No prescription needed" ([rules.md](rules.md) R-C7).
- The last import's file, list date and counts. The controlled products are listed here and nowhere else. Numbered pages of N-59 rows.

#### AS-10 Agent and system health
**One Health page**, over the last 24 hours, 7 or 30 days, counted from DawaLink's own tables; the alerts that fire now are at the top. Nothing of the tracing tool is shown on the console.
- **Agent:**
  - turns, latency p50/p95, errors, fallbacks, guard triggers, tool calls and errors, tokens, cost;
  - **requests: fulfilled within 6 h, re-plans per request, early-release success, escalations, cost per fulfilled request**;
  - model and prompt version (read-only).
- **Reservations:** reserved, picked up, not available at the pharmacy, missed pickups, packs saved from expiring.
- **System:** clock-check delay, agent turns waiting, turns that failed 4 times, emails not sent.
- **Alerts:** error rate > 5% / 15 min · LLM spend > 80% of budget · the day's share of the budget used · > 10 dead emails / h · clock check > 2 min late · an agent turn failed 4 times · a count that doesn't add up · the daily purge failed twice running · an admin locked out · an admin at the limit of contact views ([rules.md](rules.md) R-AL).
- **Two panels for the assistant's money and limits,** each saying what happens at its limit:
  - **"The assistant's limits"**: the limit per client (N-17's messages and R-AS's tokens a day) and how many clients reached a daily limit today, by tokens and by messages. At either one the assistant is off for that client until midnight; search and reserving still work;
  - **"Budget for everyone (a setting of this deployment)"**: this month's spend and today's against the monthly budget and the day's share (N-46). At the day's share the assistant is off for everyone until midnight, at the month's until the next month. It is changed in the deployment's settings, not here.

#### AS-11 Audit log
Read-only: nothing in it can be edited or deleted. Each event reads as a sentence: **When · Who · What happened · About · Reason**.
- **Who:** an admin by name (seen only by the other admins), a pharmacy by its name, a client as "A client" and the 8-character ID, never a name; "The assistant"; "The system".
- **What happened:** one plain sentence for each kind of event ("approved a pharmacy", "contested a missed pickup: says it was collected"), the **names** of the fields that changed, a move between two of the app's own states ("From waiting to approved"), and counts of what the action ended ("2 offers cancelled"). **Never the value of a field:** no quantity, price, hours or clock jump.
- **About:** a link to the page it is about (the pharmacy, the client, the case).
- **Filters,** kept in the address: the kind of action (pharmacies · stock · reservations and offers · clients · requests and watches · escalations · reported answers · flags · logins, passwords and contact views · demo clock) and who did it. **[Only this]** on a row shows only the events about that one thing, with [Show every event]. Numbered pages of N-59 rows.
- It includes personal-data views and demo-clock changes.

#### AS-12 Demo clock (demo mode only)
- Shows the app's current time, and how far ahead of the real time it is. [+30 min] · [+2 h] · [+6 h] · [+1 day].
- It shows what happens later: offers expiring, the 1-hour-left check, a window ending and a missed pickup. Logins are not affected.
- Every change is audited. Hidden and disabled outside demo mode ([rules.md](rules.md) R-DEMO). The page says a move can't be undone.

### 3.3 Admin flows
| ID | Flow |
|---|---|
| ADF-1 | Approve or reject a pharmacy (with checks). |
| ADF-2 | **Emergency claim:** read the summary → reply with human help → close the case. Priority isn't changed. |
| ADF-3 | Other escalations: reply (the chat is then with the team, AS-6) and/or close the case (the chat goes back to the assistant). |
| ADF-4 | Reported answer → [Real problem] → kept as a regression case, exported through the API. |
| ADF-5 | Suspend a pharmacy or client (reason) → the system effects follow [rules.md](rules.md) (SM-1, SM-2). |
| ADF-6 | Alert on Health → check traces and metrics → act. |
| ADF-7 | Demo mode: advance the demo clock to show what happens later. |

### 3.4 Admin notifications
Admins get no email and no in-app notification. What waits is counted on the console's tabs (AS-2), and alerts show at the top of the Health page (AS-10): an admin locked out is one of them.

### 3.5 How the admin side works
- **A-D1** Admins are created from the command line only.
- **A-D2** Admins log in with a second factor: a TOTP code (TM-D8).
- **A-D3** A client's contact details can be viewed for support; every view is audited.
- **A-D4** Chats are read only for escalated or reported cases, redacted.
- **A-D5** Clients can ask for a person.
- **A-D6** Reported answers that are real problems become regression cases.
- **A-D7** No stock or price edits.
- **A-D8** Rules, model and prompts change only through the deployment's code and settings; the console shows them read-only.
- **A-D9** The catalog comes from the import script; the console only reads it.
- **A-D10** Short free-text replies to clients, audited.
- **A-D11** Nobody can change priority: not an admin, not the agent.
- **A-D12** The demo clock exists in demo mode only, and every move is audited.
