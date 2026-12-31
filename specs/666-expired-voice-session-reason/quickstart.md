# Quickstart: verify the reason of an expired voice session

Run the steps from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic data.

1. The forced orders on both endpoints. Before the fix they close with 4403, 4500 or 4502:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py tests/contract/test_caller_voice_endpoint.py -k "expiry or first_cause"
   ```

2. The work on a request with a call to a customer system, and text mode:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_conversation.py -k expiry
   ```

3. The test from the issue, 50 times in a row while every processor core is busy. Expected:
   `50 of 50 passed in a row`:

   ```bash
   for core in $(seq "$(nproc)"); do timeout 900 sh -c 'while :; do :; done' & done
   passed=0
   while [ "$passed" -lt 50 ] && uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_conversation.py -k rejects_expired_session_even_for_heartbeat; do passed=$((passed + 1)); done
   kill $(jobs -p)
   echo "$passed of 50 passed in a row"
   ```

4. The existing tests of the runtime parts that change:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_admission.py tests/unit/test_conversation.py tests/unit/test_voice_task_order.py tests/integration/test_conversation.py
   ```

5. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```
