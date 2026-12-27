# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root.

1. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
   passes, including the rules of [data-model.md](data-model.md#save).
2. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
   passes in CI, including the new `tests/browser/test_save_case.py`.
3. In the v2 fixture, as an editor: have a text session, save it to "Test Lab saves" and follow the
   link. Then turn a conversation into a test case in the same dataset. Both cases are there. Do it
   with the keyboard, in dark and light, at 1440 px and 320 px, and save one screenshot per theme.
4. As a tester, neither button is there.
5. Proof that it stays off: `tests/unit/test_live_settings.py`, `tests/contract/test_entrypoint.py` and
   `tests/integration/test_live_composition.py` in `code/management/`, and
   `tests/test_application_settings_contract.py` and `tests/test_validate_environment.py` in
   `code/tools/`, still pass: no environment sets the evaluation setting or the v2 shell.
