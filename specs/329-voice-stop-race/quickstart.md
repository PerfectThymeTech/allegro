# Quickstart: verify a stopped voice call

Run from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). Everything runs
offline with synthetic data.

1. The regression. It fails before the fix (one case ends in an error, the other
   in `time_limit`) and passes after it:

   ```bash
   uv run --locked python -m pytest -q tests/integration/test_voice_session_end.py -k stop_decides
   ```

2. The neighboring voice tests, which must pass unchanged:

   ```bash
   uv run --locked python -m pytest -q tests/integration tests/contract/test_voice_endpoint.py tests/unit/test_voice_task_order.py
   ```

3. The test from the issue, 50 times with every processor busy. Expect
   `passed 50 of 50`:

   ```bash
   (
     for _ in $(seq "$(nproc)"); do (while :; do :; done) & load="$load $!"; done
     trap 'kill $load' EXIT
     passed=0
     for _ in $(seq 50); do
       uv run --locked python -m pytest -q \
         tests/integration/test_voice_wait_feedback.py::test_remarks_fill_the_wait_and_stop_at_the_answer \
         >/dev/null 2>&1 && passed=$((passed + 1))
     done
     echo "passed $passed of 50"
   )
   ```

   The race is rare, so this run supports the regression but doesn't replace it.
