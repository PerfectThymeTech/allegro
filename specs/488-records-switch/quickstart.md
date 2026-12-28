# Quickstart: Switch conversation records on, with a way back

Needs the prepared tools of [development-setup.md](../../docs/development-setup.md). No Azure access. Run the
commands from the repository root.

```bash
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked pytest -q code/tools/tests/test_check_environment.py code/tools/tests/test_application_settings_contract.py code/tools/tests/test_validate_environment.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

| Expect | Proves |
| --- | --- |
| The Terraform tests pass for the four combinations: nothing, storage only, both, refused | FR-001 to FR-003 |
| After an apply with both on, the runtime app is the only object that changes when recording goes off, and when it comes on again | FR-005, FR-007 |
| With both values missing there is no object of the records, and the plan is the same on `main` and here | FR-006 |
| The check passes for `int` with both values on, and fails for each refusal of the [contract](contracts/environment-values.md) | FR-008, FR-009 |
| No checked-in file sets either value to `true` | FR-013 |

## By hand, after the merge

Only the maintainer does this, in `int`, after the agent's review is recorded in
[#287](https://github.com/PerfectThymeTech/allegro/issues/287). Follow the
[runbook](../../docs/runbooks/conversation-records.md): switch on, check, switch off, switch on again.
