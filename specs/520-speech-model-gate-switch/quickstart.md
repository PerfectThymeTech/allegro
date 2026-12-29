# Quickstart: prove both values

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). Plans use mocked
providers, and models are stand-ins, so no Azure access is needed.

## Tests

```bash
uv run --project code/tools --locked pytest -q code/tools/tests/test_terraform_delivery.py code/tools/tests/test_validate_environment.py code/tools/tests/test_check_environment.py code/tools/tests/test_application_settings_contract.py
(cd code/backend && uv run --locked pytest -q tests/unit/test_live_settings.py tests/contract/test_status_endpoint.py)
(cd code/management && uv run --locked pytest -q tests/unit/test_live_settings.py tests/contract/test_status_api.py tests/contract/test_entrypoint.py tests/integration/test_live_drafts.py)
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| The mocked plan with the speech model has one more deployment and one more runtime setting; without it, neither | FR-001, FR-002, FR-010, SC-001, SC-002 |
| A plan that deletes the new deployment is accepted; one that replaces it, or deletes `text` or `live`, is blocked | FR-004, FR-005, SC-004 |
| The status has `audio` only with the setting, and the console's client accepts both and refuses a malformed entry | FR-003 |
| The gate's setting is in the plan only for `true`, and each missing condition is refused and named | FR-006, FR-007, SC-003 |
| The real console with the gate refuses an untested draft and a direct publish, and publishes a draft that passed | FR-008 |
| The fingerprint changes with the gate and only then | FR-009 |
| The check after a deployment fails for a missing setting or deployment, and passes without the values | FR-011 |
| `git diff origin/main -- code/infra/environments` is empty | FR-010 |

## Undo

Take the lines out of the environment file and deploy. For the gate, also restore the earlier reviewed fingerprint.
