# Quickstart: verify that a recording survives a short fault

Run steps 1 to 3 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic
sound.

1. The regression. Before the fix every case fails, because the recording ends with
   `recording.failed`. After the fix every recording is complete:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_recording_failures.py -k short_storage_fault
   ```

2. The attempts, the answers of the storage and the log line:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_recording_store.py tests/unit/test_recording_events.py
   ```

3. All recording tests of the runtime, with a lasting fault, the live call and the full queue:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_recording_failures.py tests/load/test_recording_capacity.py
   ```

4. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

After the release to `int`, `recording.recovered` in the log shows each survived fault with
its duration.
