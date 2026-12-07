# Realistic Lebanon conversation experiment

Additional evaluation of the unchanged main-branch agent, using public pharmacy geography and entirely simulated operations. Read [REPORT.md](REPORT.md) for status, limitations and evidence. The published `eval/final/` and `eval/history/` are unchanged.

The set covers six cities, three public pharmacy locations and two fictional households per city, 24 scenarios balanced across languages and groups, and six preselected scenarios repeated twice more. The scripted client answers recognized questions from authored facts. Unknown questions stop as client-script limitations. Each attempt resets the database and clock, permits at most ten client messages, and approves only a suitable displayed reservation card through the existing API.

## Files

- `build_fixtures.py`: reproduces authored world, source records and scenarios without network calls. Source verification is dated, not repeated by this command.
- `experiment.py`: existing runner integration, fixed travel generation, scripted client, state/card checks and free database checks.
- `live.py`: guarded sequential execution of the fixed 36-attempt plan. No client or judge model is called.
- `test_preparation.py`: free tests for client, scoring and spending controls.
- `report.py`: report from saved evidence. It does not alter runs.
- `reference.json`: evaluated commit, prompt/model settings, plan and SHA-256 hashes.
- `runs/`: unique run folders; never overwrite or reuse one. Full traces are included alongside JSONL evidence and manifests.
- `manual-scenarios.md`: six website follow-ups, one per city.

## Free reproduction

Use the repository's installed backend environment, with `PYTHONPATH=src` so a shared virtual environment cannot import another checkout. Commands below run inside `backend/`.

Configure an isolated local PostgreSQL cluster on `127.0.0.1:55439` and the four database URLs from `.env.example`, with the admin login appropriate to that cluster. Generate a fresh local `APP_SECRET_KEY`. Use `LLM_PROVIDER=none`, no SMTP, routing or telemetry keys. The harness refuses other database hosts/ports, uses the existing simulation template and creates/drops only simulation databases. A local worker or public website is not started.

```bash
python ../eval/experiments/realistic-lebanon-v1/build_fixtures.py
PYTHONPATH=src python ../eval/experiments/realistic-lebanon-v1/experiment.py --make-travel --validate
PYTHONPATH=src uv run --env-file ../.env python ../eval/experiments/realistic-lebanon-v1/experiment.py --free-checks
PYTHONPATH=src python -m pytest ../eval/experiments/realistic-lebanon-v1/test_preparation.py
```

The repository regression command also reads catalog data from `DATABASE_URL`; point it at the isolated `dawalink_sim_template`, not the empty admin `postgres` database. Its simulation creates fresh databases itself. Do not use `--accept` or update the recorded baseline.

## Saved live result

The original run stopped with one provider-interrupted first attempt. The owner authorized continuation without reconciliation: all twelve previously unstarted repeats completed in a separate sealed run, retaining the entire earlier charge hold. Overall: 35 completed, one incomplete, none unstarted; first-attempt success 14/24, repeat consistency 4/6 passing all three. Standard-rate known usage is $0.10417160; conservative exposure including the hold is $0.824088760. No failed first attempt was rerun.

## Live execution gate

**Owner approved up to $10 additional spend for this fixed 36-attempt plan.** The effective run cap is $6.71214 to preserve the existing published $20 limit. See `authorization.json`; this approval does not authorize rerunning failures or starting another experiment. Keep the current agent model and settings fixed. Verify provider availability and pricing before calls; if unavailable or inconsistent with the backend's rate table, document the blocker instead of substituting a model.

After explicit owner approval, save a local authorization JSON containing `owner_approval` (exact approval), `approved_at`, `provider_pricing_source`, `pricing_verified_at`, `input_usd_per_million`, `output_usd_per_million`, `max_usd` (within the owner’s approval and existing limits) and `fixture_hashes` (the current reference hashes). Do not copy credentials into this file. Configure the approved provider key only in the ignored local environment. Then:

```bash
PYTHONPATH=src uv run --env-file ../.env python ../eval/experiments/realistic-lebanon-v1/live.py --authorization /absolute/path/authorization.json
PYTHONPATH=src python ../eval/experiments/realistic-lebanon-v1/report.py
```

The guard requires provider token counting and reserves each call's full 1M-context long-prompt/cache-write and 8K-output charge, with 10% regional headroom before dispatch. Uncertain charges remain held and stop subsequent attempts. No selective retries; any interrupted run must first be reconciled from billing and attempt events. Do not start a second run as a replacement. Assistant review belongs in a separate `assistant-review.json` keyed by `scenario__rN`, with `reviewer: "assistant"`, `passed`, explanation and evidence pointers; it never alters immutable run records or claims independent human acceptance.
