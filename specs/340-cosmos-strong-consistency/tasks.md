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
- [ ] T003 [US2] Document the level in `code/infra/terraform/modules/data-store/README.md` (FR-003): Strong and why, reads at twice the request units and writes unchanged, and for an existing account: change it in place before the applications, never apply a plan that replaces it, then restart the applications.
  Check: `verify_docs.py` (CI) passes and the text matches research R1 to R3.

## Phase 2: Recording-audit reader (User Story 3, P2)

**Goal**: A repeated run deletion reads the audit record it wrote last.

**Independent test**: Quickstart step 2.

- [ ] T004 [US3] In `code/management/tests/integration/test_recording_audit.py`, make the test double accept only Strong reads and see the read tests fail; then ask for Strong in `code/management/management_app/adapters/recording_audit.py` (FR-004) and change "Session consistency" to "Strong consistency" in `docs/runbooks/recordings.md` (FR-003).
  If #335 is on `main` when implementation starts, change both headers in `evaluation_store.py` and its test double the same way; otherwise leave it out. Check: quickstart step 2 passes, `ci.py check` and `verify_docs.py` (CI) pass, and no reader in `code/management/management_app` asks for Session.

## Dependencies

T001 → T002 → T003 and T004. T003 and T004 touch different files. On a real
environment, the account changes before the application that contains T004.

## Implementation strategy

Phase 1 alone fixes the reported bug. Phase 2 keeps the recording-audit guarantee,
so both ship in this pull request.
