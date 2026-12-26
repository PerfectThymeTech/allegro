# Quickstart: Strong consistency for the data store account

Run from the repository root after the usual
[setup](../../docs/development-setup.md). No Azure access is needed.

1. **Account level** (SC-001):

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
   ```

   Expected: every module test passes, including
   `account_supports_the_strong_reads_applications_request`. With `Session` in
   `main.tf`, that run fails. Add `--no-scan` if Docker is unavailable.

2. **Recording-audit reader** (SC-003):

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_recording_audit.py tests/integration/test_recording_erasure.py tests/contract/test_recordings.py
   ```

   Expected: all pass. With the original reader, the read tests fail.

3. **Texts** (SC-002): search `docs/` and `code/infra/` for "Session consistency".
   Expected: no text describes the account that way.

4. **Real read**: not part of this change. The `int` rollout (#297) checks it.
