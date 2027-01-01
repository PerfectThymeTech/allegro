# Quickstart: verify that a caller without words stays in the call

Run the steps from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with
synthetic data.

1. The regression. Before the fix, the call ends with `caller_failed`:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_words.py
   ```

2. The second request in calls and in text, and the reason in the log:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/contract/test_caller_voice_silence.py tests/contract/test_caller_turn_endpoint.py tests/contract/test_judge_endpoint.py tests/unit/test_caller_voice.py tests/unit/test_observability.py
   ```

3. The repository check and the documents:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

After the deployment to `int`, the log of the next quality run shows whether a call still
ended with `failed`, and `refusal` then names the reason.
