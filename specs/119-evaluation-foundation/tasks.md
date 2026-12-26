# Tasks: Store callers, datasets and judges

**Input**: [plan](plan.md), [data model](data-model.md), [spec](spec.md)

Every task writes its tests first and is one pushed commit. The tasks run in order. `Check`
commands run in `code/management`; each must pass. Record results in ledger history
(`gates.py log`), not in this file. All text in tests is made up.

## Phase 1: Foundation

- [X] T001 Add the formats and limits of callers, datasets, cases and the three judge types in
  `code/management/management_app/models/evaluation.py`, with tests in
  `code/management/tests/unit/test_evaluation_models.py` (FR-005, FR-006): a valid example
  of each kind, one value at and one beyond each kind of limit (bytes, characters, count, range),
  a dataset marked as real, and a rule-based judge with a rubric.
  Check: `uv run --locked pytest tests/unit/test_evaluation_models.py`.

## Phase 2: User Story 1 — Save items as fixed versions (P1)

- [X] T002 [US1] Add the store in `code/management/management_app/adapters/evaluation_store.py` and
  allow its two containers in `code/management/management_app/adapters/azure_clients.py` (FR-001,
  FR-002). Add the in-memory containers in `code/management/tests/evaluation_double.py`, and tests in
  `code/management/tests/integration/test_evaluation.py` and
  `code/management/tests/unit/test_azure_clients.py`: every version reads back unchanged, a stale
  ETag changes nothing, and a timeout or an invalid stored document gives the fixed code `unavailable`.
  Check: `uv run --locked pytest tests/integration/test_evaluation.py tests/unit/test_azure_clients.py`.
- [X] T003 [US1] Add `save` and `archive` with the order of a change from the plan in
  `code/management/management_app/services/evaluation.py`, with tests in
  `code/management/tests/integration/test_evaluation.py` (FR-001, FR-002, FR-004 to FR-007, FR-010):
  save, change and archive each kind; two saves from one version; a repeated create; limits on items
  with archived ones left out; one version above 1 MB; missing or archived judges; a secret;
  refusals without the value; an audit failure, its later record, and a refusal while it still
  fails; an audit record without a name (FR-011); no change by a tester or a user without a role.
  Check: `uv run --locked pytest tests/integration/test_evaluation.py`.

## Phase 3: User Story 2 — Read items without changing them (P1)

- [X] T004 [US2] Add `items`, `counts`, `versions`, `read` and `actor_for` in
  `code/management/management_app/services/evaluation.py`, with tests in
  `code/management/tests/integration/test_evaluation.py` (FR-003, FR-004): testers and editors get
  the same result with the author's name but never the ID (FR-011), lists and counts load no version and leave out archived items, archived
  versions stay readable, an unknown item gives `not_found`, and a user without a role is refused
  before any read.
  Check: `uv run --locked pytest tests/integration/test_evaluation.py`.

## Phase 4: User Story 3 — Stay off until switched on (P1)

- [X] T005 [US3] Add the optional `CALLER_EVALUATION_STORAGE` setting in
  `code/management/management_app/settings.py` and build the service only when it is `enabled`, in
  `code/management/management_app/live.py` and `code/management/management_app/composition.py`. Count
  storage failures under one new dependency name in `code/management/management_app/metrics.py`
  (FR-008). Describe the module in `docs/architecture.md` with a small Mermaid diagram, correct its sentence about a separate
  evaluation service (FR-009), and add the setting to `docs/configuration-guide.md`. Test in
  `code/management/tests/unit/test_live_settings.py`,
  `code/management/tests/integration/test_live_composition.py`,
  `code/tools/tests/test_application_settings_contract.py` and
  `code/management/tests/integration/test_evaluation.py`: a storage failure is counted once; absent, enabled and invalid; without
  the setting no evaluation container is opened and the fingerprint is unchanged; with it, the
  fingerprint differs; settings and fingerprint from before this release still start it, and the
  other way round; after switching off, stored items are untouched, and read as before once it is on
  again; Terraform sets the setting in no environment.
  Check: all commands in the [quickstart](quickstart.md), then
  `uv run --project code/tools --locked python code/tools/scripts/ci.py check` from the repository root.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002, SC-001, SC-002 | T002, T003 |
| FR-003 | T004 |
| FR-004, SC-003 | T003, T004 |
| FR-005, FR-006 | T001, T003 |
| FR-007, FR-010 | T003 |
| FR-011 | T003, T004 |
| FR-008, FR-009, SC-004 | T005 |
