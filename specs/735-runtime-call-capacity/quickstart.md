# Quickstart: see how many calls one copy carries

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md). Nothing needs Azure.

1. The tests, with the short version of five calls (less than a minute):

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/load/test_call_capacity.py tests/unit/test_capacity_report.py
   ```

2. The measurement, on a computer that does nothing else (at most 15 minutes):

   ```bash
   uv run --directory code/backend --no-sync python -m tests.load.capacity
   ```

   Expect four rows and one sentence with the number of calls and what broke first. The
   [contract](contracts/command.md) explains the columns.

3. The comparison. The first command saves a result; the second one gets its file:

   ```bash
   uv run --directory code/backend --no-sync python -m tests.load.capacity --calls 5 --seconds 30
   uv run --directory code/backend --no-sync python -m tests.load.capacity --calls 5 --seconds 30 --slower-database 0.1 --compare <file>
   ```

   Expect the old value next to each new one, a longer added time, and the exit code 0.

4. The checks:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```
