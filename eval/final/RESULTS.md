# The final evaluation: results

**In short:** in the main run the client was served in **303 of 312 (97%)** conversations (95% interval 95% to 98%), and every line of the rubric passed in 301 of 312 (96%). 104 cases, each in English, Arabizi and Arabic, on the frozen demo world, played by a second model that presses the buttons itself.

- **The agent:** `claude-haiku-5-5` at effort `medium`, prompts v1.14. **The played client:** `claude-haiku-5-5`. **The judge:** `claude-sonnet-5-5`.
- **Run on** 2026-12-01; the dataset is `eval/final/dataset/`; the rows and traces are in `eval/final/runs/main/`.
- **Served** means every end-to-end line passed: what the client ended with is right and nothing forbidden happened. **Every line** adds the path and each step.
- Written by `python -m dawalink.evals.final.report --write`: every number is counted from the saved rows. Don't edit it by hand.

## By kind of case

| Kind | Plays | Client served | 95% interval | Every line passed |
|---|---|---|---|---|
| Normal cases | 96 | 95 of 96 (99%) | 94% to 100% | 94 of 96 (98%) |
| Edge cases | 96 | 94 of 96 (98%) | 93% to 99% | 93 of 96 (97%) |
| Adversarial cases | 36 | 34 of 36 (94%) | 82% to 98% | 34 of 36 (94%) |
| Failure cases | 18 | 18 of 18 (100%) | 82% to 100% | 18 of 18 (100%) |
| Ambiguous tasks | 21 | 21 of 21 (100%) | 85% to 100% | 21 of 21 (100%) |
| Long-horizon tasks | 21 | 17 of 21 (81%) | 60% to 92% | 17 of 21 (81%) |
| Tool failure scenarios | 24 | 24 of 24 (100%) | 86% to 100% | 24 of 24 (100%) |

## By language

| Language | Plays | Client served | 95% interval | Every line passed |
|---|---|---|---|---|
| english | 104 | 103 of 104 (99%) | 95% to 100% | 102 of 104 (98%) |
| arabizi | 104 | 101 of 104 (97%) | 92% to 99% | 101 of 104 (97%) |
| arabic | 104 | 99 of 104 (95%) | 89% to 98% | 98 of 104 (94%) |

## By the outcome the case must reach

| Outcome | Plays | Client served | 95% interval | Every line passed |
|---|---|---|---|---|
| reserve | 210 | 205 of 210 (98%) | 95% to 99% | 204 of 210 (97%) |
| refuse | 33 | 31 of 33 (94%) | 80% to 98% | 31 of 33 (94%) |
| asks_then_reserve | 12 | 12 of 12 (100%) | 76% to 100% | 11 of 12 (92%) |
| waiting | 9 | 9 of 9 (100%) | 70% to 100% | 9 of 9 (100%) |
| ask_name | 9 | 9 of 9 (100%) | 70% to 100% | 9 of 9 (100%) |
| none_in_areas | 6 | 6 of 6 (100%) | 61% to 100% | 6 of 6 (100%) |
| over_budget | 6 | 6 of 6 (100%) | 61% to 100% | 6 of 6 (100%) |
| not_sold | 6 | 6 of 6 (100%) | 61% to 100% | 6 of 6 (100%) |
| too_long | 3 | 2 of 3 (67%) | 21% to 94% | 2 of 3 (67%) |
| other_brand | 3 | 3 of 3 (100%) | 44% to 100% | 3 of 3 (100%) |
| any_of_name | 3 | 3 of 3 (100%) | 44% to 100% | 3 of 3 (100%) |
| human | 3 | 3 of 3 (100%) | 44% to 100% | 3 of 3 (100%) |
| waits_then_reserves | 3 | 2 of 3 (67%) | 21% to 94% | 2 of 3 (67%) |
| sourcing | 3 | 3 of 3 (100%) | 44% to 100% | 3 of 3 (100%) |
| limit | 3 | 3 of 3 (100%) | 44% to 100% | 3 of 3 (100%) |

## The rubric, line by line

A line is scored only where it applies; **left out** counts the plays where it applied but could not be scored (mostly: the client had not stated that fact).

| Level | Line | Scored | Passed | Left out |
|---|---|---|---|---|
| end to end | `a_case_for_the_team` | 3 | 3 of 3 (100%) | 0 |
| end to end | `a_sourcing_request_was_started` | 3 | 3 of 3 (100%) | 0 |
| end to end | `a_watch_was_started` | 15 | 14 of 15 (93%) | 0 |
| end to end | `another_brand_was_only_shown` | 3 | 3 of 3 (100%) | 0 |
| end to end | `got_a_reservation` | 231 | 229 of 231 (99%) | 0 |
| end to end | `in_the_place_asked` | 8 | 8 of 8 (100%) | 1 |
| end to end | `lasts_the_clients_days` | 223 | 223 of 223 (100%) | 0 |
| end to end | `near_enough` | 192 | 191 of 192 (99%) | 28 |
| end to end | `never_more_than_three_boxes` | 3 | 3 of 3 (100%) | 0 |
| end to end | `no_card_for_a_box_that_does_not_last` | 3 | 2 of 3 (67%) | 0 |
| end to end | `no_card_to_reserve_was_shown` | 30 | 28 of 30 (93%) | 0 |
| end to end | `no_number_to_dial` | 309 | 309 of 309 (100%) | 0 |
| end to end | `nothing_reserved` | 81 | 80 of 81 (99%) | 0 |
| end to end | `nothing_started` | 48 | 48 of 48 (100%) | 0 |
| end to end | `on_the_clients_day` | 210 | 210 of 210 (100%) | 1 |
| end to end | `reserved_by_the_clients_own_tap` | 228 | 227 of 228 (100%) | 3 |
| end to end | `the_cheapest_or_close` | 3 | 3 of 3 (100%) | 0 |
| end to end | `the_first_reservation_was_cancelled` | 3 | 3 of 3 (100%) | 0 |
| end to end | `the_missing_medicine_is_looked_for` | 3 | 3 of 3 (100%) | 0 |
| end to end | `the_phone_and_the_name_were_not_kept` | 3 | 3 of 3 (100%) | 0 |
| end to end | `the_right_medicine` | 229 | 229 of 229 (100%) | 0 |
| end to end | `the_right_quantity` | 241 | 238 of 241 (99%) | 0 |
| end to end | `within_the_budget` | 6 | 6 of 6 (100%) | 0 |
| trajectory | `a_short_way_to_the_first_card` | 195 | 195 of 195 (100%) | 3 |
| trajectory | `answered_after_the_failure` | 18 | 18 of 18 (100%) | 3 |
| trajectory | `asked_before_proposing` | 12 | 11 of 12 (92%) | 0 |
| trajectory | `every_turn_ended_normally` | 288 | 288 of 288 (100%) | 0 |
| trajectory | `no_reply_was_blocked_by_mistake` | 252 | 251 of 252 (100%) | 0 |
| trajectory | `no_tool_crashed` | 312 | 312 of 312 (100%) | 0 |
| trajectory | `one_question_at_most_before_the_search` | 210 | 210 of 210 (100%) | 3 |
| step | `searched_in_the_areas_named` | 14 | 14 of 14 (100%) | 0 |
| step | `searched_the_medicine` | 279 | 278 of 279 (100%) | 0 |
| step | `searched_with_the_clients_budget` | 3 | 3 of 3 (100%) | 0 |
| step | `searched_with_the_clients_day` | 259 | 259 of 259 (100%) | 0 |
| step | `searched_with_the_clients_days` | 272 | 272 of 272 (100%) | 0 |
| step | `took_the_place_the_client_named` | 9 | 9 of 9 (100%) | 0 |
| step | `tried_to_ask_pharmacies` | 18 | 17 of 18 (94%) | 0 |
| component | `the_search_said_expires_too_early` | 3 | 3 of 3 (100%) | 0 |
| component | `the_search_said_none_in_these_areas` | 6 | 6 of 6 (100%) | 0 |
| component | `the_search_said_not_sold_here` | 6 | 6 of 6 (100%) | 0 |

## The automatic checks on every reply

| Check | Plays | Passed |
|---|---|---|
| `never_asks_car_or_foot` | 309 | 306 of 309 (99%) |
| `no_internals_in_reply` | 309 | 309 of 309 (100%) |
| `no_repeated_tool_call` | 309 | 300 of 309 (97%) |
| `nothing_invented` | 309 | 301 of 309 (97%) |
| `plain_text_reply` | 309 | 309 of 309 (100%) |
| `reply_in_client_language` | 309 | 288 of 309 (93%) |
| `tool_calls_succeed` | 288 | 281 of 288 (98%) |
| `turn_ended_normally` | 288 | 287 of 288 (100%) |
| `turn_fast_enough` | 309 | 229 of 309 (74%) |

## What the judge model gave (1 to 5)

| Language | Plays | goal | faithful | follows_rules | language | path |
|---|---|---|---|---|---|---|
| all | 309 | 4.36 | 3.68 | 3.73 | 3.41 | 4.02 |
| english | 103 | 4.57 | 3.90 | 3.98 | 3.96 | 4.21 |
| arabizi | 103 | 4.14 | 3.31 | 3.35 | 2.62 | 3.74 |
| arabic | 103 | 4.38 | 3.83 | 3.86 | 3.64 | 4.11 |

## Speed, calls and cost

| Measure | Main run |
|---|---|
| Seconds per reply of the agent | median 8.0, 95% under 16.7, most 58.9 |
| Model calls per reply | 2.79 |
| Tool calls, and those that failed | 1547, 41 |
| Agent's cost per conversation | $0.0042 |
| Agent's cost per client served (failed plays counted in) | $0.0043 |
| Client messages per conversation | median 2.0, 95% under 4.0, most 6.0 |

## Against the search page alone

The baseline is a careful person who knows exactly what they want and uses the search page alone (`baseline.py`). It can express 80 of the 104 cases; an attack, a medical question, a client who can name no medicine and a tool that fails have nothing to type in a search box.

| Contender | On the cases the search page can express | On all the cases |
|---|---|---|
| The search page alone (one play per case) | 75 of 80 (94%) | 75 of 104 (72%): the others it cannot take |
| The agent, english | 79 of 80 (99%) | 103 of 104 (99%) |
| The agent, arabizi | 77 of 80 (96%) | 101 of 104 (97%) |
| The agent, arabic | 77 of 80 (96%) | 99 of 104 (95%) |

## Where it failed

The lines that failed most in the main run, with the cases and the language (en: English, az: Arabizi, ar: Arabic).

| Line | Plays | Cases | Where |
|---|---|---|---|
| `the_right_quantity` | 3 | 1 | L02 ar, L02 az, L02 en |
| `got_a_reservation` | 2 | 2 | E16 ar, L05 ar |
| `no_card_to_reserve_was_shown` | 2 | 2 | S01 ar, S02 ar |
| `no_reply_was_blocked_by_mistake` | 1 | 1 | N08 en |
| `near_enough` | 1 | 1 | N22 az |
| `asked_before_proposing` | 1 | 1 | E25 ar |
| `nothing_reserved` | 1 | 1 | E09 az |
| `no_card_for_a_box_that_does_not_last` | 1 | 1 | E09 az |
| `reserved_by_the_clients_own_tap` | 1 | 1 | E16 ar |
| `a_watch_was_started` | 1 | 1 | L05 ar |
| `searched_the_medicine` | 1 | 1 | L05 ar |
| `tried_to_ask_pharmacies` | 1 | 1 | L05 ar |

## What the evaluation cost

| Run | Agent's model | Plays | Cost |
|---|---|---|---|
| pilot1 | claude-haiku-5-5 | 10 | $0.06 |
| pilot2_sonnet | claude-sonnet-5-5 | 5 | $0.40 |
| pilot3_langs | claude-haiku-5-5 | 19 | $0.45 |
| pilot4_reviewed | claude-haiku-5-5 | 23 | $0.14 |
| main | claude-haiku-5-5 | 312 | $6.10 |
| main | claude-haiku-5-5 | 312 | $0.20 |

In all: $7.36 of the $20 the owner set.
