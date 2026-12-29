# Quickstart: verify the end of a voice call

Run from `code/management` in the prepared
[development environment](../../docs/development-setup.md). Everything runs
offline with made-up data and a clock that jumps.

1. The case from the issue. Before the fix the result is `error`. After it, the
   result is `minute_limit`, all parts are there, and the places are free before
   the storage answers:

   ```bash
   uv run --locked python -m pytest -q tests/integration/test_voice_calls.py -k first_reason
   ```

2. Which endings keep the part that is still being spoken:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_voice_conversation.py -k open_part
   ```

3. All tests of the changed parts:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_voice_conversation.py tests/integration/test_voice_calls.py tests/integration/test_caller_tries.py
   ```

4. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```
