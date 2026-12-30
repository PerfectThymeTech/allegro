# Quickstart: Check the two text models

Run from the repository root. `<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`. In a new
environment, run `<ci> prepare` once first.

## Which model answers (US1)

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_text_models.py tests/unit/test_live_settings.py tests/contract/test_status_endpoint.py
```

Expected: Routing's requests name the fast deployment and the specialist's the strong one, in voice and in text. A
running conversation keeps its choice. Without a second model, all requests name the strong one.

## The choice in Agent Studio (US1)

```bash
uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_configuration_publication.py tests/unit/test_revision_changes.py tests/unit/test_agent_model.py tests/browser/test_studio_inspector.py
```

The last file is a browser test and needs `<ci> frontend` once. Expected: with a second model the choice is there and
works by keyboard, without one no text mentions it, and a version without a choice is identical to one of today.

## A second model in an environment (US2)

```bash
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
uv run --directory code/tools --no-sync python -m pytest -q tests/test_validate_environment.py tests/test_check_environment.py tests/test_terraform_delivery.py tests/test_application_settings_contract.py
git diff origin/main -- code/infra/environments
```

Expected: today's values give no change, a second model adds one deployment and one setting, each refusal names its
value, and the last command prints nothing.

## Open connections, order and log (US3)

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_model_connections.py tests/unit/test_agent_composition.py tests/unit/test_observability.py
```

Expected: five turns open one connection to a local server, and the greeting of a voice call uses the one of the check
before it. After an interruption, no request arrives twice and no old answer appears. Each request of an agent has one
entry with the number that the server reported and whether it used an open connection. No entry has a word of the
conversation.

## Later, in an environment with a fast model

Not part of this pull request. The steps are in `docs/runbooks/platform.md`, *Fast text model*:

1. Set Routing to "Fast" in a draft and hold a call and a text conversation in the Test Lab.
2. Hold the 20 simulated calls of SC-005 with "Thorough" and with "Fast", and compare the time of a handover and the
   requests that reach the wrong agent.
3. Read `test.model.request` in the log: `model`, `request_seconds`, and `cached_tokens` where `first` is `true` and
   where it's `false`. For the wait of 50 ms, read `connection_reused` at the first handover of a conversation, as in
   [the plan](plan.md#the-log-us3). That needs no fast model.
