# Quickstart: check the feature

Run from the repository root. Run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once first. Steps 1 to 5
need no access to Azure.

1. **Terraform**: `uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check`
   passes (`--no-scan` leaves out the security scan, which needs a container). It includes a stage with
   own and one with shared resources, and the refused stages.
2. **Validator and example**:
   `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_validate_environment.py code/tools/tests/test_terraform_delivery.py code/tools/tests/test_check_environment.py`
   passes. Every row of the [contract](contracts/stage-files.md) has a case.
3. **`int` is unchanged**: `git diff --exit-code origin/main -- code/infra/environments` is empty. The
   three roots `state`, `bootstrap` and `app_environment` give identical plans. To compare, put the same
   temporary test file with `mock_provider "azurerm" {}`, the objects of `int.tfvars.json` as variables and
   one run with `command = plan` into `tests/` of each root, on `main` and on the branch. Run
   `terraform test -json -verbose` and compare `resource_changes` and `output_changes` of the `test_plan`
   lines. For `app_environment`, take the mocks at the top of `tests/records.tftest.hcl`. Remove the file
   afterwards. The trial had 7, 28 and 84 resources.
4. **Size**: `git diff --numstat origin/main -- code/infra/terraform` adds up to at most 200 new lines
   in files that end with `.tf`.
5. **Document**: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes.
   A reader without a part in writing goes through the checklist with the example and has no question.
6. **After the merge**, a maintainer starts the workflows *Terraform State*, *Terraform Bootstrap*
   and *Terraform App Environment* for `int` with `expect_no_changes`. All three plans show no change.
