# Quickstart: verify the second attempt of a voice start

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with a stand-in for
the voice service.

1. The regression. Before the fix, the call gets an error instead of `ready`:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_live_second_attempt.py -k begins_after_one_refusal
   ```

2. All tests of voice starts:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_live_second_attempt.py tests/integration/test_live_second_attempt_limits.py tests/unit/test_admission.py tests/integration/test_slot_release_failures.py
   ```

3. The checks, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

After the next deployment to `int`, search the log for `test.live.second_attempt`. With
GPT-Live 1 there should be few or none. If there are any, `outcome` shows how many of these
starts worked. The fields are in the [contract](contracts/second-attempt-event.md).
