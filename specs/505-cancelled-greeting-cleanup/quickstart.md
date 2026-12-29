# Quickstart: verify the end of a call after a cancelled greeting

Run from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). Everything runs
offline with synthetic data.

1. Gap A. Before the fix it fails with `assert 0 == 1`, because the attempt was
   never settled. After it, it passes for a model and a tool request:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_admission.py -k own_time_ends
   ```

2. Gap B. Before the fix it fails with `'pending' == 'complete'`. After it, it
   passes:

   ```bash
   uv run --locked python -m pytest -q tests/contract/test_voice_endpoint.py -k stop_waits_for_the_settlement
   ```

3. All tests of the changed parts:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_admission.py tests/contract/test_voice_endpoint.py tests/load/test_greeting_capacity.py
   ```

4. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```
