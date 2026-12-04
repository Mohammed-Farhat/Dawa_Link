# DawaLink: UI Design

How the DawaLink website looks and behaves on screen: the visual language, the layout of each portal, the reusable pieces, the states, accessibility, and how the frontend is built. What each user can do, screen by screen, is in [user_flows.md](user_flows.md); the code is described in [../frontend/README.md](../frontend/README.md).

---

## In short

- **Built around the user and their workflow,** not around a chat by default.
- **The look lives in the code:** the colours and type in [../frontend/src/theme/theme.ts](../frontend/src/theme/theme.ts) and [../frontend/src/app/global.css](../frontend/src/app/global.css), the shared pieces in [../frontend/src/components/](../frontend/src/components/). This document holds the rules.
- **Search first, not chat first.** Search is its own entry in the menu, on a phone and on a computer, next to the assistant's. The client's Home shows what needs them now.
- **One look:**
  - deep navy text, a friendly blue for actions, and **yellow kept for savings only**;
  - **one meaning per colour:** blue = act or searching · green = ready or fits · amber = your tap needed · red = failed · yellow = what you save;
  - **Readex Pro** for English and Arabic; big rounded cards and pill buttons; simple line icons.
- **Facts before words.** Every option shows the same facts in the same order: travel time, opening hours, whether the box lasts, prescription, price and **what you save**, availability. The agent's text explains its choice; **the card holds the facts**, rendered by code from the stored proposal.
- **One main button per card.** Used or expired cards change state instead of disappearing.
- **Built for low-end phones on slow data:**
  - mobile-first for clients;
  - 17 px body text; main pill buttons 52–56 px tall, nothing tappable under 44 px;
  - no images except map tiles, and maps only where needed;
  - per-portal code splitting.
- **Accessible:** WCAG 2.1 AA, checked automatically in the component tests. A pass with a screen reader has not been done.
- **Frontend:** React + TypeScript + Mantine, API types generated from OpenAPI, and every user-facing string in one file.
- **Design choices** UI-D1 to UI-D14 (§14).

---

## 1. Principles

| Principle | In practice |
|---|---|
| **Search first, agent one tap away** | The phone's menu: Home · Search · Medicines · Ask · Me. Home is what needs the client now; Search and "Ask DawaLink" are each one tap away, everywhere. Searching, reserving, picking up and cancelling never need the chat. The one exception: a 6-hour sourcing request starts in the chat, from the agent's [Start sourcing] card, because the agent is the one who works on it. |
| **Urgent by design** | What's due today sits at the top of Home. The order number is one tap away ("Show at the counter"). |
| **Facts before words** | The same fact row, in the same order, on search results, agent cards, offers and plans |
| **Savings first** | Every price shows what you save (public price − DawaLink price, computed live), in yellow |
| **Big and calm** | 17 px body text, big pill buttons, one main action per screen |
| **One main action per card** | One blue pill button. Secondary actions are outlined, grey or text. |
| **Plain words, never codes** | "Reserved: pick up by today 23:00", not `RESERVED`; "This box expires before your 12 days end", not `DOES_NOT_FIT` |
| **Colour is never the only signal** | Every status has a word or an icon as well (for colour-blind users and bright sunlight) |
| **Show what the agent did, never what it can't show** | The request timeline lists actions in plain words. It never names other clients or private stock. |
| **Phones first for clients, desktops first for pharmacies and admins** | Client layouts start at 360 px, and on a computer they are a desktop layout of their own, not a phone's column. Pharmacy and admin screens use a top bar of pill tabs that wraps on phones. |

---

## 2. Visual language

### 2.1 Colours

The scales are Mantine colours in `theme.ts`; `global.css` holds the same values as CSS variables (`--ink`, `--blue`, `--sun`, `--field`, `--page`…), except the blue tint, which is `#ECEFFE` there.

| Token | Hex | Used for | Contrast |
|---|---|---|---|
| `ink` | `#14162B` | Text; the dark pickup ticket; the admin bar | 17.8:1 on white |
| `ink.7` / `ink.6` | `#4A4E69` / `#6B6F87` | Secondary text · hints | 8.1 · 4.9 :1 on white |
| `blue.6` (primary) | `#2F4BDB` | Main buttons, selected choices, links; **"searching"** statuses on its tint | White on it 6.7:1 |
| `blue.0` | `#ECEFFF` | Selected cards, the request tile, "searching" pills | Blue text on it 5.8:1 |
| `sun` / `sun-tint` | `#FFE27A` / `#FFF5CC` | **Savings only:** "Save 145,750" | Ink on it 13.9:1 |
| `green.7` / `green.0` | `#0B7A4B` / `#E2F6EB` | Ready to pick up, lasts your days, picked up | 5.4:1 on white · 4.8:1 on its tint |
| `amber.8` / `amber.0` | `#8F4E00` / `#FFF0D9` | **Your tap needed:** an offer waiting, an early-release ask, paused | 5.7:1 on its tint |
| `red.7` / `red.0` | `#C0262D` / `#FDE9E9` | Failed, missed pickup, cancel | 5.9:1 on white |
| `page` / `line` | `#F4F5FA` / `#E4E6F0` | Page background · dividers (cards are white) | none |
| `field` | `#8A8EA6` | Input borders | 3.2:1 (meets WCAG 1.4.11) |

- **One meaning per colour:** blue = act or searching · green = ready or fits · amber = your tap needed · red = failed · yellow = what you save.
- **Light theme only.**
- **Disabled controls** are exempt from the contrast rule. They always come with a word ("Reserved", "Expired").
- **One colour per reservation state, the same in the three portals** (`components/reservationTone.ts`): waiting at the counter and picked up are green; not available and missed pickup are red; cancelled is grey; an offer waiting for the client's tap is amber, everywhere (a watch on My medicines and an item on a request's page included).
- **Fields:** one edge colour (`field`), one height (46 px) and one corner (14 px) for every text box, the component library's and the hand-made ones alike; the chat's box and the counter's order-number box keep their own larger shapes, each being the one box of its screen. Selected is blue in every picker.

### 2.2 Type, shapes, icons

| Element | Choice |
|---|---|
| **Typeface** | **Readex Pro** for everything, English and Arabic: one family, designed for easy reading (it extends Lexend), with matching Arabic letters. Order numbers use the same font, large and letter-spaced (`R-7K3Q2F`); their alphabet has no look-alike characters. |
| **Sizes** | 26 (screen titles) · 22 (sheet titles) · 17–18 (body and card titles) · 15 (secondary) · 14 (meta) · 13 only for labels and badges; the welcome title is larger |
| **Body text on phones** | 17 px |
| **Spacing** | A 4 px grid |
| **Corners** | 14–16 (inputs, chips) · 20–24 (cards) · 28–32 (sheets, the ticket) · full pills for buttons and the bottom menu |
| **Depth** | White cards on a light grey page. Soft shadows only for floating things (the bottom menu, the search pill). |
| **Icons** | Simple line icons (2 px stroke), drawn as inline SVG in `components/icons.tsx`: no icon library is loaded. Always next to a word, except well-known icon buttons, which get an `aria-label` |
| **Emoji** | None in the product UI |

---

## 3. Layout and navigation

### 3.1 Client portal (phone first)
- **A floating pill menu** with five tabs: **Home · Search · Medicines · Ask · Me** (`components/layout.tsx`, `NavBar`). The selected tab is a blue pill with its name.
  - **Home:** what needs the client now: the pickup ticket, the offers waiting for a tap, the open requests, the watches. No search box. With nothing waiting: one sentence and two links, [Search a medicine] and [Ask DawaLink].
  - **Search:** the search of what is in stock (§5).
  - **Medicines** ("My medicines"): **Active** (what DawaLink watches for, then the reservations to pick up) and **History** (past reservations). A request is followed on its own page, reached from Home.
  - **Ask:** the assistant, full screen (no menu, so the message box has room).
  - **Me:** account and settings. Its last section is **"Delete my account"** ([user_flows.md](user_flows.md) CS-13): a quiet row that opens what will happen, then the password and a red [Delete my account] beside a grey [Keep my account]. The focus moves into it when it opens and back to its button when it closes.
- **Long lists** (History on My medicines, Notifications) have **numbered pages** under them (§4, Pager); a list that the rules keep short (Active, the watches, the requests) has none.
- **Detail pages** (a pharmacy's offer, a request, the ticket) open full screen with a round back button.
- **Wider than 992 px: a desktop layout** (`components/layout.tsx`: `Shell`, `Screen`; `components/wide.ts`). A page is a `Screen`, so it gets the top bar on a computer and the menu on a phone.
  - **a top bar:** the brand, Home · Search · My medicines, **Ask DawaLink**, and the account's menu (Profile and settings, Notifications, Log out). No floating menu;
  - **pages use the window's width:** cards in as many columns as fit, the search with its filters in a left column and the results beside them, the profile in two columns. A page that is one card or one form keeps a readable width;
  - **the assistant is a page of its own, never beside another page.** "Ask DawaLink" in the top bar is a link to it. The client's chats are in a left column, the conversation in the middle. A request's thread is framed the same way;
  - **the public pages** (welcome, sign up, log in, "Forgot your password?" and "Set a new password"): the form beside a navy panel that says what DawaLink is. The two password pages show the sign-up's list of password rules, ticked as the new password is typed (`components/PasswordRules.tsx`), and the same rule for a refused form (§9).
- **Reserve:** a centred dialog at every width, with the total and [Reserve].

### 3.2 Pharmacy portal (desktop first)
- **A top bar with pill tabs:** Today · Reservations · Inventory · Listings · Notifications · Settings (Inventory and Listings once the pharmacy is approved). It wraps on phones, and every page works on a phone. **On a computer (992 px and wider) it stays at the top while the page scrolls**, like the client's: over the page, under the menus and sheets. On a phone it scrolls away, because it takes several lines there. The bar says the pharmacy's state in colour and words: approved green, waiting or email not confirmed amber, rejected or suspended red.
- **Inventory, Listings, Reservations and Notifications** have numbered pages (§4, Pager), with their tab, zone and **order** in the address. The order is a choice of two, **"Soonest expiry first"** or **"By medicine"**, which puts the boxes of one medicine side by side ([user_flows.md](user_flows.md) PS-6).
- **Listings:** the pharmacy's rule in a line under the title, with a link to Settings. Each box's card has one state pill (Listed · Listed by you · Not listed yet · Paused · None left) and **one way out of that state**: [List now], [Back to my rule], or [Pause] / [Resume]. A box that waits says when clients will see it.
- **Settings** has "When your boxes are listed": five choices as radio buttons (180, 90, 60 or 30 days left, or "Never: I list each box myself"), saved by its own button.
- **Today** is the home (PS-3), in this order:
  - a big **order-number box for the counter**, with a visible label "Order number";
  - the found reservation, with large [Picked up] and [Not available] buttons; it scrolls into view and takes the focus;
  - **"Asks from DawaLink"**, always shown to an approved pharmacy: the open asks with the time left to answer, or one line that says what will appear there; under them "Answered lately" ([user_flows.md](user_flows.md) PS-3);
  - what's due today, then later; past N-31 waiting reservations, a link "N more on Reservations" instead of a pager;
  - today in numbers.

### 3.3 Admin console (desktop)
- A **dark navy top bar**, so nobody confuses the admin console with the pharmacy portal.
- **The tabs:** Pharmacies · Escalations · Reported answers · Clients · Health · Catalog · Audit log (· Demo clock in demo mode), each with the number that waits behind it (`features/admin/AdminPortal.tsx`). There is no overview page and no page of flags: a flag is shown on the page of the client it is about. Three rules of the console's screens:
  - **an action that needs a reason asks for it where its button is** (`features/admin/ReasonedButton.tsx`): the button is always live, and pressing it opens "…: why?" with [Cancel]. Never a reason box elsewhere on the page with grey buttons;
  - **a block is on the page only when it has something to say:** a contested missed pickup, a flag, the line about priority (on an emergency claim), the chat's note;
  - **an admin's words are the client's words:** "missed pickup", not "no-show"; "close this case", not "resolve"; nothing of the tracing tool.
- **The bar on a computer stays at the top.** From 992 to 1279 px its tabs take two lines and the bar is a little tighter; on a window shorter than 720 px in that range it scrolls away, so it never covers much of the page. [Log out] stands outside the tabs. Every page keeps its scroll padding so a heading brought into view lands below the bar (§9).
- **Every long list has numbered pages** (§4, Pager): Pharmacies, Clients, Escalations (both tabs), Reported answers, Catalog, Audit log. The page and the list's own choices are in the address, so "Back to the list" finds the same page.
- **An escalation on the list** shows a pill for each of its reasons (an emergency claim's pill is amber), the newest ask's summary, and the marks "New ask since your reply" and "The client wrote at …". On the case's page, "Another chat of this client" divides the chats of its asks, and while the client's chat is with the team, a hint under the reply box says until when ([user_flows.md](user_flows.md) AS-6).
- **An audit row is a sentence** ([user_flows.md](user_flows.md) AS-11): When · Who · What happened · About · Reason. The sentence for each kind of event is in the strings file, one per code the backend writes ([../backend/src/dawalink/domain/audit_actions.py](../backend/src/dawalink/domain/audit_actions.py)): a new code without a sentence fails the website's typecheck and a test. A row never shows the value of a field, only its name. [Only this] on a row replaces the box where an ID was typed.

---

## 4. Components

**Rule for every agent card:** it is **rendered by code from the stored proposal** ([rules.md](rules.md) R-AG7). The agent's text never fills a card's facts, prices or buttons. The agent's cards are drawn in `features/client/assistant/Cards.tsx`.

| Component | Used for ([user_flows.md](user_flows.md)) | Always shows | Main action | States |
|---|---|---|---|---|
| **Fact row** | Options, plans, offers | Walking and driving time (or "about 3 km" when routing is down) · opening hours ("Open until 23:00") | none | none |
| **Fit badge** | Options, plans, offers, reserve sheet | ✓ "Lasts your 12 days" (green), or ⚠ "Expires 25 Oct: make sure that's enough" (amber) when days of use are unknown (R-F2) | none | none |
| **Price block** | Everywhere a price appears | `436,000 LBP` (bold) · about $4.9 · **Save 145,750** in yellow (public price − our price) | none | none |
| **Prescription notice** | Options, sheet, reservation | A file icon + "Prescription needed: bring it" | none | none |
| **Search row** | Search results | The medicine once at the top (name, pack, prescription), then one compact row per pharmacy: initial tile · name · walk or car time · closing time · price · saving · expiry and stock | Tap the row → pharmacy and offer → [Reserve] | none |
| **Option card** | CS-9 | Product + pack · pharmacy + area · fact row · fit badge · prescription · price block | [Reserve] | **Recommended** (blue border + badge + a one-line reason) · used ("Reserved ✓") · expired (dashed, grey) |
| **Another brand card** | CS-9, CS-16 (never in search results: search shows only what was searched, R-S4) | "Another brand" badge · product + pack · "Instead of …" · "It has the same ingredient, strength and form" · pharmacy + area · fact row · price block · the amber line **"Ask the pharmacist before you go"** | **[Call the pharmacy]** (dials it; the number comes from its record, never from the agent) | Expired (dashed, grey). **Never [Reserve]** ([rules.md](rules.md) R-C10) |
| **Plan card** | CS-9, CS-16 | One pharmacy's items + subtotals · fact row · fit badge · total | [Reserve these] | Recommended · used · expired · "1 item was taken" (re-planned) |
| **Offer card** | CS-9, CS-16, CS-11 | **Amber border** · "valid until 13:05" · pharmacy + fact row · fit · price | [Accept and reserve] · [No thanks] | Accepted · expired · withdrawn ("No longer available") |
| **Request summary card** | CS-9 (AF-24) | Items + quantities + days of use · from (location or district) · "searches up to 6 hours" | [Start sourcing] | Used · outside request hours (the tap is refused with "DawaLink starts new searches between 08:00 and 20:00. Please come back then.") |
| **Change card** | CS-16 | "Tell you about other brands?" / "Raise the max price to 800,000 LBP?" | [Yes] | Used · expired |
| **Status card** | Chat and request threads | Template text (reserved, picked up, not available, missed pickup, cancelled; the team closed the case, the assistant answers again) | [Show at the counter] on a reserved card ([I picked it up] is on a missed pickup's ticket); a reserved card whose reservation ended links to it in plain words | none |
| **Progress line** | Chat | "Working on it…", then the step: "Searching…", "Planning…", "Asking pharmacies…", "Setting up a watch…" ([agent.md](agent.md) §3.2) | none | none |
| **Quick-reply chips** | Chat | ≤ 4 chips, ≤ 40 characters each ([agent.md](agent.md) §4.5) | Sends the text | none |
| **Status pill** | Lists, request items | One word or phrase in the colour of its meaning | none | none |
| **Medicine tracker** | A request's page (CS-16) | One card per medicine of the request: its status in words, a 3-step bar (Searching → Found → Reserved), the next action | [Show ticket] · [See the offer] · [Stop] | Ready · your tap needed · searching · done |
| **Banner** | Top of a screen | Degraded mode (an amber line: "The assistant isn't available right now. Everything else works.") · night (a line at the top of the chat) · paused (amber) · unverified (grey, [Send the link again]) | Optional | none |
| **Notice** (the chat's line above its box) | After a failed tap | Red, plain message + next step ("Someone reserved this a moment ago. Other options") | Link | A red, amber or grey notice stays until the next tap or message, with [Close]; only a green notice disappears after 6 s. Always announced to screen readers |
| **Pickup ticket** | CS-10 | A dark, high-contrast screen: **the order number in large letter-spaced type**, product, quantity, pick up by, amount to pay, the prescription reminder | [Directions] | A reservation no longer waiting opens on a ticket headed by how it ended (Picked up · Missed pickup, + [I picked it up] · Not available · Cancelled), with no "Show this at the counter" and the amount as "Total" |
| **Pager** | Every long list of the three portals | "[Previous] 1 2 … 7 [Next]" and "Page 2 of 7 · 134 in all", N-59 rows a page, under the list | A page number | The page is in the address (`?page=2`; page 1 has none); a filter goes back to page 1; Back returns to the previous page. `components/Pager.tsx` and `usePage.ts`, the one place the rows per page are set. **A short list keeps [Show more]:** a medicine's own page in search, up to N-31 rows. Lists the rules keep short (Active, watches, requests, open asks) and Today have no pager |

---

## 5. Key screens

Screens not listed here reuse these components and layouts.

| Screen | [user_flows.md](user_flows.md) | What's on it, top to bottom |
|---|---|---|
| Welcome | CS-1 | Example cards (a price with its saving, an order number, a walking time) → "Your medicine, for less. Today." → 3 steps (Search or ask · Reserve in one tap · Pick up and pay) → "Sealed and in date. The pharmacist checks every box." → [Create a free account] [Log in] |
| Home | CS-5 | Greeting → **one dark ticket per reservation to pick up**, each with its order number and [Show at the counter], the nearest deadline first → the offers waiting for a tap → the open requests with their progress → the watches. No search box. Nothing waiting: one sentence and two links |
| Search results | CS-6 | Search field; **empty: the last searches**, each a tap away, with [Clear] → typing: **one block per medicine in stock** (name, strength, form, prescription) with its three best boxes → a medicine's own page: **compact pharmacy rows**: walk or car time, closing time, price, **saving**, expiry, stock. **Filters** in a left column (folded behind one button on a phone): Sort by · Max price · Open now · Near. The days of use and the pickup day are asked in the reserve sheet. Search shows a list, never a map |
| Pharmacy and offer | CS-7 | Name, address, Open until, walk and car times → the offer: price, saving, fit, prescription, stock → opening hours, pickup time → [Reserve]. No map: [Directions] hands off to Google Maps (§11) |
| Reserve | CS-8 | How many boxes → **the pickup day** (one big card per day the pharmacy allows: "Today", "Tomorrow", "Thu 12 Nov"; [rules.md](rules.md) R-F3; with "Pick up by…" when a later day would be too late for the box) → **days of use as chips** (7 · 12 · 30 · Other · Not sure) → the fit result → prescription and "sealed and in date" lines → total + saving + [Reserve 2 boxes] pinned |
| Pickup ticket | CS-10 | A dark screen: "Reserved" → **the order number, huge** → product → pick up by, amount, pharmacy → prescription reminder → [Directions] → cancel |
| Ask DawaLink | CS-9 | The conversation (Arabic right to left, Arabizi and English left to right) → the recommended card (items, fit, total, saving, its button) → "See 2 other options" → quick replies in the client's language → message box |
| Request tracker | CS-16 | "2 of 3 reserved" + time left → each medicine with a 3-step bar → the offer (amber) with [Accept and reserve] → what DawaLink did. [Cancel request] asks before it cancels |
| My medicines | CS-10, CS-11, CS-16 | Active / History → one card per medicine: Ready (Show ticket) · Offer waiting (See the offer) · Watching (Stop) |
| Me | CS-13 | Account → **where you live: "On the map" (with [Use my location]) or "By area"**, one of the two shown at a time → tell me about other brands, notifications, how pickup works, password → missed pickups 0 of 2 → log out → **Delete my account** last |
| Pharmacy · Today | PS-3, PS-4, PS-9 | Pill tabs → **the counter box** → the found reservation with [Picked up] and [Not available ▾] → **"Asks from DawaLink"** → due today → today in numbers |
| Pharmacy · Inventory | PS-6 | A stock file's preview before anything changes: four counts (Ready · Need fixing · New · Set to 0, the last in red) → the boxes with reserved packs, kept whatever the file says → the rows that were not read, with "In our list: …" → [Discard] [Apply 1,191 rows] |
| Admin · Health | AS-2, AS-10 | Navy bar → a period (the last 24 hours, 7 or 30 days) → the assistant's numbers (turns, time per turn, failed turns, fixed-text answers, guards that fired, cost) counted from DawaLink's own tables → the alerts as they stand now |

---

## 6. The assistant's screen: rules

1. **Replies arrive whole.** While the agent works, a **progress line** shows its step. Then the complete, already-checked reply appears ([api.md](api.md) API-D6). No word-by-word typing effect.
2. **Agent text is plain text** ([threat_model.md](threat_model.md) TM-D5):
   - no links, images, Markdown or HTML;
   - each message gets `dir="auto"`, so Arabic shows right-to-left and Arabizi left-to-right.
3. **Cards under the message**, in the order the agent chose:
   - **at most one "Recommended" card per medicine**, shown in full;
   - its alternatives (≤ 2, N-45) are folded under **"See N other options"**, so the screen stays short on a phone.
4. **Chips** in the client's language (≤ 4). Tapping a chip sends its text as a message. It never acts on its own. **They stand under "Or answer with one tap:" and look like phrases, not buttons**, so they are not taken for a card's [Reserve]; next to a card, a chip that would reserve or accept is left out.
5. **👎 under every agent reply** opens a reason + comment (AS-8).
6. **Busy:** "One moment…", and the message sends itself when the turn ends ([api.md](api.md) API-D8).
7. **Degraded mode:** an amber line, "The assistant isn't available right now. Everything else works." **Cards already shown keep working.**
8. **Cards never vanish:** a used or expired card shows its state ("Reserved ✓", "This option expired").
9. **New messages are announced** to screen readers and are kept when the page reloads. Polling picks up messages posted by the worker (N-28). The live region is only the list of messages (`role="log"`), mounted with the history already in it, so a reload reads nothing out again; the progress line and the notices are in their own `role="status"` area; each bubble names its speaker; Arabic text carries `lang="ar"`.
10. **The agent has no human name or face.** It's "DawaLink" with the logo mark, and the header says "Finds medicine. You confirm. No medical advice."
11. **The AI notice is always visible** at the top of the chat and above a request's thread, as one small line that can't be dismissed: "You're chatting with an AI assistant, not a pharmacist." Anthropic's Usage Policy requires this (UI-D14).
12. **When DawaLink's team has the chat** ([user_flows.md](user_flows.md) CS-9): one grey line between the messages and the box, "You are writing to the DawaLink team. The assistant answers again when they close the case."; no quick replies and no progress line; the box and the AI notice stay. The chat goes back to the assistant with a system card in the thread ("The DawaLink team closed your case…" or "The assistant answers you here again."). A request's thread looks the same.
13. **The location button** above the box names where travel times are counted from ([user_flows.md](user_flows.md) CS-9), never a place the client only named as where to look.

---

## 7. States

| State | Rule |
|---|---|
| **Loading** | Lists show grey placeholder blocks shaped like the cards, with no animation (the pharmacy's Inventory and Listings included). A single page (a ticket, an offer, a request, a conversation) and the moment before the website knows who is logged in say "Loading…". Chat shows the progress line. Never a blank screen. |
| **Empty** | Always a next step. Empty search → [Ask DawaLink to find it] (opens the chat with the medicine named); [Notify me] is on a medicine's own empty page. Empty because of the client's own filters → [Clear the filters]. No box lasts → the latest expiry is shown, with a way to ask DawaLink. |
| **Error after a tap** | A red notice in plain words + the next step ([failure_matrix.md](failure_matrix.md) §1, P7). The message comes from the error **code** ([api.md](api.md) §3.2), never from raw server text. A limit says when it opens again, from the server's own wait. |
| **Validation** | The error text sits next to the field ("must be between 1 and 3"). A refused form also moves the focus to the first field in error and says by its button how many to check (§9). |
| **Busy** | "DawaLink is busy. Please try again in a moment." when the server asks to wait (no password slot free, [rules.md](rules.md) R-AU1, or the chat still busy after its retries); the form keeps everything typed. |
| **Slow or no network** | "Can't reach DawaLink. Retrying…" An unsent message stays in the box. A tap that failed is retried with the **same idempotency key**, so nothing is created twice. When the website starts and can't reach the API, it shows this line and tries again: it never sends the person to the welcome or login page for that. |
| **A part that can't load** | After a new release, a part of the old one may be gone: the page reloads once, then shows "This page needs reloading" with [Reload the page]. |
| **Session expired** | Log in, then return to the same screen ([user_flows.md](user_flows.md) §1.8). |
| **Night, paused, unverified, degraded** | The banners of §4 |

**Messages for common error codes** (the full list lives in the frontend's strings file):

| Code | Message |
|---|---|
| `NOT_ENOUGH_STOCK` | "Someone reserved this a moment ago." |
| `DOES_NOT_FIT` | "This box expires before your days of use end." The reserve sheet names the date: "This box expires on 28 Oct, before your 12 days end." |
| `PRICE_CHANGED` | "The price changed. Ask for fresh options." The reserve sheet names the price: "The price changed to 450,000 LBP. Reserve at the new price?" |
| `LIMIT_OPEN_ORDERS` | "You have 5 open reservations, the maximum." |
| `OUTSIDE_REQUEST_HOURS` | "DawaLink starts new searches between 08:00 and 20:00. Please come back then." With the API's opening time, the day and the hour are named: "…Please come back tomorrow at 08:00." |
| `PROPOSAL_EXPIRED` | "This option expired. Ask the assistant for fresh options." |
| `CONVERSATION_BUSY` | "One moment…" (retried automatically) |
| `ASSISTANT_UNAVAILABLE` | "The assistant isn't available right now. Everything else works." and the degraded-mode banner |
| `RATE_LIMITED` | "Too many tries. Please wait a minute." |

---

## 8. Language, numbers and words

- **UI labels are in English.** The assistant answers in the client's language and style. Text typed by users and the agent is shown with `dir="auto"`. There is no Arabic interface.
- **All UI strings live in one file** (`frontend/src/strings/en.ts`). This keeps the wording consistent and readable in one place, and an Arabic interface would be a translation rather than a rewrite.
- **Numbers and dates:**

  | What | Format |
  |---|---|
  | Money | `436,000 LBP` + "about $4.9" (LBP first; USD rounded to 0.1) + "Save 145,750" where there's a saving |
  | Times | 24-hour Beirut time with a day word: "Today 23:00", "Fri 23:00". Inside a sentence: "23:00" today, "tomorrow 01:30", or "Fri 20 Nov 10:00" (`format.ts`, `clockInSentence`). A deadline at midnight is the day before at 24:00 ("Wed 18 Nov, 24:00"), in emails too |
  | Dates | "14 Mar 2027" |
  | Durations | "9 min walk", "4 min by car", "4 h 25 min left". A trip is one formatter (`format.ts`, `tripWords`): "4 min by car · 9 min on foot", the car first, hours from an hour on ("1 h 20 min"), and the walk left out when it is longer than an hour |
  | References | Order and request numbers, letter-spaced: `R-7K3Q2F`, `Q-4HX9TM` |
  | Digits | Western digits everywhere |

- **Words we use** (and avoid):

  | Use | Avoid |
  |---|---|
  | Reserve | Order, buy (nothing is paid online) |
  | Pick up by | Deadline, expiry of the reservation |
  | Not available | Rejected, declined |
  | Request (on the client's screens) | Sourcing request (an internal name) |
  | Notify me | Watch, claim |
  | My medicines | Requests, reservations, watches (as tab names) |
  | Same medicine, another brand | Equivalent, alternative composition |
  | Lasts your 12 days | Expiry fit |
  | Missed pickup (a reservation nobody collected) | Expired, no-show: "expired" is kept for a box's date |
  | You are writing to the DawaLink team | Escalated, held (the client's words for the team's chat) |

---

## 9. Accessibility (target: WCAG 2.1 AA)

| Area | Rule |
|---|---|
| Contrast | Every text and background pair in §2.1 is ≥ 4.5:1 (computed); a test holds the text greys and the placeholder |
| Touch targets | ≥ 44 × 44 px on phones (chips, pills, a dialog's close button and the map's zoom buttons included) |
| Focus | A visible 2 px green focus ring on everything focusable, the component library's boxes and buttons included. Sheets and dialogs keep focus inside, and Esc closes them. |
| Semantics | Real `<button>`, `<a>`, `<label>`, `<fieldset>` (the pickup choice) and `<table>` (pharmacy reservations). Icon-only buttons have `aria-label`s. |
| Live updates | The chat's messages are a `role="log"`; its progress line and notices, and the other pages' updates, are `role="status"` (polite); a refused form's line is `role="alert"` |
| Colour | Never the only signal: words and icons on every status (§1) |
| Zoom and motion | Works at 200% zoom; respects "reduce motion" (no animations then) |
| Forms | Labels always visible; errors next to the field, in words. **A refused form** (`components/FormProblems.tsx`) moves the focus to the first field in error and says by its button how many fields to check ("Check the 3 fields marked in red above.", `role="alert"`). On the login forms the button is never greyed out: an empty box says so. A password box carries the password rule in its own description, so a screen reader hears it on arrival |
| Pages and moves | One **"Skip to content"** link first on every page (`components/SkipLink.tsx`); one main area per page; each browser tab is titled "<the page's heading> · DawaLink"; after a move to another page the focus goes to its heading (`components/arrival.ts`), in the three portals |
| Not hidden by the bars | On a computer the top bars stay in place (§3.2, §3.3), and `scroll-padding-top` keeps what a link, the skip link or the keyboard brings into view below them (WCAG 2.4.11) |
| Language of a text | A text written by a person or the model in Arabic letters carries `lang="ar"` on its own element: the chat, the search box and the last searches, an escalation's summary, thread and reply box, a reported answer |
| Links | [Directions] says "(opens in a new tab)" to a screen reader |
| **Checks** | `axe` runs in the component tests. `axe` can't measure contrast in the test browser, so tests compute it for the text greys, the placeholder and the fields' border (`frontend/src/app/global.test.ts`, `frontend/src/theme/theme.test.tsx`, with `frontend/src/test/contrast.ts`); the other pairs of §2.1 were computed once, by hand. The focus ring and the 44 px targets are held by `frontend/src/app/global.test.ts`. **Not done: a pass with a screen reader.** |

---

## 10. Low-end phones and slow data

- **Code split per portal:** the client bundle never includes pharmacy or admin code.
- **Maps are loaded only after a tap that needs one** (§11). Search results show a list with travel times, not a map.
- **No images** except map tiles. Icons are inline SVG, with no icon library.
- **Fonts:** Readex Pro, self-hosted (no request to Google Fonts) and split into a Latin and an Arabic subset with `unicode-range`, so the Arabic part downloads only when Arabic text appears.
- **Polling runs only while the chat or request page is visible:** it pauses when the tab is hidden and resumes when it's shown (N-28).
- **The website is served compressed** (nginx locally, `frontend/nginx.conf.template`).
- **Budgets:**
  - client start-up JavaScript ≤ 250 KB compressed. Measured on a production build (gzip): the start-up script is about 173 KB and the strings file it preloads about 24 KB, about 197 KB in all. The map (about 44 KB) and the pharmacy's and admin's portals load only when needed;
  - Lighthouse mobile performance ≥ 80. Measured on an earlier build of the public pages, on a simulated phone, with the website served compressed: 95. Not measured on the current build. Home and Search results, which need a login, were not measured with Lighthouse.

---

## 11. Maps and location

- **Where a map appears:**
  - pharmacy registration and the pharmacy's own settings (placing the pin, PS-1);
  - the admin's page of a pharmacy (checking the pin, AS-3);
  - **"Pick on the map"**: the client puts a pin where they are. It is the pharmacy's pin component (`features/pharmacy/PinMap.tsx`), opened as a sheet from the location control, and its code and map pictures are loaded only when the client opens it (§10);
  - **"Where you live"** on the sign-up form and the profile, after a tap (below).

  Leaflet with OpenStreetMap tiles and the "© OpenStreetMap contributors" credit. A client never sees a map in search results or on an offer.
- **[Directions]** opens **Google Maps** (`format.ts`, `directionsUrl`) with **only the pharmacy's pin** as the destination. The client's location is never put in the link: Google Maps fills "from" itself, from the client's own device, and on a phone the link opens the Maps app. The outside link is in [threat_model.md](threat_model.md) §4.3.
- **"Use my location":** the browser's permission prompt appears **only after the client taps**, and first DawaLink says why: *"To show walking and driving times. We round your location and never send it to the assistant."* If the client refuses, the search starts from the client's home (FI-18).
- **"Pick on the map":** offered next to "Use my location" wherever the location is asked. The sheet shows the same privacy sentence and one button, **[Use this place]**. The map opens on the client's district, or on the last place they used. Nothing is sent until the client presses the button; the point is then rounded like any shared location.
- **"Where you live"** (the sign-up form and the profile): two tabs, **On the map** and **By area**, one shown at a time. "On the map" has two buttons, [Use my location] and [Pick on the map]. **The map is downloaded only after one of them is tapped** (its pictures come from OpenStreetMap's servers, [threat_model.md](threat_model.md) §4.3): opening the sign-up form or the profile never loads it. After [Use my location] the map shows where the pin was put, and the client can move it; under the map, "Put the pin at the centre of the map" is for a keyboard. A line says whether the place is set. In the profile, [Use my location] saves at once, and a saved place is said in words, with [Show it on the map].

---

## 12. Emails

- **Plain text**, with no HTML, no images and no tracking pixels.
- **Only the account emails carry a link** (confirm the email, "you already have an account", set a new password: CN-1, CN-18, CN-19). Every other email names DawaLink and holds no link.
- One template per notification (CN-, PN-), written in the code, never by the LLM. The in-app notification shows the same title and lines.
- They follow the website's ways of writing (§8): dollars to one decimal, a midnight deadline as 24:00 the day before, "missed pickup" and "held for you" (an offer is held, not reserved), and they end with one plain next step ([user_flows.md](user_flows.md) §1.7).

---

## 13. Frontend structure

| Part | Choice |
|---|---|
| Stack | React + TypeScript + Vite, **Mantine** (the theme in §2), React Router, TanStack Query; Leaflet for the map; oxlint for linting |
| Routes | Public: `/welcome`, `/signup`, `/login`, `/forgot-password`, `/reset-password`, `/check-email`, `/verify-email` · Client: `/`, `/search`, `/listings/:id`, `/assistant`, `/requests/:id`, `/medicines`, `/reservations/:id`, `/me`, `/notifications` · Pharmacy: `/pharmacy/signup`, `/pharmacy/*` · Admin: `/admin/login`, `/admin/*` · `/status` (`frontend/src/app/App.tsx`). The pharmacy's and the admin's portals are loaded on demand |
| API | Types **generated from the OpenAPI file** ([openapi.json](openapi.json), `npm run gen:api`), plus one small client that: adds the login token in the `Authorization` header ([api.md](api.md) §2.1); adds the `Idempotency-Key` to creating taps; turns error codes into messages (§7); handles `401` (log in again) and `409 CONVERSATION_BUSY` (retry) |
| Live data | Chat: SSE through `fetch` streaming ([api.md](api.md) §6.6.1; `api/chatStream.ts`). Everything else: TanStack Query. The chat and a request's page poll every N-28 (3 s) while visible; the admin's lists refresh every 15 s. |
| Folders | `frontend/src/{api, app, components, features/{client, pharmacy, admin, status}, strings, theme, test}`, plus `format.ts` (the formatters of §8) |
| Shared pieces | In `frontend/src/components/`: `layout.tsx` (`Shell`, `Screen`, the menu and the top bar) and `wide.ts`, `Pager.tsx` and `usePage.ts` (numbered pages, the rows per page set once), `FormProblems.tsx` (a refused form), `SkipLink.tsx` and `arrival.ts` (the skip link, titles and focus on arrival), `Placeholder.tsx` and `Waiting.tsx` (loading), `PageError.tsx`, `ListFailed.tsx` and `reload.ts` (a part that can't load), `reservationTone.ts` (one colour per reservation state), `icons.tsx`. A list's answer from the API carries `total`, so the pager knows how many pages there are |
| Tests | Vitest + Testing Library + `axe-core`, in jsdom, against a pretend API (`frontend/src/test/`). The tests sit beside the code (`*.test.tsx`). No test drives a real browser against the real API |

---

## 14. Design choices

| ID | Choice | Why |
|---|---|---|
| UI-D1 | **Visual language:** deep navy text, one blue for actions, yellow for savings only; **one meaning per colour** (blue act or searching · green ready or fits · amber your tap needed · red failed · yellow what you save); Readex Pro for English and Arabic; simple line icons; white cards on a light grey page; light theme only | Colours that mean the same thing everywhere are learned fast; one font family serves both scripts |
| UI-D2 | **Search is its own entry; Home shows what needs the client now** (the pickup tickets, the offers waiting for a tap, the open requests, the watches) | Searching, reserving and picking up never need the chat; urgent pickups belong on top |
| UI-D3 | **Navigation:** client menu Home · Search · Medicines · Ask · Me on a phone, a top bar on a computer; detail pages full screen with a back button; the assistant a page of its own. Pharmacy and admin: a top bar of pill tabs that wraps on phones; the admin's bar is dark navy | Few, clear tabs; room on small phones; no confusing the admin console with the pharmacy portal |
| UI-D4 | **One card component, drawn from the stored proposal for every kind**: the same fact order everywhere; one main button; used or expired cards change state instead of vanishing; "Recommended" = blue border + badge + a one-line reason; alternatives folded under "See N other options" | What the client sees is exactly what the button does (R-AG7); consistent cards are faster to read and to build |
| UI-D5 | **The counter view:** the order number large and letter-spaced on a dark ticket, one tap from Home ([Show at the counter]) | The moment at the counter must be effortless; the pharmacist reads the number at a glance |
| UI-D6 | **The reserve sheet asks the pickup day and days of use**, with a fit badge that is the server's own answer (`listing.fits`); the server checks again at the tap (R-F5) | The expiry rule (R-F1) is visible exactly where the client decides |
| UI-D7 | **Language:** English UI labels; `dir="auto"` per message and on user input; the Arabic font subset loaded on demand; every string in one file | Arabizi and Arabic chat work in an English interface; wording stays consistent |
| UI-D8 | **Accessibility:** WCAG 2.1 AA; `axe` and a computed contrast check in the component tests | Clients include older people and people on small screens in bright light |
| UI-D9 | **Low-end phones:** per-portal code splitting, maps only after a tap, no images, polling only while visible; budgets of ≤ 250 KB start-up JavaScript and Lighthouse ≥ 80 | Clients include people on cheap phones and slow data |
| UI-D10 | **Maps and location:** maps only for a pin (registration, the admin's check, "Pick on the map", "Where you live"); [Directions] hands off to Google Maps with the pharmacy's pin only; the location prompt only after the tap, with the privacy sentence | Saves data, and keeps the location promise (never to the AI, never in a link) |
| UI-D11 | **Frontend structure and tests:** React + TS + Vite + Mantine, TanStack Query, OpenAPI-generated types, Vitest + Testing Library + `axe` | Types can't drift from the API; pages are tested for what they show and do |
| UI-D12 | **The code is the visual reference:** the theme and `global.css` hold the look; this document wins on rules; screens not described here reuse the same components | One place for the look, one for the rules |
| UI-D13 | **Big, friendly and savings first:** rounded cards and pill buttons, 17 px text, compact search rows that show the saving, the dark pickup ticket, a **My medicines** page, the pharmacy's Today built around the counter, a navy admin bar | Easier for older clients, cheap phones and Arabic speakers; the saving is the point of DawaLink |
| UI-D14 | **The AI notice:** one line that's always visible at the top of the chat and above a request's thread: "You're chatting with an AI assistant, not a pharmacist." | Anthropic's Usage Policy requires chatbots to tell users they're talking to an AI; it also reminds clients that the assistant gives no medical advice |
