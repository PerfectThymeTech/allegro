# Quickstart: verify that listening sounds count the same for both sides

Run the steps from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with made-up
calls.

1. The response time. Before the change, the new rows with a listening sound fail:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_run_figures.py
   ```

2. The judge and the slowest answer. Before the change, the new rows with a listening
   sound of Allegro fail:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_turn_taking.py
   ```

3. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

After the change, both test files pass, with all rows from before unchanged.
