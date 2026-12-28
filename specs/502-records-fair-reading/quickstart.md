# Quickstart: Records: fair reading, longest storage time and corrected documentation

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). No Azure access. Run the
commands from the repository root.

```bash
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_conversations_state.py tests/unit/test_overview_state.py tests/unit/test_callers_state.py
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_record_repository.py tests/unit/test_record_model.py tests/unit/test_live_settings.py tests/contract/test_record_reads.py
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked pytest -q code/tools/tests/test_check_environment.py code/tools/tests/test_application_settings_contract.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

The last command also runs the browser tests, in a fresh copy of the console.

| Expect | Proves |
| --- | --- |
| Five tabs of one person take one place, a second person reads without a refusal, and only the person's own older read ends | FR-001, FR-002, SC-001 |
| Other work gets a turn after at most 10 records | FR-003 |
| The state of a tester's page holds no starter, and an editor's does | FR-004, SC-002 |
| Each limit passes and one second more is refused, in Terraform, the runtime and the check | FR-007, SC-003 |
| The file of `int` is unchanged and passes | FR-008, SC-004 |
| Without `module.data_store` in `depends_on` a test fails | FR-009, SC-005 |
