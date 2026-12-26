# Tasks: Strong consistency for the data store account

**Input**: [spec](spec.md), [plan](plan.md), [research](research.md), [data model](data-model.md), [quickstart](quickstart.md)

Each task is one pushed commit. Observed results go to the ledger history, not here.
No task uses Azure, plans against a real environment, or applies anything.

## Phase 1: Account level (User Story 1 and 2, P1)

**Goal**: The account offers the level its readers ask for, and operators know what it costs.

**Independent test**: Quickstart step 1.

- [X] T001 [US1] Reproduce the weaker account against `docs/acceptance/us2.md#L91-L92` with `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl::account_supports_the_strong_reads_applications_request`; expected failure: the planned level is `Session`, not `Strong`; fix T002.
  Add this run only (FR-002); its error message says that the applications request Strong reads. Check: `terraform test` in the module (quickstart step 1) fails in this run and in no other. T002 restores green.
- [X] T002 [US1] Fix `docs/acceptance/us2.md#L91-L92`: set `consistency_level = "Strong"` in `code/infra/terraform/modules/data-store/main.tf`, then rerun `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl::account_supports_the_strong_reads_applications_request`.
  Add a one-line comment with the reason and no input for the level (FR-001). Check: `verify_terraform.py check` (CI) passes.
- [X] T003 [US2] Document the level in `code/infra/terraform/modules/data-store/README.md` (FR-003): Strong and why, reads at twice the request units and writes unchanged, and for an existing account: change it in place before the applications, never apply a plan that replaces it, then restart the applications.
  Check: `verify_docs.py` (CI) passes and the text matches research R1 to R3.

## Phase 2: Recording-audit reader (User Story 3, P2)

**Goal**: A repeated run deletion reads the audit record it wrote last.

**Independent test**: Quickstart step 2.

- [X] T004 [US3] In `code/management/tests/integration/test_recording_audit.py`, make the test double accept only Strong reads and see the read tests fail; then ask for Strong in `code/management/management_app/adapters/recording_audit.py` (FR-004) and change "Session consistency" to "Strong consistency" in `docs/runbooks/recordings.md` (FR-003).
  Check: quickstart step 2 passes, `ci.py check` and `verify_docs.py` (CI) pass, and this reader no longer asks for Session.

## Phase 3: Evaluation-storage reads (User Story 4, P3)

**Goal**: Evaluation storage reads what it wrote last, before anyone switches it on.

**Independent test**: Quickstart step 2.

- [X] T005 [US4] In `code/management/tests/evaluation_double.py`, make both `read_item` doubles (lines 110 and 181) accept only Strong reads and see the evaluation tests fail; then ask for Strong in both `read_item` calls of `code/management/management_app/adapters/evaluation_store.py` (lines 160 and 275) (FR-004, #352).
  Change no other line, and nothing in `specs/119-evaluation-foundation/`. Check: quickstart step 2 passes, `ci.py check` (CI) passes, and no reader in `code/management/management_app` asks for Session (SC-003).

## Dependencies

T001 → T002 → T003, T004 and T005. The last three touch different files. On a real
environment, the account changes before the application that contains T004 and T005.

## Implementation strategy

Phase 1 alone fixes the reported bug. Phases 2 and 3 keep the guarantee that the
recording-audit and evaluation readers rely on, so all three ship in this pull request.
