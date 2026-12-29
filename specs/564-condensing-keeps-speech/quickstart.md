# Quickstart: verify that words spoken while condensing stay

Run steps 1 to 3 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with
synthetic data.

1. The regression. Before the fix it fails, because `[Caller, spoken] Please change my` is
   missing from the agent's input:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_voice_delegation_context.py -k while_the_history_is_condensed
   ```

2. The edge cases:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_condensing.py
   ```

3. All tests of the changed parts:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_condensing.py tests/unit/test_shared_history.py tests/unit/test_conversation.py tests/integration tests/contract/test_voice_endpoint.py
   ```

4. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```
