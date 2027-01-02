# Quickstart: verify that a short silence is no gap

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic data.

1. The regression. Before the fix, both cases fail, because the agent gets the mark
   `[rest not transcribed]`:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_voice_transcript_gap.py
   ```

2. The limits, the tests of #556 with gaps above the limit, and the log event:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_voice_delegation_context.py tests/integration/test_conversation.py tests/unit/test_observability.py
   ```

3. The repository check and the docs check, from the repository root. The first command prepares the
   browser that the docs check needs:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

4. After the rollout to `int` (SC-003): let the caller "Tone check caller 30 Dec" ask for order 12.
   The agent answers at once. Then run the query P4 in the
   [monitoring runbook](../../docs/runbooks/monitoring.md) for the time since the rollout. The share
   of marked requests is far below 64 %. If many gaps lie near 1.5 seconds, look at the limit again.
