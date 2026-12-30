# Quickstart: prove the switch and the words

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). Plans use mocked
providers, and models are stand-ins, so no Azure access is needed.

## Tests

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_voice_commands.py tests/unit/test_delegation_update.py tests/unit/test_caller_voice.py tests/unit/test_live_settings.py tests/unit/test_create_voice_samples.py tests/contract/test_modality_defaults.py tests/contract/test_gpt_live.py tests/contract/test_status_endpoint.py tests/integration/test_live_composition.py tests/integration/test_voice_delegation_context.py
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_terraform_delivery.py code/tools/tests/test_validate_environment.py code/tools/tests/test_check_environment.py code/tools/tests/test_application_settings_contract.py code/tools/tests/test_probes.py
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| Without the settings, the start of a session and its instructions are those of today | FR-003, FR-009, SC-001 |
| With `gpt-live-1.1`, the start has the deployment and no `<\|SpawnThinking\|>`, also in an update and for a simulated caller | FR-003, FR-010, FR-019, SC-003 |
| The three shipped texts get the words; an own text and a description with the command stay as they are | FR-010 to FR-012 |
| The mocked plan of today has one voice deployment and no new setting; with a second one, one more; with the choice, only the two settings change | FR-001, FR-002, FR-005, FR-006, SC-002 |
| Each refused combination is named | FR-007, SC-004 |
| Deleting an unused voice deployment is accepted; every other deletion or replacement is blocked | FR-008 |
| The status names the deployment in use | FR-004 |
| The scripts request the deployment of the settings | FR-020 |
| `git diff origin/main -- code/infra/environments` is empty | FR-006 |

## After the merge, not part of this change

The plan of `int` must show 0 to add, 0 to change and 0 to destroy, with one note that the voice deployment has moved.
