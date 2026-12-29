# Quickstart: verify what the approver sees

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md). No Azure access is needed.

1. The tests of the delivery. Before the change the new ones fail, because there is no
   summary; after it, all pass:

   ```bash
   uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_terraform_delivery.py
   ```

2. The repository checks:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/ci.py test
   ```

After the merge, a maintainer runs the Terraform workflow for `app_environment` in `int`
without apply and opens the page of the run:

- The first line has the form "9 to add, 5 to change, 0 to destroy" and matches the
  private plan.
- Each listed object has an address, and a changed one also names of settings. No value
  appears anywhere.
- The objects under **Changed** are the ones for the follow-up issue.
