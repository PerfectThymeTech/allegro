# Tasks: Remove tools that can only say "blocked", or are done

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

Six tasks, one commit each, in this order. T001 comes first, because the later tasks break links in
finished specs. T003 to T005 don't depend on each other, but they run one after the other:
T004 and T005 both edit `docs/development-setup.md`, and the checks need the machine for themselves.

"Quick check" below means both of these commands, from `.github/copilot-instructions.md` and
`.github/workflows/ci.yml`. In a new environment, run `ci.py prepare` and `ci.py frontend` once first.

- `uv run --project code/tools --locked python code/tools/scripts/ci.py check`
- `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`

## Phase 1: Foundation

**Goal**: The docs check no longer forces edits in other features' directories.

- [X] T001 Let the docs check accept a link from a spec to something outside `specs/` that is gone, and print it, in code/tools/scripts/verify_docs.py with its tests in code/tools/tests/test_verify_docs.py, as in plan.md, step 1 (FR-006).
  - Write the table of tests first. The two cases that must pass fail before the change with `invalid_local_document_link` and `invalid_local_document_fragment`; the others pass before and after.
  - Print the event, document and link as in data-model.md, *Note of the docs check*, in no more than two lines.
  - Check: `uv run --directory code/tools --no-sync python -m pytest -q tests/test_verify_docs.py` passes, and so does the quick check, without any note.

## Phase 2: User Story 1 - Roll back without the copy section (Priority: P1)

**Goal**: *Roll back* stands on its own, and the copy tool and its guide are gone.

**Independent Test**: Read *Roll back* from top to bottom; step 2 has everything for the pulls.

- [X] T002 [US1] Put the texts of plan.md, step 2, into docs/runbooks/image-publishing.md, delete the row about the copy in docs/runbooks/terraform-delivery.md, and delete code/tools/scripts/copy_int_images.py, code/tools/tests/test_copy_int_images.py and the tests of the copy in code/tools/tests/test_static_checks.py (FR-001 to FR-004).
  - First replace `test_int_copy_and_rollback_share_anonymous_pulls` with the test of step 2. It fails before the guide changes, because the step has no `docker pull` line.
  - Leave `test_rollback_returns_both_apps_to_one_commit` unchanged.
  - Check: `uv run --directory code/tools --no-sync python -m pytest -q tests/test_static_checks.py` and the quick check pass. The docs check prints the notes for spec 113.

## Phase 3: User Story 2 - Search and CI without dead tools (Priority: P1)

**Goal**: The other tools, their tests, the workflow and the text about them are gone.

**Independent Test**: Steps 1 to 4 of [quickstart.md](quickstart.md).

- [X] T003 [US2] Delete code/tools/scripts/rollout_report.py, code/tools/tests/test_rollout_report.py and the section about the report in docs/environments.md, and remove the recording (data-model.md, *Recording in check_environment.py*) from code/tools/scripts/check_environment.py and its four tests from code/tools/tests/test_check_environment.py, as in plan.md, step 3 (FR-001, FR-004, FR-005, FR-007).
  - First add the test that a failing revision keeps its listed reason, and see it pass on the old code. To see that it protects the line, force the condition in line 578 to true: the test must fail. Then undo that.
  - Check: `uv run --directory code/tools --no-sync python -m pytest -q tests/test_check_environment.py` and the quick check pass. No other existing test in that file changes.
- [ ] T004 [US2] Delete code/tools/scripts/release_checks.py, code/tools/scripts/verify_release.py, code/tools/tests/test_release.py and .github/workflows/release.yml, and change docs/development-setup.md and code/management/tests/integration/test_configuration_persistence.py as in plan.md, step 4 (FR-001, FR-004, FR-005).
  - Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_configuration_persistence.py` and the quick check pass.
- [ ] T005 [US2] Delete code/tools/scripts/verify_multimodal.py, code/tools/scripts/qualify_environment.py, code/tools/tests/test_verify_multimodal.py and code/tools/tests/test_qualify_environment.py, and change docs/development-setup.md, docs/configuration-guide.md, docs/runbooks/monitoring.md, docs/acceptance/live-environment.md and docs/acceptance/multimodal-agent-management.md as in plan.md, step 5 (FR-001, FR-004).
  - In the two acceptance records, only turn links into plain text; keep every word.
  - Check: the quick check passes.

## Phase 4: Final check

- [ ] T006 Follow steps 1 to 5 of quickstart.md on the finished change, and correct what they find in the files of T001 to T005 (FR-006, FR-008, SC-001, SC-002, SC-004). Step 6 needs CI and belongs to converge (SC-003).
  - Check: the results that quickstart.md names, among them six notes and at least 5,000 fewer lines.
  - Log the results with `gates.py log`.

## Order

T001, then T002 (User Story 1, the smallest useful part), then T003 to T005 (User Story 2), then T006.
