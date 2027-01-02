# Quickstart: verify that a slow read doesn't end a call

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with stand-ins for the
services.

1. The regression. Before the fix, the call ends with an error in the middle of the answer:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_slow_state_read.py -k one_bad_check
   ```

2. All tests of the check and the log:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_slow_state_read.py tests/unit/test_admission.py tests/unit/test_observability.py tests/integration/test_slot_release_failures.py
   ```

3. The checks, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

After the next deployment to `int`, search the log for `test.check`. `recovered` shows calls that
were saved, `unavailable` calls that ended, and `cause` shows why. The fields are in the
[contract](contracts/check-event.md).
