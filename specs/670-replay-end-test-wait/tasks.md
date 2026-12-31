# Tasks: The keyboard test of the comparison waits for the confirmed end

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
`<file>` is `code/management/tests/browser/test_test_lab_replay.py`. `<pytest>` is
`uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_test_lab_replay.py`.
`<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`; run
`<ci> prepare` and `<ci> frontend` once first. `<ci> check` passes after every task.

## Phase 1: User Story 1 - A right page doesn't fail the test (Priority: P1)

**Goal**: The keyboard test and the voice test pass however late the end is confirmed.

**Independent test**: Run both with the confirmation held back.

- [ ] T001 [US1] Reproduce `FR-001` with `code/management/tests/browser/test_test_lab_replay.py::test_keyboard_compares_with_another_version_and_goes_on_writing`; expected failure: the focus is on the conversation, not on "Compare with…"; fix task T002
  Steps 1 to 3 of the plan: add the helper and use it in the stand-ins of the keyboard test and the voice test, with `release` still after the focus check. No other check changes.
  Check: `<pytest> -k "keyboard_compares or voice_session_on"` fails in all four cases, each on the focus check after "Back to session" (SC-001). From T001 until T002 these are the only failures allowed.
- [ ] T002 [US1] Fix `FR-001`: call `release` before "Back to session" in both tests in `<file>`, steps 2 and 3 of the plan (FR-001, FR-003, FR-004); rerun `code/management/tests/browser/test_test_lab_replay.py::test_keyboard_compares_with_another_version_and_goes_on_writing`
  See the keyboard test fail once in `release`, within its upper limit, with a temporary change of the helper that never sends the message on (story 1, scenario 4). Undo the change before the commit.
  Check: the command of T001 passes in all four cases, and the diff of the two tests against `origin/main` removes no check.

## Phase 2: User Story 2 - Going back early is tested too (Priority: P1)

**Goal**: A test notices when the focus gets lost after going back early.

**Independent test**: Hold the confirmation, go back and check the focus.

- [ ] T003 [US2] Add `test_going_back_before_the_replay_has_ended_focuses_the_conversation` to `<file>` and name both orders in `docs/testing.md`, steps 4 and 5 of the plan (FR-002, FR-004, FR-005)
  See the test fail once with a temporary change of `close()` in `code/management/management_app/components/lab_replay_js.py` that leaves out the move of the focus to the conversation (SC-003). Undo the change before the commit.
  Check: `<pytest>` passes for the whole file, `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes, and `git diff --stat origin/main...HEAD -- code/management/management_app` prints nothing (SC-004).

## Phase 3: User Story 1 - The proof (Priority: P1)

**Goal**: The corrected tests pass on a busy machine.

**Independent test**: The rounds of SC-002 with all CPUs busy.

- [ ] T004 [US1] Run the voice test 3 times, then the keyboard test and the new test together 20 times in a row, with all CPUs busy, step 6 of the plan (FR-001, FR-002, SC-002)
  Use 10 rounds instead of 20 only if the time of the session gets short, and log the reason. If a test fails, repair its wait and start its rounds again.
  Check: the commands under "With all CPUs busy" in [quickstart](quickstart.md) pass in every round. Log the number of rounds and the duration in the ledger.

## Dependencies and execution order

T001 to T004, one after the other: the first three change the same file, and T004 proves the
result.
