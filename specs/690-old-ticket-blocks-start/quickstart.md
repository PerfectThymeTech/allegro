# Quickstart: verify that an old ticket doesn't block the next start

Run steps 1 and 2 from `code/management` in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic
data.

1. The regression. Before the fix, all four ages fail: 8.9 seconds with
   `test_authentication_deadline`, the others because the connection is refused:

   ```bash
   uv run --no-sync python -m pytest -q tests/contract/test_browser_tests.py -k old_unused_ticket_never_blocks
   ```

2. All tests of tickets and connections:

   ```bash
   uv run --no-sync python -m pytest -q tests/contract/test_browser_tests.py
   ```

3. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

After the next deployment to `int`, start a test in Test Lab, reload the page at once and
start again about nine seconds later. The second start should work.
