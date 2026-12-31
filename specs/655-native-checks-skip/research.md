# Research

- **Decision**: conditions on the existing job and its steps.
  - **Rationale**: FR-003 and FR-006 want `Native checks` itself to run and succeed. The set-up
    stays in one place, and `Project checks` needs no new job.
  - **Alternatives**: a separate job for a change of specs only would repeat the set-up, and
    `Project checks` would have to accept a skipped `native` in pull requests too. A condition
    inside `ci.py` would hide from the list of steps what was left out.
- **Decision**: the steps check the event as well as `code`.
  - **Rationale**: in the queue, `code=false` means that the pull request's CI has tested the
    same code outside `specs/`. With `code` alone, the queue would run only the short step.
- **Decision**: only the files below `specs/` go to `pre-commit`, and its hooks choose.
  - **Rationale**: a trial with only these files ran the whitespace check, the secret scan and
    the publication guard; every other hook reported no files. It took 26 seconds in the cloud
    agent's environment.
  - **Alternative**: name the three hooks. A new hook that reads `specs/` could be forgotten.
- **Decision**: a fixed list of test files and a test that checks it.
  - **Rationale**: a search found two test files that name an existing path below `specs/`:
    `test_application_settings_contract.py` and `test_check_terraform_structure.py`. Their 51
    tests take less than a second. Other tests only use invented paths.
  - **Alternative**: search for the files in each run. If a pull request deletes or renames a
    spec, its path no longer exists, so the search would leave out the very test that fails.
  - **Limit**: a test that finds files below `specs/` without naming a path isn't noticed. The
    queue still runs it before the merge.
- **Decision**: leave the check of the locks, the environment, the Terraform structure and the
  product name out of the short run.
  - **Rationale**: none of them reads `specs/`; `check_product_name.py` excludes it.
- **Trial**: the changed check of the results ran outside the repository, next to the present
  one, with many combinations of event, `code` and results. The answers differ only for `push`
  with `code=false` and a skipped `native`, which now passes. The conditions gave the table in
  the [data model](data-model.md).
- **Expected time** of the short run, from the measured steps in the [spec](spec.md): 77 + 37 +
  1 + 14 + 206 + 1 seconds, about 5.6 minutes.
- **Can't be tried before the merge**: the skip on `main`, because it needs a queue run and a
  push with the new `ci.yml`.
