# Tasks: The deployment check warns before the console's sign-in secret expires

**Input**: [spec](spec.md), [plan](plan.md), [data](data-model.md) and [checks](quickstart.md)

Run the commands from the repository root. Record observed results in the ledger, not here. In a new environment
run `<ci> prepare` once, where `<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`.
`<tools>` is `uv run --directory code/tools --no-sync python -m pytest -q`.
No task renews a secret or changes a workflow, Terraform or the identity script.

## Phase 1: User Story 1 - Learn in time that the secret must be renewed (Priority: P1)

**Goal**: A deployment in the last 14 days of the sign-in secret fails its check and says why.

**Independent test**: Run the check against a registration whose secret ends in 10 days, and one with 30 days.

- [X] T001 [US1] Reproduce `L84` with `code/tools/tests/test_check_environment.py::test_the_sign_in_secret_needs_more_than_14_days`; expected failure: `secrets_present` returns "pass" for a sign-in secret that ends in 10 days; fix task T002
  L84 is the `secrets-present` row of `specs/004-int-environment-setup/contracts/tooling-and-workflows.md`. Write one test with a table of all cases in `quickstart.md` (FR-001 to FR-003). For each failure also check that the message names the sign-in secret and, when known, the latest end, and doesn't contain the `hint` (FR-004). Give the registration in the shared test data a secret with an end date far in the future, so that a healthy environment still passes after T002.
  Check: `<tools> tests/test_check_environment.py` fails only in the cases of the new test that expect a failure.
- [X] T002 [US1] Fix `L84` in `code/tools/scripts/check_environment.py`, *The check* in the plan with the results in `data-model.md` (FR-001 to FR-005); rerun `code/tools/tests/test_check_environment.py::test_the_sign_in_secret_needs_more_than_14_days`
  Don't change the test of T001. In the same commit, update the *Sign-in secret* entry in `docs/runbooks/environment-bring-up.md` as listed under *The runbook* in the plan (FR-006).
  Check: `<tools> tests/test_check_environment.py` and `<ci> check` pass. The documentation check of CI passes too: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`, after `<ci> frontend` once for its browser. Read the runbook entry against the four points of the plan.

## Dependencies and execution order

T002 needs T001. Both are pushed together, so that the branch stays green. Nothing runs in parallel.

## Phase 2: Convergence

- [X] T003 [US1] Report a request to Entra that times out as an unreadable registration in `code/tools/scripts/check_environment.py`, instead of stopping the whole check, per FR-002 (partial)
  First add a failing test in `code/tools/tests/test_check_environment.py` in which the request for the end date times out: `secrets-present` fails with the message of `data-model.md`, and the other checks still report.
  Check: `<tools> tests/test_check_environment.py` and `<ci> check` pass.
