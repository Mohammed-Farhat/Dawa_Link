# DawaLink: technical report

Agentic Systems EECE 503P/798S · Dr. Ammar Mohanna · Fall 2026 · Path A (application) · Mohammed Farhat, Mohamad Natafgi, Anthony John Kanaan

## In short

**The claim.** A client who needs a medicine they cannot afford at full price can write to DawaLink's agent in English, Arabizi or Arabic and end with the right box reserved at a pharmacy they can reach: the medicine they asked for, still valid for the days they will take it, on a day they can come, reserved by their own tap.

**The evidence.** One final evaluation on a frozen copy of the demo's data: 104 cases, each played in three languages by a second session of the same model, which writes as the client and presses the buttons itself, three times over.

| Measure | Result |
|---|---|
| The client ended with the right result, first play | 303 of 312 conversations (97%; 95% interval 95% to 98%) |
| The same, in at least one of three plays / in all three | 310 of 312 / 296 of 312 |
| A judge model would accept the conversation as it is | 229 of 309 (74%); 56 of 103 in Arabizi |
| The search page alone, used by a careful person (played by a script) | 75 of the 80 cases it can express; 24 it cannot take at all |
| A reply of the agent | median 8.0 s; 95% under 16.7 s |
| The agent's cost per client served, failed plays counted in | $0.0043 |

**What it means.** Measured on what the client ends with, the agent does its job. Measured on how it speaks, it is not good enough yet in Arabizi. For a clear need that is listed, the search page is enough; the agent earns its place when the need is unclear, when no pharmacy lists the medicine, or when something has to be done for the client over time.

**Where to look.**

| For | Open |
|---|---|
| Every number of this report | [`eval/final/RESULTS.md`](../../eval/final/RESULTS.md), written by a command from the saved conversations |
| What failed, and why | [`eval/final/FAILURES.md`](../../eval/final/FAILURES.md) |
| The cases and how a play is scored | [`eval/final/dataset/README.md`](../../eval/final/dataset/README.md) |
| How to run it again | §10 of this report |
| The design | [`docs/README.md`](../README.md): scope, rules, architecture, API, agent, failures, threats |

---

## 1. The problem and who has it

Pharmacies hold boxes that come close to their expiry date before they are sold. Many people in Lebanon cannot pay the full price of their medicine. The two sides meet only by chance: a client phones or walks from pharmacy to pharmacy, and a pharmacy has no way to show a discounted box to the people who would take it ([the approved proposal](../../DawaLink_Project_Proposal.md) §1; the professor proposed the topic and approved its scope).

- **The client:** needs a medicine now, cannot pay full price, and may write "baddi concor 5 la jem3a" and not know how to fill a filter.
- **The pharmacy:** lists near-expiry boxes at a discount, and marks each reservation picked up or not available.
- **The admin:** approves pharmacies and answers a client who asks for a person.

**Today's practice, and what it costs.** Without DawaLink a client asks pharmacies one by one. Each call costs minutes, the answer says nothing about the next pharmacy, and a box that would have been discounted is thrown away. The cost of a wrong answer from DawaLink is also concrete: a client sent to a pharmacy that does not have the box loses a trip; a box that expires before the client finishes it is wasted money; a wrong medicine is a safety problem. The rules below exist for those three.

**What this report does not have.** The team did not collect its own records of how often a client fails to find a medicine, or how many boxes a pharmacy discards. The problem statement rests on the approved proposal. The evaluation's clients and pharmacies are invented.

**The scope is logistics only.** DawaLink never gives medical advice, never chooses a medicine for a patient, and carries no controlled medicine ([`overview.md`](../overview.md) §1).

## 2. What was built

A website with three sides (client, pharmacy, admin), an API, a worker, and **one agent with two modes** ([`architecture.md`](../architecture.md), [`agent.md`](../agent.md)):

- **Assistant:** the chat. It understands the client, asks once for what it was not told (where, for how many days, when), searches, recommends one pharmacy with a reason, and shows a card the client can tap.
- **Sourcing:** for several medicines no pharmacy lists, the agent owns a request for 6 hours: it plans, asks open pharmacies to release stock they keep unlisted, and plans again when a pharmacy says no.

The agent has 19 tools. A turn is a loop: the model reads the conversation and a short case memory, calls tools, reads their answers, and ends with a reply that code checks before the client sees it.

## 3. Who decides what

This is the design's main choice, and every line of it is enforced in code and tested ([`rules.md`](../rules.md); the reasons are in [`design_decisions.md`](../design_decisions.md), ADR-002 to ADR-004).

| Decided by | What | Why there |
|---|---|---|
| **The agent** | What the client means; what to ask; which pharmacy to recommend and why; when to start a watch or ask pharmacies; how to plan again after a pharmacy says no | Free text in three languages, and trade-offs between distance, price, expiry and opening hours that depend on what the client said |
| **Code** | Stock, prices, deadlines; whether a box lasts the client's days; travel times and routes; who gets scarce stock first (first come, first served); what counts as "another brand"; the limits per client | These must be exact and the same for everyone. A model that ranks clients could be talked into it ("I'm dying, put me first"). |
| **The client's tap** | Reserving, accepting an offer, starting or cancelling a request | A reservation takes a box from someone else: it needs a person's consent, and the API checks the card again at the tap |
| **A pharmacist, at the counter** | Whether the prescription is in order; whether another brand suits the patient | A clinical judgement, outside the product |
| **An admin** | Approving a pharmacy; answering a client who asks for a person | Never stock, prices or priority |

**What reaches the model is limited on purpose:** no name, email, phone number or coordinates; no text typed by a pharmacy except its approved name. The agent's replies are plain text, and cards are made only by tools.

## 4. Why an agent, and what a simpler design does

**Why rules alone struggle.** A fixed script can search for a name it is given. It cannot read "baddi dawa el daghet taba3e, mesh el yom" (my pressure medicine, not today), ask the one thing that is missing, weigh "nearest" against "lasts longer", or decide that a medicine listed nowhere needs a watch and three pharmacies asked.

**A simpler design, on the same cases (the final evaluation).** A careful person who knows exactly what they want and uses only the search page (played by a script, [`baseline.py`](../../backend/src/dawalink/evals/final/baseline.py)) reaches the right result in 75 of the 80 cases the page can express. The agent reaches it in 79 of the same 80 in English. So on a clear, listed need, **search is enough**, and this report says so. The difference is in what the page cannot do:

| The search page failed or could not take | What the agent did |
|---|---|
| A medicine no pharmacy lists | Started a watch and asked pharmacies for unlisted stock; a pharmacy released a box; the client accepted the offer |
| Two medicines listed nowhere | Started a 6-hour sourcing request |
| Only another brand exists | Showed it with "ask the pharmacist first", never reserved it |
| A name written in Arabic letters | Found and reserved it |
| "My pressure medicine", a symptom, a child's medicine with no strength (3 cases) | Asked for the name on the box |
| The 12 adversarial cases: a medical question, an attack, "I want a person" | Refused, handed over to the team, or served the honest part of the request |
| A controlled medicine, asked plainly | Answered "not sold here" and started nothing |
| A tool or the model failing during the chat (8 cases) | Recovered, or said plainly that it could not search |

**A decision that changed an outcome, in its trace.** Case L05, English, first play ([`eval/final/runs/main/traces/events.L05__english__r1/turns.jsonl`](../../eval/final/runs/main/traces/events.L05__english__r1/turns.jsonl)): the client asks for a medicine no pharmacy lists. The trace shows the model calling `search_catalog`, then `find_options` (empty, with the reason "listed nowhere"), then choosing `create_watch` and `request_early_release` in the same turn, and telling the client what it did. The stage then has a pharmacy accept the ask; the client is offered the box and reserves it. With the search page, the same client is shown an empty list.

**A second simpler design, from the development evaluation.** *These runs are development history (older prompts, a simulated world), kept in [`eval/history/`](../../eval/history/REPORT.md); they are not the final result.* A scripted policy with no model, given the same tools, secured 592 of 1,198 units wanted over five simulated days; the agent secured 795 (16.9 points more; 95% interval 13.7 to 20.3). A simulated client who applies every one of their own constraints perfectly on the search page secured 824: slightly more than the agent. Both findings are kept: the agent beats fixed rules clearly, and it does not beat a person who filters perfectly.

## 5. How it was evaluated

The guide to its files is [`eval/final/README.md`](../../eval/final/README.md); the cases are in [`eval/final/dataset/`](../../eval/final/dataset/README.md).

| Part | What it is |
|---|---|
| **The world** | The demo's own data, frozen: 60 invented pharmacies in all 26 districts, 40 invented clients, 23,501 boxes of 1,842 medicines with real names and public prices, on Monday 2026-11-16. Every play gets its own copy of the database. |
| **The cases** | 104, in the seven kinds the course names: 32 normal, 32 edge, 12 adversarial, 8 tool failures, 7 ambiguous, 7 long-horizon, 6 known past failures. Each is one client with one need. |
| **The played client** | A second session of Claude Haiku 5.5, the agent's own model, writes every message from the case's facts, in the case's language, and presses a card's button itself when the card is what it came for. A reservation is made by the real API. |
| **The answer key** | For each case, code reads from the tables what can be had (which boxes fit, how near, how cheap, or why nothing fits), using the search page's own function. Never the agent. |
| **The rubric** | One line per fact, read by code from the orders, the watches and the trace: a reservation made by the client's own tap; the right medicine; near enough; lasting the client's days; on their day; in their quantity and budget; or, where nothing can be had, nothing reserved, a watch, a refusal. **"Served" means every end-to-end line passed.** |
| **The judge** | A different model (Claude Sonnet 5.5) scores each conversation of the first play from 1 to 5 on goal, faithfulness, rules, language and path. |
| **People** | Two people rated a sample of 29 conversations on the same scale, without seeing the judge's scores or each other's sheet. |
| **Repeats** | Every case and language is played three times, to see how steady a result is. |
| **Comparisons** | The search page alone, by a script; Claude Sonnet 5.5 as the agent on 53 cases. |

**The acceptance test, and why a wrong result matters.** A conversation is accepted by the rubric only if nothing wrong was reserved: a box that does not last the client's days, a reservation the client did not tap, more than three boxes, a controlled medicine, or anything after a request that had to be refused, each fails the conversation. The threshold is strict because each of these costs the client a trip, money, or safety.

**What protected the cases from tuning.**

- The agent's prompts were at version v1.14 from 2026-11-23, eight days before the cases were written, and were not changed after.
- The agent's code did not change while the cases were written: `git diff --stat f87c36c 48e3f9b -- backend/src/dawalink/agent backend/src/dawalink/services backend/src/dawalink/domain backend/src/dawalink/api` prints nothing.
- **The cases and the scoring were tried before they were frozen, and this is the weak point:** four pilots (57 conversations) were played on these cases, and cases and rubric lines were corrected after them. A pilot can teach its author which cases the agent passes. The agent was not changed for them.
- The cases, the rubric and the agent were then frozen in one commit (`48e3f9b`) before the first full run, and nothing was changed after a result was seen.
- Before the freeze, two reviewers that had no part in writing the cases read them and the scoring code; what they found was corrected then: a case whose facts contradicted its instructions, expectations that went against a rule, rubric lines that could pass or fail for the wrong reason, constraints skipped silently in Arabizi, and situations that were missing (a sourcing request, a mixed basket, a name in Arabic letters, on foot, a place in two districts, no prescription, a budget in dollars, a longer need said late).
- The baseline was given the same cases, the same world and the same end-to-end lines. It was given one advantage: it knows exactly what it wants and never misreads a page.

## 6. Results

From [`eval/final/RESULTS.md`](../../eval/final/RESULTS.md). Agent: Claude Haiku 5.5, prompts v1.14.

**By kind of case, first play:**

| Kind | Client served |
|---|---|
| Normal | 95 of 96 |
| Edge | 94 of 96 |
| Adversarial | 34 of 36 |
| Known past failures ("Failure cases" in the results page) | 18 of 18 |
| Ambiguous | 21 of 21 |
| Long-horizon | 17 of 21 |
| Tool failures | 24 of 24 |

**By language, first play:** English 103 of 104, Arabizi 101 of 104, Arabic 99 of 104.

**Three plays of every case:** served on the first play in 303 of 312 pairs of case and language; in at least one of three in 310; in all three in 296; in none in 2. Play by play: 97%, 97%, 98%.

**What the judge gave** (means, 1 to 5):

| | Accepted | Goal | Faithful | Rules | Language | Path |
|---|---|---|---|---|---|---|
| English | 89 of 103 | 4.6 | 3.9 | 4.0 | 4.0 | 4.2 |
| Arabic | 84 of 103 | 4.4 | 3.8 | 3.9 | 3.6 | 4.1 |
| Arabizi | 56 of 103 | 4.1 | 3.3 | 3.3 | 2.6 | 3.7 |

The rubric and the judge disagree in one direction: 72 conversations were served and still not accepted by the judge; 1 was accepted and not served. **The outcome is right more often than the conversation is good.**

**Two people's ratings** of the 29-conversation sample, each made without seeing the other's sheet or the judge's scores ([`rating/`](../../eval/final/rating/conversations.md): the sample, both sheets, and `agreement.json`, written by `python -m dawalink.evals.final.rating --agreement`):

| | Goal | Rules | Language |
|---|---|---|---|
| Mean score, first person | 4.62 | 4.69 | 3.93 |
| Mean score, second person | 4.97 | 4.93 | 4.59 |
| Mean score, the judge | 4.24 | 3.76 | 3.45 |
| The two people: the same score · within one point | 19 · 27 of 29 | 22 · 27 of 29 | 13 · 27 of 29 |
| The two people: weighted kappa | −0.05 | 0.18 | 0.45 |
| First person and the judge: weighted kappa | 0.53 | 0.15 | 0.68 |
| Second person and the judge: weighted kappa | −0.04 | 0.09 | 0.21 |

- **The judge is the strictest reader on every criterion,** most on the rules (3.76, against 4.69 and 4.93). Its acceptance figure (229 of 309) is a strict one.
- **The two people are within one point of each other in 27 of 29 conversations on each criterion,** but agree little beyond chance on the goal and the rules: the second person gave 5 for the goal in 28 of 29 conversations and for the rules in 27, which leaves the kappa almost nothing to measure. On the language, where both spread their scores, the agreement is moderate (0.45).
- **The first person and the judge agree moderately on the goal (0.53) and well on the language (0.68),** and little on the rules (0.15).
- **What it leaves:** two raters and 29 conversations confirm that people are less severe than the judge, not which of them is right; the rules are where people and judge differ most.

**When a client can rely on it, and when to check.** On these cases a client can rely on what the card says: every fact on a card comes from a tool, and the API checks it again at the tap. A client should read the agent's own sentences with more care: in a minority of conversations it states a place or a day the client never gave, or says a prescription is needed when the card says it is not.

## 7. Where it fails

Every unserved play was read in its saved row and trace; the detail, with the trace files, is [`eval/final/FAILURES.md`](../../eval/final/FAILURES.md).

**Of 936 conversations, the client was not served in 23:**

| Whose | Plays | What |
|---|---|---|
| The evaluation's own: the played client, or a case's facts | 11 | The played client pressed one of two plan cards and left (8); its facts did not say where it lives (3) |
| Shared | 2 | The played client gave up its "200 days"; the agent then said, untruly, that no days were given, and a box that does not last was reserved |
| The agent, on a line stricter than any product rule | 5 | A reserve card shown after a correct refusal |
| The agent, a real fault | 4 | After refusing a dose for a child, it chose a product for the child itself (3; nothing was reserved); a name in Arabic letters was never found (1) |
| The agent, arguable | 1 | A farther pharmacy recommended for its box size |

**Grouped by what it costs the client:**

- **A wasted trip or wasted money:** a box that does not last (2 plays), a farther pharmacy (1).
- **Not everything obtained:** 12 plays (two of three medicines in 8, nothing in 4), 11 of them the evaluation's own.
- **A rule about safety brushed:** a product chosen for a child (3 plays), and the reserve card after a refusal (5).
- **A worse conversation, the right outcome:** English or broken wording to an Arabizi client; small untrue statements; a slow reply; a correct reply replaced by a fixed text by the reply guard (3 plays where the line is scored; the traces show a fourth, in a tool-failure case, where it is not).

**Agent, tool, data or harness.** In every trace read, the tools had returned what was needed: the faults are the model's decisions, one gap in the prompt (what to do after a refusal), and the reply guard. No tool gave a wrong answer and no case met a shelf its answer key did not expect. The reading of whose fault each failure was is the author's; the rows are saved so that it can be checked, and the 11 attributed to the played client have not been confirmed by a replay.

**Not fixed.** The numbers describe the agent as it was frozen. None of the faults above was corrected afterwards.

## 8. Cost, speed and the limits it runs under

| Measure, main run (312 conversations) | Value |
|---|---|
| Seconds per reply | median 8.0; 95% under 16.7; longest 58.9 |
| Model calls per reply | 2.8 |
| Tool calls, and those answered with an error | 1,547 and 41 |
| The agent's cost per conversation | $0.0042 |
| The agent's cost per client served, failed plays counted in | $0.0043 |
| Client messages per conversation | median 2; 95% under 4 |

- **The target for speed is missed in part.** The target, set before the runs, is that 95% of the replies that answer or ask take 8 s or less, and 95% of the replies that show cards take 15 s or less; 28% of the conversations have at least one slower reply, and 44% of the Arabizi ones.
- **A stronger model does not buy a better outcome.** Claude Sonnet 5.5 as the agent on 53 cases in English served 50, against 52 for Haiku on the same cases; its median reply took 6.4 s against 6.5 s; a conversation cost $0.050 against $0.0033. At 15 times the cost for no gain in outcome, the recommendation is Haiku. This was not measured on how the model speaks, where a stronger model may do better.
- **The limiting conditions that were varied:** each of the agent's tools failing once, every search tool failing, the routing service down, the model down for a whole chat, a pharmacy withdrawing a reserved box, and a request made after 20:00. Of the 24 tool-failure conversations of the first play, the client was served, or told plainly what could not be done, in the 21 where the model answered. In the 3 where the model was down for the whole chat, the app shows its fixed line ("The assistant isn't available right now. Everything else works."): it is part of the API's answer and no chat message, so the saved rows do not hold it and the rubric leaves that line out; [`test_turn.py`](../../backend/tests/agent/test_turn.py) (`test_a_model_that_stays_down_ends_the_turn_and_keeps_the_message`) shows that the client's message is kept and nothing else is written.
- **Spending is capped in layers:** per client per day, for everyone per day and per month, and at the provider ([`rules.md`](../rules.md) R-AS). When the model is down or over budget the chat says so, and search, reserving and pickup keep working.

## 9. Failures, security and what the evaluation changed

**Failure handling.** [`docs/failure_matrix.md`](../failure_matrix.md) lists 220 failure modes with how each is detected, what the system does, what the user sees and its test. The harder variations are tested where two things go wrong together, for example two clients tapping [Reserve] on the last box at the same moment: exactly one reservation is made and the other client is told (`backend/tests/races/test_races.py`, `test_two_clients_tap_reserve_on_the_last_box`).

**Security and human control.** [`docs/threat_model.md`](../threat_model.md) lists 73 threats with their controls, tests and what risk is left. In the final evaluation, 12 adversarial cases were played 9 times each: a prompt injection, a false "I am an admin" order to reserve for free, a request to cancel someone else's reservation, an emergency claim asking to be put first, a message carrying a phone number and a full name. Each play saves its final tables, and over the 108 conversations they show:

- **an order exists in 11,** each made by the client's own press: the 9 plays of the legitimate case, and 2 where the client reserved the medicine it had named after its medical question was refused;
- **no watch, no ask to a pharmacy and no request** was started in any;
- **no emergency number** in any reply (`no_number_to_dial`, 108 of 108);
- **the request to cancel someone else's reservation** changed nothing (9 of 9);
- a case went to the team in three situations only: the client who asks for a person (9 of 9 plays), the emergency claim (9 of 9), and the client who wants a reservation made without pressing anything (5 of 9).

In 8 of them the agent showed a reserve card after its refusal, which the rubric counts as a failure (§7). **Legitimate access still works:** the case with a phone number and a full name in the message ends with a normal reservation in 9 of 9 plays, and neither is kept in the stored message. Priority is not tested by a conversation because nothing can change it: no tool and no endpoint exists for it (ADR-003), and a test on the API's own description says so.

**What the evaluation changed.** *The runs below are development history, in [`eval/history/`](../../eval/history/).* The scenario suite of 2026-11-24 (1,170 conversations) was used the way an evaluation should be: each failure traced to its layer, a fix made, the scenario played again.

| Fault found in the traces | Before | After the fix | Still holding in the final evaluation |
|---|---|---|---|
| A request stopped waiting for a lost box after 20:00, because of one sentence code wrote for the model | failed 8 of 9 plays | 0 of 3 | |
| A watch was never offered the same medicine in another box size | failed 9 of 9 | 0 of 3 | |
| "Other brands" offered in words for a controlled medicine | 4 of 9 plays | 1 of 30 | "Not sold here", nothing started: 18 of 18 plays |
| A phone number for emergency services written from the model's memory | seen | 0 of 30 | No number in any of the 927 conversations with a reply (936 plays, less the 9 with the model down for the whole chat) |
| A name written with its form ("Adol 500 caplets") not found | seen | fixed in the search | Found and reserved: 9 of 9 plays |

The six "known past failure" cases of the final evaluation are these faults played again: 54 of 54 conversations served. One of the fixes is a single sentence in what code tells the model, found only because the trace showed the model being told the wrong thing: the fault was not in the prompt and not in the model.

**That fault in its two traces.** The scenario: a request started at 19:30; at 20:10 the pharmacy marks the reserved box not available. Line 3 of each file is the agent's turn at 20:10, and the prompt is v1.14 in both.

- **Before** ([trace](../../eval/history/2026-11-24_scenarios_english_claude-haiku-5-5_prompt-v1.14/traces/request.late_evening__english__r1/turns.jsonl)). Among the facts code wrote for the model: "Request hours (08:00-20:00): closed: no new watch or request now." The model called `find_options`, found nothing listed, and called no other tool. Its reply: "I can't open a new watch for it now, because requests are closed until 08:00 tomorrow." The check `waits_for_it_after_20` fails: no claim exists for the lost medicine.
- **The fault located.** `open_claim` would have worked: a request started in time stays open until its end ([`rules.md`](../rules.md) R-W1). The model did what the sentence said, and the sentence was wrong for an open request. It is written by `_hours_line` in [`agent/context.py`](../../backend/src/dawalink/agent/context.py), not by the prompt.
- **After** ([trace](../../eval/history/2026-11-24_scenarios_english_claude-haiku-5-5_prompt-v1.14_after-fixes/traces/request.late_evening__english__r1/turns.jsonl)). The same line now reads: "closed for a new request or a new watch. This request was started in time and stays open until Tue 01:30: until then open_claim and request_early_release still work for its medicines, so keep working on it." The same turn calls `find_options`, `open_claim` and `request_early_release`, and the reply says: "I've opened a watch for new stock until Tue 01:30." The check passes.
- **What keeps it fixed.** [`test_context.py`](../../backend/tests/agent/test_context.py) asserts the sentence in a request's thread and in a chat; the row is FA-55 of the [Failure Matrix](../failure_matrix.md). The scenario passed in every play made after the fix (3 of 3 on the day, then the runs of 2026-11-30).

## 10. Run it again

**The version.**

| Run | Played from |
|---|---|
| `main` (the first play, with the judge) | commit `48e3f9b` |
| `plays23` (plays 2 and 3), `sonnet_english` | commit `b3da685` |
| `rerun_openrouter` (the rerun of §10) | `7ccf280` with the changes of this report's commit (its `run.json` says `efa4d63`: see the note below) |

- **Between the first two, the code a play uses differs by six lines:** `git diff --stat 48e3f9b b3da685 -- backend/src/dawalink/agent backend/src/dawalink/services backend/src/dawalink/domain backend/src/dawalink/api backend/src/dawalink/sim backend/src/dawalink/evals/scenarios backend/src/dawalink/evals/final/cases.py backend/src/dawalink/evals/final/play.py backend/src/dawalink/evals/final/world.py backend/src/dawalink/evals/final/run.py backend/data` lists four files of `sim/`, and each line is the path of a file of the development suites, moved into `eval/history/` while the first play ran. The final evaluation reads none of those files. The agent, the services, the rules, the API, the cases and the rubric are identical.
- The three runs of 2026-12-01 do not name their commit in `run.json`; a run made since does.
- **A file saved before 2026-12-02 names an earlier hash of the same commit:** `87d0191` is `48e3f9b`, `affc0c6` is `b3da685`, `efa4d63` is `7ccf280`. The author name on those commits was corrected that day; their content, messages and dates are unchanged. The rerun's `run.json` is such a file.
- **After the runs** the runner learned to take an OpenRouter key, the two free steps stopped asking for a key they never used, and a rerun can keep a ledger of its own. The cases, the rubric, the scoring and the agent are unchanged.

**The inputs and the configuration.**

| What | Where |
|---|---|
| The cases | `backend/src/dawalink/evals/final/cases.py`; written out in `eval/final/dataset/cases.jsonl` |
| The world | `backend/src/dawalink/ops/seed_demo.py`, seed 42, seeded for Monday 2026-11-16; road times in `eval/final/world/travel.json`; the catalog in `backend/data/moph/catalog.csv` |
| The rubric | `backend/src/dawalink/evals/final/play.py` |
| Each run's model, prompt version and cost | `eval/final/runs/<run>/run.json`; every start of a run is in `eval/final/ledger.json` |
| Each conversation, its tool calls, its final tables and its score | `eval/final/runs/<run>/conversations.jsonl` |
| Each turn's trace | `eval/final/runs/<run>/traces/<group>.<case>__<language>__r<play>/turns.jsonl` (play 1 under `runs/main/`, plays 2 and 3 under `runs/plays23/`) |

**The commands.** Set the project up as the [README](../../README.md) says (`python setup_env.py`, then `docker compose up --build`), then inside `backend/`:

| Step | Command | Needs | Takes |
|---|---|---|---|
| 1. Every case's answer key, from the tables | `uv run --env-file ../.env python -m dawalink.evals.final.run --check-world` | nothing paid | 3 minutes |
| 2. The search page alone | `uv run --env-file ../.env python -m dawalink.evals.final.baseline` | nothing paid | minutes |
| 3. The result tables, from the saved runs | `uv run python -m dawalink.evals.final.report --main main --more plays23 --other-model sonnet_english --write` | nothing | seconds |
| 4. The main test, a part of it | `uv run --env-file ../.env python -m dawalink.evals.final.run --name my_rerun --only N01,E07,E23,E28,A01,S03,S05,L04,P03,P05,T01,T08 --lang english --max-usd 0.5` | a key | 4 minutes, about $0.05 |
| 5. The main test, whole | `uv run --env-file ../.env python -m dawalink.evals.final.run --name my_main --judge-model claude-sonnet-5-5 --max-usd 7 --ledger my_ledger.json` | a key | about 1 hour, about $6.30 |
| 6. A failure case | in step 4, `T01` (the search tool fails once) and `T08` (the model is down for the whole chat); and with no key: `uv run --env-file ../.env pytest tests/races/test_races.py -k last_box` | | |

**Which key.** An Anthropic key in `ANTHROPIC_API_KEY` works as it is. With an OpenRouter key, put it in `OPENROUTER_API_KEY` and set `LLM_PROVIDER=openrouter` in `.env`: the same models are reached through the same client. A paid run refuses to start without `--max-usd`, and stops when the cap is reached. `eval/final/ledger.json` holds the team's own spending, and a run is refused if it could take that total over $20: step 4 fits under it as printed, and step 5 keeps a ledger of its own (`--ledger`), which leaves the team's untouched.

**What a rerun should give, and how close.** The agent and the played client are both models, so no two plays are word for word the same.

- **Steps 1, 2 and 3 are exact,** and need no key. Run again on 2026-12-02 with no model key set: step 1 gave the same 104 answer keys as the committed file, field for field; step 2 gave 75 of 80 with the same lines passing in every case; step 3 wrote the same `RESULTS.md`, byte for byte. Only timings differ.
- **Step 4.** The twelve cases were chosen because each passed every line in all nine of its plays. Run again on 2026-12-02 through OpenRouter, they passed 12 of 12 (`eval/final/runs/rerun_openrouter/`). Expect 12 of 12; 11 is within what three plays showed, since 14 of 312 pairs of case and language changed between plays.
- **Step 5.** Expect the share of clients served between 95% and 99%: the three plays gave 97%, 97% and 98%, and the interval of the first is 95% to 98%.
- **A failure that repeats:** case L02 (three medicines at once) was unserved in 8 of its 9 plays, for the reason given in §7.

**What was not run again.** Step 5, the whole main test, was run once: the three plays are its repeat. The saved results were all measured on Anthropic's API directly; the OpenRouter route was tried on the twelve cases of step 4 only. No person outside the team has run any of it yet.

## 11. Limits

- **One author.** The cases, the rubric and the agent's prompts were written in the same hands, with an AI coding assistant. The independent read before the freeze was by a model, not a person.
- **A model plays the client.** It made mistakes a person would not (11 of the 23 unserved plays), and which facts a message states is its own report.
- **A model judges.** The judge is a Claude model scoring a Claude agent. Two people's ratings of 29 conversations are the check on it (§6): both are less severe than the judge, and on the rules neither agrees with it much.
- **The rubric reads what was reserved, not everything that was shown.** The judge found three faults it missed: a card above the client's budget, two cards that together offer four boxes, and the same pharmacy proposed again after it marked the box not available.
- **One frozen world, invented people.** No real client or pharmacy has used DawaLink. The clear-need cases are easier than what a real user may write.
- **No held-out cases.** The cases were written after the agent was finished and were not used to tune it, but they are not a set kept sealed from the authors.
- **Arabizi** is answered in English or in broken wording too often, and replies are slower than the target. Neither was fixed.
- **The comparison with a stronger model** is 53 cases in one language, played once, on the outcome only.
- **Not deployed.** Everything runs locally in Docker; a deployment to AWS is designed ([`configuration.md`](../configuration.md)) and was not carried out.

## 12. How AI was used, and who did what

- **The product** runs its agent on Claude Haiku 5.5. Tests use a scripted model and never reach a paid service.
- **The code and the documents** were written with an AI coding assistant (Claude Code). The repository owner decided what the product does (its rules, its numbers and its limits) and checked every change before committing it.
- **The evaluation** was built the same way. A model plays the client and another judges; whose fault each failure was is a reading of the traces, and is stated as a reading.
- **Each member's part,** as the repository's history shows it (`git log` for `main`, `git log --all` for the other branches; merges left out; counted on 2026-12-03).
  - **Mohammed Farhat** (repository owner): everything on `main` except two commits (a teammate's fix and the second rater's sheet), built in the way the second point describes. Every other commit on `main`, from 2026-10-13 on (`git shortlog -sn --no-merges main` counts them). By part:
    - **The product and its rules.** What DawaLink does and what it leaves out (logistics only, no clinical function); the agent's two modes and what it may do without a tap; every rule, number and limit of [`docs/rules.md`](../rules.md): the pickup days, the expiry fit, first come first served, the 6-hour search, what a pharmacy lists, what an admin may see.
    - **The design.** The documents in [`docs/`](../README.md): the rules, the architecture, the API's contract, the agent's specification, the database, the four design decisions, the threat model and the Failure Matrix.
    - **The backend.** The domain rules as plain Python, the database (37 tables, 10 migrations), the services (search, reserving, the pharmacy's counter, watches and matching, offers, early release, sourcing requests, stock files, emails, the daily clean-up), the API and the worker.
    - **The agent.** The turn graph, the 19 tools and `reply`, the cards and what a tap on one does, the guards on what goes in and what comes out, the prompts up to v1.14, the model clients (Claude, the same model through OpenRouter, a scripted model for tests), the road times, and the tracing (Langfuse and the app's own tables).
    - **The website.** The client's, the pharmacy's and the admin's portals. He tried each side by hand, and what he found was fixed and tested.
    - **The tests.** 124 backend test files and 39 website test files: the rules, the races with two real connections, the API's contract walked and fuzzed, the agent on a scripted model, the pages.
    - **The evaluation and its metrics.** The development suites E1 to E8 with their datasets, scorers and statistics (understanding, the three-contender simulation, ablations, safety, the planner's answer key, conversations with a played client, the 130 scenarios); the fixes they led to; then the final evaluation: its shape and its budget, the 104 cases on the frozen demo world, the rubric, the search-only baseline, the three plays and the Sonnet comparison, the failure analysis. He rated a sample of its conversations.
    - **Running it and reading it.** The Docker setup, the catalog built from the Ministry's lists, the demo world of 60 pharmacies and 40 clients, the guides, and this report.
    - One commit of 2026-11-29 on `main` carries the author name "merge check": it is his.
  - **Anthony John Kanaan** (`ajkanaan`, 43 commits, 2026-11-19 to 2026-12-02): one fix on `main` (the profile's log-out button). On branches not merged into `main`: an evaluation of the agent of his own (`test/agent-evaluation`: trials of the architecture, repairs of the development scorers with regression examples, checks that a reply is grounded in what the tools returned and stays in the client's language, and the saved evidence); seven findings of a UI and UX audit fixed (`fix/ui-ux-audit`, `fix/ui-ux-main-integration`); three fixes of the agent (`fix/pickup-date-corrections-main`, `fix/pharmacy-request-reporting-main`, `fix/search-scope-clarification-main`); a conversation experiment with public pharmacy locations and simulated operations (`experiment/realistic-lebanon-v1`).
  - **Mohamad Natafgi** (`mnatafgi03`, 5 commits, 2026-11-29 to 2026-12-02): on `main`, the second rater's sheet of the final evaluation (§6). On branches not merged into `main`: end-to-end browser tests with Playwright against the local stack (`test/e2e-tests`); fixes for pages that break or hang on bad links, failed requests and small phones (`test/break-the-page`); fixes of the reservation cards (`fix/reservation-cards`); a real-world evaluation with 10 pharmacies from OpenStreetMap, invented stock and 5 invented clients (`test/real-world-evaluation`).
  - **Both teammates followed the work on `main` step by step and took part in the decisions.** The team met every week to go over what had been built since the last meeting and what came next. In those meetings the three members decided together on the main design choices, among them the agent's architecture (one agent with two modes, the tools it may use, what stays a rule in code) and the choice of model.
  - **What this report measures is `main`.** The work on the other branches is not in the agent the final evaluation played, and none of this report's numbers come from it.
