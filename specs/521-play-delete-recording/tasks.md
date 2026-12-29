# Tasks: Play and delete a recorded session in Test Lab

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md) and [quickstart](quickstart.md)

Run the commands from the repository root. Each task writes its test first, sees it
fail, and is pushed as one commit. Record observed results in the ledger, not here.

## Phase 1: User Stories 1 and 3 - Listen again, also after a reload

**Goal**: The Session tab plays the recording of the ended session and the last ten.

**Independent test**: Record a session, end it, play it, reload and play it again.

- [X] T001 [US1] [US3] Play recordings in Test Lab with the new `code/management/management_app/components/lab_recordings.py` (steps 2 to 5 and 7 of the plan; FR-001 to FR-004, FR-006 to FR-011, FR-013 to FR-016)
  The browser remembers `Remembered recording.id` and `Remembered recording.at`, both defined in `data-model.md`, and nothing else.
  Test first: `test_lab_recordings` in the new `code/management/tests/browser/test_lab_recordings.py` covers every row of the quickstart's table except deleting, plus both themes at 320 px, the keyboard and accessibility; expected failure: there is no "Recording" part. It also checks what the browser remembers.
  Also change, below `code/management/management_app/`: `components/live_audio_js.py` (only the method for the text), `components/lab_audio_js.py` and `pages/test_lab.py`. Existing tests that quote Test Lab's old sentence get the new one; `test_test_page.py` stays unedited. Update the Test Lab parts of `docs/management-frontend.md` and `docs/configuration-guide.md`, and the browser's memory in `docs/security.md`.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_lab_recordings.py code/management/tests/browser/test_test_lab.py code/management/tests/browser/test_test_page.py` passes (quickstart), and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` reports no findings (Project checks).

## Phase 2: User Story 2 - Delete a recording

**Goal**: A tester removes a recording for good.

**Independent test**: Delete a recording, reload and look for it.

- [X] T002 [US2] Delete a recording after a question in `code/management/management_app/components/lab_recordings.py` (step 6 of the plan; FR-005, FR-010, FR-013, FR-015, FR-016)
  Test first: extend `test_lab_recordings` in `code/management/tests/browser/test_lab_recordings.py` with the row about deleting: cancel, 503, 204 and a reload, the focus after each, a 404 after **Delete**, and a session that has expired or belongs to somebody else, which deletes and forgets nothing; expected failure: there is no **Delete**. Describe deleting in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: the two commands of T001 pass, and so does `uv run --project code/management --locked python -m pytest -q code/management/tests/contract/test_recordings.py`, unedited.

## Phase 3: Narrower right of the runtime

**Goal**: The runtime can create and extend a recording but not replace one.

- [X] T003 Keep only `add/action` for the runtime in `code/infra/terraform/app_environment/recordings.tf` (step 1 of the plan; FR-012, FR-016)
  Test first: change the expected rights and the message in `code/infra/terraform/app_environment/tests/composition.tftest.hcl`; expected failure: the role still has `write`. Name the right in `docs/security.md`, and add the check of creating, appending and a refused replacement to step 3 of "Before enabling capture" in `docs/runbooks/recordings.md`.
  Check: `uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check` passes (job `terraform` in CI).

## Dependencies and execution order

T001, then T002, which uses its component, then T003. T003 doesn't depend on the
others, but it edits `docs/security.md` like T001. T001 alone is already useful.
