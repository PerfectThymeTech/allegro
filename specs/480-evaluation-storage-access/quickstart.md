# Quickstart: Let the console use the evaluation storage

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). The Terraform tests use
mocked providers, so no Azure access is needed. The rules are in [the contract](contracts/evaluation-switch.md).

## Tests

From the repository root, the last one in `code/management`:

```bash
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked pytest -q code/tools/tests/test_validate_environment.py code/tools/tests/test_terraform_delivery.py
uv run --project code/tools --locked pytest -q code/tools/tests/test_check_terraform_structure.py code/tools/tests/test_application_settings_contract.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --locked pytest -q tests/integration/test_evaluation_runs.py
```

| Expect | Proves |
| --- | --- |
| The plan with `enabled: false` is the same as without the value | FR-002, SC-002 |
| Switching on after an apply creates four grants, updates two containers and the console, and nothing else | FR-004, FR-005, FR-008, FR-009, SC-001, SC-003 |
| Each grant is for the console's identity and one container. The runtime has neither grant nor setting | FR-005, FR-006 |
| Switching off after an apply deletes the four grants, updates the same three and leaves all storage | FR-010, SC-004 |
| The delivery check accepts that plan, and also one with only some of the grants. It refuses replacing one and deleting anything else | FR-010 |
| Every refused row of the contract is refused by Terraform and by the validator | FR-001, FR-003, SC-005 |
| The console waits for the Blob grant, both private endpoints and the data store | FR-007 |
| The counter has `ttl: -1` after the first and a later start, and one without it is read and gets it | FR-009, SC-006 |
| No environment file has `enabled` in `evaluation`, or the setting | FR-013, SC-002 |

## In `int`, later

Not part of this pull request. After the reviews in [#273](https://github.com/PerfectThymeTech/allegro/issues/273), a
separate change sets the value and the new fingerprint. For evaluation, the plan must show 4 to create, 3 to
change and 0 to destroy. Then create a dataset, a judge and a simulated caller, run them and open **Quality**.

## Undo

Remove `enabled` and restore the previous fingerprint. The plan shows 3 to change and 4 to destroy, all four
of them grants. Keep the `evaluation` object: removing it proposes deleting the storage.
