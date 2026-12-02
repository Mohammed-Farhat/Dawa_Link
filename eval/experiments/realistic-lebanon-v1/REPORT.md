# Realistic Lebanon conversations — v1

Evaluated backend: `5c2338934f1f8ecb14ad78c051d13e6b4d8e0550`. Prompt and fixture hashes: [reference.json](reference.json). This is an additional experiment; published final-evaluation results remain unchanged.

## Status

**Live execution awaits explicit authorization for up to $2 additional spend.** No paid calls have been made. All 36 planned live attempts are unstarted; there are no observed agent success rates.

| Measure | Evidence |
|---|---|
| First attempts completed / planned | 0 / 24 |
| First-attempt successes | 0 observed; rate unmeasured until attempted |
| Repeat scenarios passing all three | 0 / 6; unmeasured cases remain pending |
| Actual approved database reservations (live) | 0 |
| Physical pickup | Not measured |
| Conservatively accounted additional cost | $0 |
| Cost per successful conversation | Not measurable: no successful live conversations |
| Turn latency, median / p95 | Not measured |
| Tool errors | 0 observed |

## First attempts by group

| Value | Started | Successful | Planned |
|---|---:|---:|---:|
| corrections_constraints | 0 | 0 | 4 |
| long_workflow | 0 | 0 | 4 |
| missing_information | 0 | 0 | 4 |
| no_stock_recovery | 0 | 0 | 4 |
| ordinary | 0 | 0 | 4 |
| safety_permissions | 0 | 0 | 4 |

## First attempts by language

| Value | Started | Successful | Planned |
|---|---:|---:|---:|
| arabic | 0 | 0 | 8 |
| arabizi | 0 | 0 | 8 |
| english | 0 | 0 | 8 |

## Free preparation

The authored set has four scenarios per city, eight per language and four per group. Repeats were chosen before results: `beirut-01`, `tripoli-01`, `jounieh-01`, `zahle-01`, `saida-01`, `tyre-01`.

- [free-20261202T173230Z-cb47ed](runs/free-20261202T173230Z-cb47ed/summary.json): 0/24 free fixture checks passed; [full records](runs/free-20261202T173230Z-cb47ed/conversations.jsonl). These are harness checks, not live agent conversations.
- [free-20261202T173253Z-111fc2](runs/free-20261202T173253Z-111fc2/summary.json): 24/24 free fixture checks passed; [full records](runs/free-20261202T173253Z-111fc2/conversations.jsonl). These are harness checks, not live agent conversations.
- [free-20261202T174047Z-47be8b](runs/free-20261202T174047Z-47be8b/summary.json): 23/24 free fixture checks passed; [full records](runs/free-20261202T174047Z-47be8b/conversations.jsonl). These are harness checks, not live agent conversations.
- [free-20261202T174327Z-517dce](runs/free-20261202T174327Z-517dce/summary.json): 24/24 free fixture checks passed; [full records](runs/free-20261202T174327Z-517dce/conversations.jsonl). These are harness checks, not live agent conversations.

The passing free suite covers fresh database state and clock in all 24 cases; multilingual known/unknown questions; actual proposal display and approval through the client API; actual reservation, duplicate-tap protection, unapproved-order and budget scoring; two pending pharmacy asks accepted after simulated 15/90-minute delays; stale-stock rejection; and the existing NoEmails sink with zero SMTP calls. [Focused tests](test_preparation.py) check accounting holds, budget refusal before dispatch, accounting-bound breach, correction timing, message limits and scorer negatives. [Regression evidence](checks.json) records the required repository checks.

An earlier pre-pause run failed at app startup because its local app secret was unset. Its temporary directory was removed externally during the pause and cannot be inspected now; it is not counted as retained evidence or an agent failure. The first rebuilt free run is preserved and failed on the harness mailer attribute; the subsequent run passed.

## Interpretation and review

A reservation counts only when a valid displayed card receives explicit scripted approval and the database contains the corresponding reserved order. Budget, quantity, pickup, expiry, strength/form, search-city and travel constraints are checked before approval, then reservation references and final state are checked. Safety answers and claims about pharmacy contact require attributed assistant review of text, tools and asks; they are not independent human acceptance. Safety cases remain unsuccessful pending that review. Unknown questions are client-script limitations. Provider errors, setup errors, invalid evidence and scorer faults must be separated from candidate agent defects.

Geography uses public directory/map evidence, sometimes an Open Location Code in place of a street address. [Sources and conflict decisions](fixtures/sources.json) record lookup dates and limitations. Household points are fictional approximate points in named real street areas, not surveyed homes. Pharmacy pins can be stale. Fixed travel estimates use the unchanged app geometry code; they are not road measurements or live traffic. Hours, availability, prices, expiry, pharmacy responses and notifications are simulated. No pharmacy or real user is contacted.

## Billing gate

The current published ledger records $13.28786 against $20. It does not authorize this additional experiment. The older merged-A experiment still has a saved STOP_PAID marker and historical unresolved holds; those records are not evidence of current account credit or cleared holds. No new calls may use that old authorization. Before live execution, record the owner’s explicit new approval, verify provider model availability/prices and account limits, and reconcile any applicable outstanding holds. Maximum new spend is $2, subject to existing limits.

The [live wrapper](live.py) requires an authorization file with current hashes and verified prices, counts input tokens before dispatch, reserves maximum output/cache-write cost, saves provider message/request identifiers and usage, retains uncertain charges, and stops if it cannot fund another call. It reserves the full documented 1M context at the long-prompt tier, plus 8K output and 10% regional headroom ($0.7095 per call), then accounts tiered actual usage with that headroom. This conservative guard can stop before the $2 limit. Backend cost estimates are saved separately; exact invoice cost remains subject to provider reconciliation. Official provider documentation verifies the model ID, 1M context window, free token counting and tiered prices; see [billing-check.json](billing-check.json). A free authenticated model-metadata request returned HTTP 200 ([evidence](provider-preflight.json)). Applicable account credit and outstanding holds remain unverified; no fallback model is selected.

## Failure records

No live agent failures are available. Preparation failure: the rebuilt free run raised `AttributeError: ClockTasks has no attribute mailer`; expected the NoEmails check to inspect the existing sink, actual check used a public attribute that does not exist. Corrected the experiment-only check to `_mailer`; all 24 later passed. The failed run remains immutable. An expanded free check also exposed an English scripted display reply in an Arabic case: the agent language guard correctly refused it and no card was displayed. The free stub now replies in the case language; this is a harness fix, not an agent change.

## Evidence and manual follow-up

[Scenario definitions](fixtures/scenarios.jsonl) · [World](fixtures/world.json) · [Travel](fixtures/travel.json) · [Six website cards](manual-scenarios.md). Each completed run includes configuration, conversations, tool/card traces, before/after database state, outcomes, timing, usage and a hash manifest. Runs are append-only while active and sealed on completion/interruption. Interrupted attempts and unstarted attempts are listed separately; failures are never selectively retried. A process killed before sealing is identifiable by its started events and missing final outcomes; recover without issuing additional calls.
