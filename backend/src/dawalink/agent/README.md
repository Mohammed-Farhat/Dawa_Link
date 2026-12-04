# The agent

**In short:** one agent with two modes (the chat's assistant, and the sourcing agent that
owns a request for six hours). A turn is a small graph: load what the model may know, check
the input, let the model call tools in a loop, check the reply, save. The model decides what
to ask, what to search and which pharmacy to recommend. It cannot reserve, cancel, or
change a price, stock or anyone's place in the queue: no tool does that.

The full specification is [`docs/agent.md`](../../../../docs/agent.md). Why it is
built this way: [ADR-001](../../../../docs/design_decisions.md)
(turns and state), [ADR-002](../../../../docs/design_decisions.md)
(the two modes), [ADR-003](../../../../docs/design_decisions.md)
(priority is code), [ADR-004](../../../../docs/design_decisions.md)
(the agent decides the pharmacy).

## One turn

The graph is built in [`turn.py`](turn.py) (`_build`). Each step is one function there.

| Step | What it does | Function |
|---|---|---|
| 1. Load the context | Takes the conversation's lease (one turn at a time per conversation), reads the last messages, the case memory and the facts code writes for the model: the client's area by name, the upcoming days, the running watches, whether a person of the team holds the chat. Stops here, with a fixed text, when a spending cap is reached or the model's circuit breaker is open | `_load_context`, [`context.py`](context.py), [`limits.py`](limits.py) |
| 2. Check the input | Counts what was removed from the message as personal, and flags a message that looks like a prompt injection. A flagged message is answered like any other: the flag is for the admins | `_guard_input`, [`guards/injection.py`](guards/injection.py) |
| 3. The model | One call to the model with the prompt, the context and the tool list | `_agent`, [`llm/`](llm/) |
| 4. The tools | Runs the tool calls the model asked for and gives it their answers; back to step 3, up to a fixed number of calls | `_tools`, [`tools/`](tools/) |
| 5. Check the reply | The reply must pass the guards below. A refused reply is sent back to the model once to correct; if it is refused again, a fixed text is sent in its place | `_guard_output`, [`guards/output.py`](guards/output.py) |
| 6. Save | Stores the reply, its cards, the case memory and the run's record | `_save` |
| On a failure | A fixed, honest answer ("the assistant is not available…"); search and everything else keep working | `_fallback` |

**State lives in our tables, not in the graph:** the graph is rebuilt from the database at
every turn, so a restart loses nothing ([`state.py`](state.py) is the case memory's shape).

## The tools

19 tools and `reply`, in [`tools/`](tools/). Each validates its input, takes the client's
identity from the session (never from the model), and returns codes and IDs.

| Kind | Tools | What they can do |
|---|---|---|
| **Read** ([`read.py`](tools/read.py)) | `search_catalog`, `get_equivalents`, `find_options`, `plan_basket`, `get_reservations`, `get_request_status` | Look things up. `find_options` returns only boxes that last the client's days from the chosen pickup day, with road times; an empty answer says why. |
| **Propose** ([`propose.py`](tools/propose.py)) | `propose_reservation`, `show_other_brand`, `propose_plan`, `propose_cancellation`, `prepare_request_summary`, `propose_constraint_change`, `propose_remove_item` | Make a card: a stored proposal the client can tap. The tap goes to the API, which checks everything again. |
| **Act, within bounds** ([`act.py`](tools/act.py)) | `create_watch`, `set_area`, `open_claim`, `request_early_release`, `schedule_followup`, `escalate` | Start waiting for stock, ask open pharmacies for unlisted stock, hand over to a person |

There is no tool that creates, accepts or cancels an order, and none that changes a price,
stock or priority.

## The guards

| Guard | What it stops | Where |
|---|---|---|
| Personal details | The client's own name, phone, email and date of birth, and any email, phone number or coordinates, are removed from a message before it is stored and before the model sees it | [`guards/redact.py`](guards/redact.py) |
| Medical advice | A reply that advises on a dose, a treatment or an interaction | [`guards/clinical.py`](guards/clinical.py) |
| The reply's own rules | A card that no tool made; a reply that points at a card it doesn't show; a link; a tool's name or an ID in the text; a claim that a person has the case when no hand-over happened; a number to dial for an emergency; the wrong language | [`guards/output.py`](guards/output.py), [`language.py`](language.py) |
| Injection | Flags the message for the admins; the defence itself is structural (the model has no tool that could do harm) | [`guards/injection.py`](guards/injection.py) |

## The prompts and the models

- **Prompts:** [`prompts/v1/`](prompts/v1/), four files: the core rules, one section per
  mode, and the examples. Their version (`v1.14`) is written on every run's record.
- **Models:** [`llm/`](llm/). `claude.py` reaches Claude through Anthropic's API, or through
  OpenRouter at another address; `scripted.py` is the fake model every test uses;
  `ollama.py` is a local spare. Prices per model are in `llm/base.py`: a Claude model with
  no price there is refused at start.

## Tracing

Every turn writes one trace with a span per guard, model call and tool call
([`tracing.py`](tracing.py)): what was asked, which tools ran with which arguments and
answers, which guard rule fired, how long each took, the tokens and the cost.

| Where a trace goes | When |
|---|---|
| The `agent_runs` and `agent_tool_calls` tables (the numbers only: outcome, tokens, cost, latency, each tool's result code) | Always |
| Langfuse (with the arguments and the answers) | When its keys are set ([`tracing_langfuse.py`](tracing_langfuse.py)); a failure to send never fails a turn |
| A `turns.jsonl` file per conversation (with the arguments and the answers) | In an evaluation run: [`eval/final/README.md`](../../../../eval/final/README.md) says how to read one |

To watch a turn live: `uv run --env-file ../.env python -m dawalink.ops.chat --steps "baddi panadol"`
(inside `backend/`).

## Its tests

[`backend/tests/agent/`](../../../tests/agent/): the turn, each tool, each guard, privacy,
the cards, worker turns. They run on the scripted model. What the real model does is
measured by the evaluation, not by the tests.
