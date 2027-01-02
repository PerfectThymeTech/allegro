# Quickstart: verify calls with a slower database

Run steps 1 to 3 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with stand-ins for the
services.

1. The regression. Before the fix, the sound waits for reads:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_slower_database.py -k constant_writes
   ```

2. All tests of the change, and those of feature 709:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_slower_database.py tests/unit/test_admission.py tests/integration/test_slot_release_failures.py tests/integration/test_voice_session_end.py tests/integration/test_slow_state_read.py tests/integration/test_slow_state_read_limits.py
   ```

3. Five calls, in a branch that has the capacity test of #735:

   ```bash
   uv run --no-sync python -m tests.load.capacity --calls 5 --seconds 30 --slower-database 0.1
   ```

   All five hold, and 99 % of the sound in each direction is at most 200 ms late.

4. The checks, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```
