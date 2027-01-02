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
   three roots, planned with mocked providers and the real file of `int` on `main` and on the branch,
   give identical resources and outputs. The trial had 7, 28 and 84 resources.
4. **Size**: `git diff --numstat origin/main -- code/infra/terraform` adds up to at most 200 new lines
   in files that end with `.tf`.
5. **Document**: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes.
   A reader without a part in writing goes through the checklist with the example and has no question.
6. **After the merge**, a maintainer starts the workflows for `bootstrap` and `app_environment` of
   `int` with `expect_no_changes`. Both plans show no change.
