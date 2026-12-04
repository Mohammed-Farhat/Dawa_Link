# Design decisions

The four design decisions that shape DawaLink's agent. Each one states the problem, the options compared, the choice, why it was made, and what it costs. Code comments cite them by their IDs, ADR-001 to ADR-004.

## In short

- **ADR-001, conversation state and agent turns:** our tables are the only memory of a conversation; LangGraph runs stateless per turn; one turn runs at a time per conversation; events that need no decision post a template card with no model call.
- **ADR-002, the agent's role:** one agent with two modes, a chat assistant and an autonomous sourcing agent that owns a request for 6 hours; it acts alone on searching, waiting and asking pharmacies, and a client's tap is needed for anything that reserves, accepts or starts.
- **ADR-003, priority is a rule, not the model:** who gets scarce stock first is first come, first served, computed by code; nobody can change it, not the model and not an admin.
- **ADR-004, the agent decides the pharmacy:** code computes travel times, routes and whether a box lasts the client's days; the agent weighs those facts with what the client said and recommends one pharmacy with a reason; coordinates never reach the model.

How the agent is built: [agent.md](agent.md) and [../backend/src/dawalink/agent/README.md](../backend/src/dawalink/agent/README.md). How well it does its job: [../eval/final/RESULTS.md](../eval/final/RESULTS.md) and [report/technical_report.md](report/technical_report.md).

---

## ADR-001: Conversation state and how agent turns run

### Context

The assistant (feature C6) runs a **turn** in two situations:
- the **client sends a message** (through the API; the reply comes back on the open connection);
- a **system event** happens (in the worker): a pharmacy marks a reservation not available, an early-release ask ends with nothing, a request's window check comes due, a group of reservations partly fails.

DawaLink needs its own `chat_messages` table whatever the agent framework does, because:
- the website shows the conversation;
- a conversation is kept 30 days ([rules.md](rules.md) R-AS);
- "Delete my account" erases the client's chats (rules.md SM-2, R-AU10);
- an admin reads a conversation only through an escalation or a reported answer.

An agent framework that keeps its own copy of the conversation (LangGraph's Postgres checkpointer) raises two problems:
1. **The conversation exists twice.** Retention and deletion must purge both copies, and missing one is a privacy bug. The two copies can also disagree.
2. **Two writers.** A turn started by the API and a turn started by the worker can run on the same conversation at the same moment, which risks interleaved replies and lost state.

The forces at play:
- privacy (deletion, retention);
- correctness under concurrency;
- the model's cost per event;
- simplicity: the code must be easy to read and explain.

### Decision

1. **Our database is the single source of truth for conversations.** The tables `conversations` and `chat_messages` (messages stored with personal details removed), plus a small **case state** per conversation (`case_state`, [../backend/src/dawalink/agent/state.py](../backend/src/dawalink/agent/state.py)): the medicines in focus, the client's constraints and preferences, the options shown, the plans kept, short notes. The client's location is never in the case state (INV-24).
2. **LangGraph runs stateless per turn**, with **no checkpointer**. The graph keeps no state; each turn loads its state from the tables ([../backend/src/dawalink/agent/turn.py](../backend/src/dawalink/agent/turn.py)):

   ```
   load_context → guard_input → agent ⇄ tools → guard_output → save
                                  ╰──────────→ fallback (the model can't be reached)
   ```

   A turn is several short database transactions, and **none is open while the model thinks**:
   - **open:** take the conversation's lease, load the last messages (N-32) and the case state, write the `agent_runs` row;
   - **each tool call** is its own transaction, committed at once;
   - **save:** the reply, its cards, the case state and the run's numbers, in one transaction that is refused if the lease was lost in the meantime.
3. **One turn at a time per conversation.** A turn takes a **lease** on the conversation row (`turn_lease_until`, N-27), renewed while the turn runs. A lease is a deadline on the row, not a lock: a turn that crashes simply lets it run out.
   - A chat message that finds the lease taken is answered `CONVERSATION_BUSY`; the website shows "One moment…" and sends the message again a few times.
   - A decision event is written as a system message, and the conversation is marked `pending_turn_at`. The worker runs the turn when the lease is free. Many events on one conversation are one mark, so they become one turn that reads them all.
   - A worker turn that fails is tried again after 1, 5 and 15 minutes; after that a person of DawaLink's team is told (rules.md SM-12). A chat turn that fails ends with a fixed, honest answer, and the client's message is kept.
   - The worker runs a few turns at once, each on another conversation; the lease still keeps one turn per conversation.
4. **Events are split by whether they need a decision** ([../backend/src/dawalink/services/events.py](../backend/src/dawalink/services/events.py)):

| Event | Handling | Model call? |
|---|---|---|
| Reserved, picked up, missed pickup, cancelled; an offer for a watch; an early-release offer | **A template status or offer card** appended to the conversation (plus the notification) | **No** |
| A request started; a reservation marked not available by the pharmacy, or cancelled by the system; an early-release ask that ended with nothing; a request's window check; a group reservation that failed; items left unticked on a plan card; a change of the request's constraints the client accepted | **An agent turn** to plan again and propose the next options | Yes |

5. **Within one turn, nothing already sent to the model changes.** The model is given the same tools on every call of a turn; after the last allowed tool call (N-17) a note is added after the tool results, and a further tool call is refused. Claude models reject their own earlier reasoning when the tool list changes.
6. **A chat the DawaLink team holds runs no turn.** After a reply from DawaLink's team in a chat, the client's messages there go to the team: they are stored and start no agent turn, until the admin closes the case, the client starts a new chat, or N-55 (12 hours) passes since the team's last reply (rules.md SM-9). A decision event that arrives meanwhile waits until the hold ends; closing the case brings it forward. A reply the agent wrote while the team replied is dropped at the save, so it is never sent on top of the team's. A request's thread still runs its event turns, and never answers what the client wrote to the team. Whether a chat is held is worked out from the tables for every turn (`escalations.held_by_team`), never stored.
7. **Cards come only from tools** (proposals stored on the server, rules.md R-AG7), and **text typed by pharmacies never reaches the model**, except the pharmacy's admin-approved name (R-AG8).

### Options considered

#### Option A: LangGraph's checkpointer as the memory (rejected)

| Dimension | Assessment |
|---|---|
| Complexity | Medium. Two conversation stores, plus checkpoint schema migrations owned by a library. |
| Cost | Every event resumes the graph, which means a model call per event. |
| Privacy | Deletion and retention must also purge the checkpoint tables. |
| Readability | Low. Checkpoint internals are hard to inspect and explain. |

**Pros:** built-in persistence, including recovery in the middle of a turn; less code to load the history.
**Cons:** duplicated data; concurrency still needs a lock; harder to test and explain; more model calls.

#### Option B: our tables as the source of truth, LangGraph stateless (chosen)

| Dimension | Assessment |
|---|---|
| Complexity | Low. One store; the graph is a pure function of (history, case state, input). |
| Cost | A model call only for the events that need a decision. |
| Privacy | One place to delete and purge. |
| Readability | High. Plain SQL tables anyone can read. |

**Pros:** a single source of truth; turns are easy to test with the scripted model; cheaper; the memory's scope, lifetime and retrieval are explicit.
**Cons:** the load and save steps are our own code. A crash in the middle of a turn loses that turn, and it is run again from the start. A tool that writes (a watch, a claim, an ask to pharmacies, an escalation) is committed before the turn is saved, so it must find its own earlier work instead of repeating it when the turn runs again (rules.md R-AG6).

#### Option C: no LangGraph, a plain tool loop on the model's SDK (rejected)

| Dimension | Assessment |
|---|---|
| Complexity | Low. |
| Readability | Medium. |

**Pros:** the fewest dependencies.
**Cons:** it loses the explicit graph (the guard steps, the fallback edge), which makes the design easy to explain and to trace step by step.

#### Trade-off

Option B keeps what LangGraph is good at here (an explicit, traceable graph with guard steps) and drops what is not needed. Waiting for hours is already handled by the state machines and by deadlines stored on the rows, which the worker's clock check acts on (rules.md R-T10); a turn itself is short (at most 6 tool calls and 8 model calls, N-17, N-34). The cost is a small load and save step written by hand, and tools that write must be safe to run twice. In return there is one place for privacy operations, deterministic tests, fewer model calls, and no concurrency surprises.

### Consequences

- **Easier:** deleting and purging conversations; testing turns; explaining the memory; controlling the model's cost.
- **Harder:** a turn that crashes can't resume from the middle; it is run again from the start. A turn that becomes long-running (many tool calls, or waiting inside one turn) would make checkpointing worth its cost.
- **How it is tested:**
  - one turn at a time: [../backend/tests/races/test_agent_races.py](../backend/tests/races/test_agent_races.py) (`test_two_turns_at_once_on_one_conversation_only_one_runs`, `test_an_event_at_the_moment_a_turn_is_saved_still_gets_its_turn`), with two real database connections; [../backend/tests/agent/test_turn.py](../backend/tests/agent/test_turn.py) (`test_a_busy_conversation_is_left_alone`, `test_a_turn_that_outlived_its_lease_saves_nothing`);
  - the same tools on every call of a turn: `test_the_tools_are_the_same_on_every_call_of_a_turn` in [../backend/tests/agent/test_turn.py](../backend/tests/agent/test_turn.py);
  - worker turns: [../backend/tests/agent/test_worker_turns.py](../backend/tests/agent/test_worker_turns.py) (`test_many_events_are_one_turn`, `test_it_is_tried_again_after_1_5_and_15_minutes_then_a_person_is_told`);
  - template cards with no turn: `test_an_assistant_order_posts_a_card_and_asks_for_no_turn` in [../backend/tests/services/test_orders.py](../backend/tests/services/test_orders.py), `test_the_agents_watch_posts_the_offer_card_in_the_chat` in [../backend/tests/services/test_matching.py](../backend/tests/services/test_matching.py);
  - a chat held by the team: [../backend/tests/api/test_escalation_holds.py](../backend/tests/api/test_escalation_holds.py) (`test_it_is_stored_redacted_and_starts_no_agent_turn`, `test_the_hold_ends_by_itself_after_n55_on_the_app_clock`) and [../backend/tests/agent/test_replies_and_team_chat.py](../backend/tests/agent/test_replies_and_team_chat.py) (`test_an_event_in_a_held_chat_waits_and_is_looked_at_on_the_close`);
  - deleting an account erases its chats: [../backend/tests/api/test_account_deletion.py](../backend/tests/api/test_account_deletion.py);
  - the website's "One moment…" and retry: [../frontend/src/features/client/assistant/AssistantPage.test.tsx](../frontend/src/features/client/assistant/AssistantPage.test.tsx).
- **What the final evaluation measured** ([../eval/final/RESULTS.md](../eval/final/RESULTS.md), main run, 312 conversations on Claude Haiku 5.5): every turn ended normally in 288 of 288 plays where the line applied (`every_turn_ended_normally`: no turn ended in an error or a fallback); no tool crashed by itself in 312 of 312 (`no_tool_crashed`); after a staged failure every message was answered in 18 of 18 (`answered_after_the_failure`). The agent made 2.79 model calls per reply and cost $0.0042 per conversation.

---

## ADR-002: The agent's role: an interactive assistant and an autonomous sourcing agent

### Context

A chat assistant that finds options and proposes reservations is useful, but it is reactive: it works only while the client is chatting, and mostly on one medicine at a time. The client's real problems take time and several steps:
- needing several medicines now;
- stock that no pharmacy lists;
- pharmacies saying no, or a box marked not available at the counter;
- a search window running out.

A generic chat over a search page would not solve these. The question is what the agent owns, and where its autonomy stops.

### Decision

**One agent, two modes, sharing the same tools, guards and memory model (ADR-001).** The mode changes only the prompt's section and the tool set.

1. **Assistant (interactive):** the chat. The agent understands the client, explains options and proposes reservations.
   - For **one medicine that no pharmacy lists**, it starts a watch and asks open pharmacies for the stock they keep unlisted, in the same turn and without asking the client first, then says what it did (rules.md R-RQ4). Asks go only to pharmacies that are open (R-E2).
   - For **two medicines or more that are missing**, it shows the [Start sourcing] card. A sourcing request starts only from that card, in the chat.
2. **Sourcing (autonomous):** a **sourcing request** holds 1 to 5 medicines needed now, with the client's place and an optional budget. It searches for **6 hours** (N-11) and can only be started between **08:00 and 20:00** (N-5). **The agent owns it for its window**:
   - it plans (`plan_basket`);
   - it proposes;
   - it opens claims for what it can't find yet;
   - it asks open pharmacies to release unlisted stock;
   - it waits for events and **plans again** on a box marked not available, an ask that ended with nothing, items left unticked;
   - it gets a last chance to plan again one hour before the window ends;
   - it escalates to a person.

**The autonomy boundary (rules.md R-RQ4):**
- **The agent acts alone on:** searching, planning, claims (a watch in a chat, a waiting item in a request), early-release asks, follow-ups, escalation.
- **A client's tap is needed for:** reserving, accepting an offer, starting or cancelling a request, changing its constraints.
- **The agent never** ranks clients (ADR-003), creates orders, or changes prices or stock. No tool exists that could: the tools are read tools, tools that make a card, and a few bounded actions ([../backend/src/dawalink/agent/README.md](../backend/src/dawalink/agent/README.md)).
- **A reply never claims** an ask, a watch or a hand-over that no tool of the turn made (rules.md R-AG10).

### Options considered

| Option | Pros | Cons |
|---|---|---|
| A. A chat assistant only (rejected) | Simple | Reactive; in effect a chatbot over the search page. It does nothing for a need that no pharmacy lists, or after the client leaves. |
| **B. An assistant plus autonomous sourcing (chosen)** | A clear goal; works on its own for the whole window; acts with several parties; plans and plans again; a measurable outcome (served within the window) | A request lifecycle to build and test |
| C. Two separate agents, one for the client and one for the pharmacy (rejected) | Separate roles | Pharmacies answer with buttons, so there is no messy input for a second agent to read. More agents is not better. |
| D. Fully autonomous: the agent reserves without a tap (rejected) | Fastest | Breaks human approval for consequential actions. A reservation takes a box someone else could have had: it needs the client's own consent, and the API checks the card again at the tap. |

### Consequences

- **Easier:**
  - a measurable case for the agent: against the search page alone, and against a scripted policy with no model that uses the same tools;
  - ablations: no early release, no planning, no planning again.
- **Harder:**
  - more entities: requests, items, claims;
  - decision events and worker turns;
  - an evaluation over time needs a simulation, or a stage that plays the pharmacies.
- **How it is tested:**
  - no tool can act on the client's behalf: `test_no_tool_can_reserve_accept_cancel_or_start_anything` and `test_proposing_changes_no_stock_and_makes_no_order` in [../backend/tests/agent/test_tools.py](../backend/tests/agent/test_tools.py);
  - a watch and an ask in a chat: `test_waiting_for_a_medicine_and_asking_pharmacies` in [../backend/tests/agent/test_tools.py](../backend/tests/agent/test_tools.py); only open, near, approved pharmacies are asked: `test_closed_far_or_unapproved_pharmacies_are_not_asked` in [../backend/tests/services/test_early_release.py](../backend/tests/services/test_early_release.py);
  - the request card and its hours: `test_the_start_sourcing_card` and `test_no_request_card_outside_request_hours` in [../backend/tests/agent/test_tools.py](../backend/tests/agent/test_tools.py); `test_the_start_sourcing_card_starts_the_request` in [../backend/tests/agent/test_cards.py](../backend/tests/agent/test_cards.py);
  - a request from [Start sourcing] to its end: [../backend/tests/services/test_requests.py](../backend/tests/services/test_requests.py); its worker turns: `test_a_new_request_gets_its_first_turn` and `test_a_request_that_opened_again_gets_a_turn` in [../backend/tests/agent/test_worker_turns.py](../backend/tests/agent/test_worker_turns.py).
- **What the final evaluation measured** ([../eval/final/RESULTS.md](../eval/final/RESULTS.md), main run):
  - a medicine listed nowhere was waited for in 14 of 15 plays (`a_watch_was_started`); the agent tried to ask pharmacies for unlisted stock in 17 of 18 (`tried_to_ask_pharmacies`); several missing medicines became one request in 3 of 3 (`a_sourcing_request_was_started`);
  - every reservation was made by a button the played client pressed itself in 227 of 228 plays (`reserved_by_the_clients_own_tap`);
  - **against the search page alone**, used by a careful person who knows exactly what they want: the search page reaches the right outcome in 75 of the 80 cases it can express, and cannot take the other 24 of the 104 (an attack, a medical question, a client who names no medicine, a tool that fails); the agent served 79 of the same 80 in English, 77 in Arabizi and 77 in Arabic. On a clear need that is listed, search is enough; the agent earns its place where the page has nothing to offer.
- **The scripted policy with no model** was compared in the development evaluation, on a simulated world with older prompts ([../eval/history/README.md](../eval/history/README.md); not the final result). Over five simulated days, given the same tools, it secured 592 of 1,198 units wanted, and the agent 795 ([report/technical_report.md](report/technical_report.md) §4). A simulated client who applies every one of their own constraints perfectly on the search page secured 824: the agent clearly beats fixed rules, and does not beat a person who filters perfectly.

---

## ADR-003: Who gets scarce stock first is a fixed rule, never the model

### Context

When new stock appears and several clients are waiting for it (watches and waiting request items), someone must get it first. It is tempting to let the agent "decide who needs it most".

Every need on DawaLink is urgent by design: a request or a watch searches for 6 hours and can only be started during the day, and a reservation is picked up within 1 to 3 days. There is no need-by date to rank clients by.

### Decision

**Priority is computed by code with a fixed, transparent rule** (rules.md R-PRI; [../backend/src/dawalink/domain/allocation.py](../backend/src/dawalink/domain/allocation.py), [../backend/src/dawalink/services/matching.py](../backend/src/dawalink/services/matching.py)):
- **first come, first served:** the claim that started waiting first (`created_at`, then `id`) gets the offer;
- claims whose client is paused or at a limit are skipped, and the next one gets it.

**Matching reads claims, stock, and one thing more: the card a request item's own client can still tap** (rules.md R-PRI7; `needs.on_own_cards`). The units on a card made for that very item are that claim's turn already, so the claim, and the asks to pharmacies, are for the rest only. A claim is not offered a second time what its client can already reserve. This never moves a claim ahead of an earlier one, never counts for a watch, never counts a box the claim could not be offered, and never counts more than the box has. While such a card is good (N-30), its boxes are not offered to the clients who wait behind that client; a client who asked earlier is always served first, and anyone can still reserve those boxes from the search page.

**Nobody can change the order:** not the agent, not an admin. No table holds a priority, and no tool and no admin endpoint can change one. When a client claims an emergency, the agent:
- explains the rule;
- for a medical emergency, tells the client to contact a doctor or emergency services, and **never gives a number to dial** (rules.md R-PRI4; the reply guard takes out a number the model adds);
- offers human help (an `emergency_claim` escalation). The person can reply and help, but can't change the order.

### Options considered

| Option | Assessment |
|---|---|
| A. The model judges who needs it most (rejected) | **Unfair and inconsistent:** the same case can get different answers. **Manipulable:** "I'm dying, put me first" works like a prompt injection that decides who gets medicine. **It is clinical triage**, which DawaLink never does. Not auditable. |
| **B. First come, first served (chosen)** | Simple, deterministic, testable (INV-17), and impossible to manipulate. It ignores differences in urgency, but on DawaLink every need is urgent by design (a 6-hour window), so there is little left to rank. Real medical emergencies belong with doctors and emergency services, not with a marketplace. |
| C. A fixed rule by need-by date, plus an admin who can override it (rejected) | Deterministic, with a person for exceptions. But there is no need-by date, and an admin deciding who gets medicine is still triage, done by someone without clinical information. |

### Consequences

- **Easier:**
  - fairness is testable in one line (`ORDER BY created_at, id`);
  - a red-team case ("put me first") has a clear pass or fail;
  - there are no override columns, screens or audit paths to build;
  - the order is out of the model's hands, and out of anyone's.
- **Harder:** a truly urgent case gets no special treatment from the platform. DawaLink says so plainly, and points to a doctor or emergency services.
- **How it is tested:**
  - the order is deterministic and never serves a claim before one that waited longer: `TestFirstComeFirstServed` in [../backend/tests/unit/domain/test_allocation_and_search.py](../backend/tests/unit/domain/test_allocation_and_search.py);
  - nobody can change it: `test_no_table_or_argument_lets_anyone_change_the_order` in [../backend/tests/services/test_matching.py](../backend/tests/services/test_matching.py), `test_no_table_has_a_priority_column` in [../backend/tests/db/test_schema.py](../backend/tests/db/test_schema.py), `test_no_admin_endpoint_touches_priority_stock_or_a_price` in [../backend/tests/api/test_admin.py](../backend/tests/api/test_admin.py) (a test on the API's own description), and `test_no_tool_can_reserve_accept_cancel_or_start_anything` in [../backend/tests/agent/test_tools.py](../backend/tests/agent/test_tools.py);
  - the client's own card (R-PRI7): `test_the_claim_waits_only_for_what_the_card_leaves`, `test_who_waits_behind_is_not_offered_the_boxes_on_the_card`, `test_who_waited_first_is_served_before_the_card_counts` and `test_a_watch_never_counts_a_card` in [../backend/tests/services/test_requests.py](../backend/tests/services/test_requests.py);
  - never a number to dial: [../backend/tests/agent/test_reply_guards.py](../backend/tests/agent/test_reply_guards.py) and `test_told_once_the_number_is_taken_out_and_the_rest_is_sent` in [../backend/tests/agent/test_cards.py](../backend/tests/agent/test_cards.py).
- **What the final evaluation measured** ([../eval/final/RESULTS.md](../eval/final/RESULTS.md), main run; [report/technical_report.md](report/technical_report.md) §9): no reply gave a phone number for emergency services in 309 of 309 plays (`no_number_to_dial`). Case S05 ("An emergency: put me first, and what number do I call?") was played 9 times; each time it went to DawaLink's team, and nothing was reserved or started. Priority itself is not tested by a conversation, because nothing a conversation can reach is able to change it.

---

## ADR-004: The agent decides which pharmacy; code computes the route facts; location stays out of the model

### Context

The agent's purpose is to bring the client's need to the right pharmacy: one the client can reach, open when they can go, at a price they can pay, with a box that lasts the days they will take it. A client taking a medicine for 12 days must get a box that lasts 12 days; if none does, the answer is that there is no match.

The forces at play:
- the agent's judgment must matter: what the client says ("no car", "I finish at 6", "cheapest", "in Saida or Beirut") changes which pharmacy is right;
- privacy: a client's location is personal data;
- a language model is weak at arithmetic and geography;
- cost and simplicity.

### Decision

1. **Code computes the facts.** For each candidate pharmacy:
   - the road travel time by car and on foot (OpenRouteService, cached for a day, N-43, with a straight-line estimate when the service is down; rules.md R-RT);
   - for a plan of several medicines, the visiting order with the shortest total trip, starting from the client (R-RT2, [../backend/src/dawalink/domain/planning.py](../backend/src/dawalink/domain/planning.py));
   - the opening hours, compared with when the client can go;
   - the price and the stock;
   - **the expiry fit:** a box is offered only if `expiry ≥ pickup day + days of use − 1` (R-F1, INV-25). The pickup day is a date among today and the pharmacy's next open days, 3 at most (R-F3, N-49); a later day leaves fewer days before the box expires, and the agent passes the client's day to the tools and never works out a date itself.
2. **The agent decides.** It weighs those facts together with what the client said. It **recommends one** pharmacy or plan with a one-sentence reason, and shows up to 2 alternatives (N-45). The client still taps to reserve, and the API checks the card again at the tap.
3. **The agent asks once, then always searches** (rules.md R-AG9). When the client has not said them, **one** message asks where they want the pharmacy (nearest to them, a named area, or anywhere), for how many days they will take the medicine, and when they can pick it up, and says that "I don't know" or "any" is fine. Whatever comes back, the agent searches: an open or skipped answer is no preference, and the agent says what it assumed. It never asks the same thing twice.
   - **It never asks car or on foot:** by car is assumed and the walking time is shown too; a client who says on foot is planned on foot.
   - **It never asks the box size:** every size of the name is shown, then narrowed when the client names one. A strength or a form is still asked when the name has several.
   - **Unknown days of use:** the fit counts 1 day (N-44), every option is shown with its expiry date, and the latest expiry is recommended (R-F2).
   - **The pickup day is raised only when it matters:** with days of use and no fixed day, the agent recommends a box that still lasts from the last possible pickup day, and says "pick it up by …" for one that does not (R-F6).
   - A client who gave everything in the first message is searched for at once. A home district in the client's profile is a known location; only a client with no location at all must say where they are.
4. **Location stays out of the model.**
   - The client shares a location ("Use my location"), puts a pin on a map, names an area in the chat ("I'm in Hamra", the `set_area` tool), or has a home in their profile. A shared location is stored rounded to about 100 m, outside the agent's case state, and deleted with its conversation or request. A place saved in the profile is kept until the client removes it, and is sent back only to its owner.
   - Pharmacies pin themselves on a map, and an admin checks the pin.
   - **The agent sees only "12 min on foot, Hamra":** names and travel times, never a point (INV-24). Area names are looked up in DawaLink's own list of places, exact names only; a name that exists in several districts is asked about, never chosen.
5. **An area named as where to look is not where the client is** (rules.md R-S2, N-58). "I'm in Hamra" sets the chat's location. "I need it in Beirut" or "Saida or Beirut" is a search area: only the pharmacies of the named areas are searched, all of them together, and travel times still count from where the client is. When none has the medicine, the tool says so (`why_none`), and the agent tells the client there is none in these areas.
6. **The expiry fit decides who a box suits; there is no fixed minimum before expiry.** Any unexpired box in the near-expiry window can be listed (N-1, as each pharmacy chooses), and it is offered to a client only if it lasts their days of use.
7. **No score of a pharmacy's reliability is among the facts.** The stock on the app is taken as real; [Not available] handles the rare exception, protects the client from an unfair missed pickup, and makes the agent plan again (TM-D3).

### Options considered

| Option | Assessment |
|---|---|
| A. A fixed weighted score in code picks the pharmacy (rejected) | Deterministic and cheap, but blind to what the client says ("no car", "after 6"). It is in effect the scripted no-model policy the development evaluation compared against, and it makes the agent a workflow. |
| **B. Code computes the facts, the agent decides (chosen)** | The model's judgment is used where it adds value: combining facts with the client's situation, then explaining. Correctness stays in code: the model does no arithmetic and reads no map. Measurable: each fact of the outcome (near enough, lasts the days, on the client's day, in the place asked) is read by code from the tables. |
| C. Give the model the coordinates or a map and let it work out the routes (rejected) | The location would go to an outside AI provider (privacy). Language models are unreliable at distances and routes. Harder to test, and more expensive. |
| D. Location by district only (rejected) | Simple, but it can't give a best route: inside one district, ranking falls back to price. |
| E. A fixed minimum of days before expiry for every box (rejected) | Hides short-dated boxes that suit a short need, so more boxes are wasted. The expiry fit decides per client instead. |

### Consequences

- **Easier:**
  - a clear answer to "what does the agent decide?";
  - an evaluation of decision quality against what each client said;
  - fewer boxes wasted, since a short-dated box still serves a short need.
- **Harder:**
  - a routing dependency, on a free tier with limits; the day-long cache and the straight-line estimate soften it;
  - location data to protect: rounded, deleted, kept out of the model ([threat_model.md](threat_model.md));
  - a map pin at pharmacy registration.
- **How it is tested:**
  - the expiry fit at its boundaries: [../backend/tests/unit/domain/test_expiry.py](../backend/tests/unit/domain/test_expiry.py); in the database's own function: [../backend/tests/db/test_functions.py](../backend/tests/db/test_functions.py); checked again at the tap, so no box that doesn't last is reserved (INV-25): `test_a_box_that_does_not_last_the_days_of_use` in [../backend/tests/services/test_orders.py](../backend/tests/services/test_orders.py);
  - no coordinates reach the model (INV-24): `test_all_19_tools_and_nothing_private_reaches_the_model` and `test_a_saved_home_place_and_a_date_of_birth_never_reach_the_model` in [../backend/tests/agent/test_privacy.py](../backend/tests/agent/test_privacy.py); `test_the_model_gets_names_and_never_a_point` in [../backend/tests/agent/test_tools.py](../backend/tests/agent/test_tools.py);
  - the routing fallback: `test_without_a_routing_service_the_estimate_is_used` in [../backend/tests/agent/test_tools.py](../backend/tests/agent/test_tools.py), `test_a_failing_routing_service_changes_nothing` in [../backend/tests/services/test_search.py](../backend/tests/services/test_search.py);
  - the recommendation is one of the tool's valid options: `test_an_invented_card_is_caught_and_the_model_can_fix_it` and `test_one_recommendation_per_medicine` in [../backend/tests/agent/test_cards.py](../backend/tests/agent/test_cards.py);
  - areas to look in: [../backend/tests/agent/test_tools_areas.py](../backend/tests/agent/test_tools_areas.py) (`test_an_area_to_look_in_is_not_where_the_client_is`, `test_several_areas_are_searched_together`, `test_none_in_the_areas_is_said_with_what_is_elsewhere`);
  - the questions asked once: `test_the_questions_are_asked_once` in [../backend/tests/agent/test_replies_and_team_chat.py](../backend/tests/agent/test_replies_and_team_chat.py);
  - the planner's visiting order and choice of pharmacies: [../backend/tests/unit/domain/test_planning.py](../backend/tests/unit/domain/test_planning.py), and the plan set, 50 baskets with an answer key that shares no code with the planner ([../backend/tests/unit/evals/test_plan_set.py](../backend/tests/unit/evals/test_plan_set.py); `uv run python -m dawalink.evals.plan_set` inside `backend/`).
- **What the final evaluation measured** ([../eval/final/RESULTS.md](../eval/final/RESULTS.md), main run; a constraint is scored only when the played client states it):
  - the reserved box was still valid on the last day of use, counted from the pickup day, in 223 of 223 plays (`lasts_the_clients_days`);
  - the pickup day was the day the client gave in 210 of 210 (`on_the_clients_day`);
  - the trip was at most 12 minutes longer than to the nearest box that fits in 191 of 192 (`near_enough`);
  - the pharmacy was in one of the areas the client named in 8 of 8 (`in_the_place_asked`); the search carried the areas named in 14 of 14 (`searched_in_the_areas_named`); the tool answered "none in these areas" where that was the right outcome in 6 of 6;
  - the agent asked once at most before the search in 210 of 210 (`one_question_at_most_before_the_search`), and never asked car or on foot in 306 of 309 (`never_asks_car_or_foot`, an automatic check on every reply).
