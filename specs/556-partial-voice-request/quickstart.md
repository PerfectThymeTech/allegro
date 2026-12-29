# Quickstart: verify the mark of a cut-off voice request

Run steps 1 to 3 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with
synthetic data.

1. The regression. Before the fix, both cases fail, because the agent gets
   `[Caller, spoken] I want to change my` without `[rest not transcribed]`:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_conversation.py -k cut_off_voice_request
   ```

2. The edge cases:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_voice_delegation_context.py
   ```

3. All tests of the changed parts:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_conversation.py tests/unit/test_shared_history.py tests/integration tests/contract/test_voice_endpoint.py
   ```

4. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```
