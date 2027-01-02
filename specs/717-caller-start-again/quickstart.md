# Quickstart: verify the second start of a call

Run the commands from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with stand-ins.

1. The regression. Before the fix, the call is an error after one start:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_voice_calls.py -k second_start
   ```

2. All tests of calls, and of the log:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_voice_calls.py tests/integration/test_caller_runs.py tests/integration/test_caller_tries.py tests/unit/test_voice_conversation.py
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_admission.py
   ```

3. The checks:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

After the next deployment to `int`, look at the results of the next runs. If one says "Started
twice", search the log for `evaluation.caller_voice` with a `cause` at the time of the first start.
The values are in the [contract](contracts/caller-side-cause.md).
