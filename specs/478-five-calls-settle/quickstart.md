# Quickstart: verify five calls that write in step

Run from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). Everything runs
offline with synthetic data.

1. The regression. Before the fix it fails, because one of five settlements ends
   with `authority_conflict`. After it, it passes:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_admission.py -k five_calls_in_step
   ```

2. All admission tests:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_admission.py
   ```

3. The greeting load tests. Expect 5 passed:

   ```bash
   uv run --locked python -m pytest -q tests/load/test_greeting_capacity.py
   ```

4. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```
