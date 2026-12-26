# Quickstart: Strong consistency for the data store account

Run from the repository root after the usual
[setup](../../docs/development-setup.md). No Azure access is needed.

1. **Account level** (SC-001):

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
   ```

   Expected: every module test passes, including
   `account_supports_the_strong_reads_applications_request`. Add `--no-scan` if
   Docker is unavailable.

   This check doesn't name a failing test. To see the name, run the module's tests
   with the prepared Terraform (mocked provider, no credentials):

   ```bash
   code/tools/test-results/terraform/1.17.2/terraform -chdir=code/infra/terraform/modules/data-store test
   ```

   Expected: with `Session` in `main.tf`, only that run fails.

2. **Recording-audit and evaluation readers** (SC-003):

   ```bash
   uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
   ```

   Expected: all pass. With an original reader, its recording or evaluation tests
   fail and are named. `git grep -n '"Session"' code/management/management_app` finds nothing.
   This runs every suite in a disposable project. Don't run management pytest in
   the tracked one ([testing](../../docs/testing.md#running-management-tests)).

3. **Texts** (SC-002): search `docs/` and `code/infra/` for "Session consistency".
   Expected: no text describes the account that way.

4. **Real read**: not part of this change. The `int` rollout (#297) checks it.
