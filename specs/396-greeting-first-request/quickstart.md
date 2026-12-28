# Quickstart: verify a request during the greeting

Run from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). Everything runs
offline with synthetic data.

1. The table. Scenarios 1 and 2 fail before the fix, and so does the row for a
   greeting that is skipped while its attempt is being recorded (T005). All rows
   pass after it:

   ```bash
   uv run --locked python -m pytest -q tests/contract/test_voice_endpoint.py -k request_during_the_greeting
   ```

2. The neighboring tests:

   ```bash
   uv run --locked python -m pytest -q tests/contract/test_voice_endpoint.py tests/integration tests/unit/test_conversation.py
   ```

3. A request that is cancelled while its attempt is being recorded:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_admission.py -k cancelled_while_it_is_recorded
   ```

On `int`, after a deployment, `test.work.failure` with the code `work_busy`
should no longer appear in the first seconds of a voice session.
