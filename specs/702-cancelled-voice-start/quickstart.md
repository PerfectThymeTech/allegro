# Quickstart: verify that a cancelled voice start frees its slot

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic
data.

1. The regression and the unknown write. Before the fix, all four cases fail: the first two after
   30 seconds each with `slot_not_released`, the other two with `condition_not_reached`:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_live_first_attempt.py
   ```

2. The existing tests of attempts, the second voice attempt and slot releases. Project checks run
   the voice endpoint tests, which take long, with the rest:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_admission.py tests/integration/test_live_second_attempt.py tests/integration/test_live_second_attempt_limits.py tests/integration/test_slot_release_failures.py
   ```

3. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

The moment is too short to hit by hand in `int`, so there is no manual check.
