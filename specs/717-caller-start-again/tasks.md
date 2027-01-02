# Tasks: A test run starts a call once more when the simulated caller breaks first

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. "Quick check" means
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Stories 1 and 2 - One more start, and only then (P1)

**Goal**: A fault of the simulated caller before the first word no longer costs a goal, and no
other failure is repeated.

**Independent test**: The regression of T001 and the table of T002.

- [ ] T001 [US1] Reproduce `FR-009` of specs/513-voice-caller-runs (here FR-001) with `code/management/tests/integration/test_voice_calls.py::test_a_second_start_saves_a_call_whose_caller_breaks_first`; expected failure: the call is an error with `conversation_broke` after one start instead of finished after two; fix task T002
  Break the caller's side once, right after both sides are ready and before any speech. Expect a finished call, two starts, nobody left on the line and no error in the numbers of the run.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_voice_calls.py -k second_start` fails for this reason only.
- [ ] T002 [US1] Fix `FR-009` of specs/513-voice-caller-runs (here FR-001 to FR-006, FR-008 and FR-011) in `code/management/management_app/services/voice_conversation.py`, `code/management/management_app/services/evaluation_talk.py`, `code/management/management_app/services/evaluation_runs.py`, `code/management/management_app/adapters/caller_voice_client.py` and `code/management/management_app/models/evaluation_runs.py`; rerun `code/management/tests/integration/test_voice_calls.py::test_a_second_start_saves_a_call_whose_caller_breaks_first`
  Follow *Design* in the plan and the rules in data-model.md for `CallerItem.startedTwice`.
  In the same commit, add one table to the test file, with the number of starts and the result of each case: the caller's side breaks twice; it breaks after the greeting began, after an unfinished word and after the caller began; Allegro's side breaks; both break, in either order; the run is cancelled after the first failure; the second start finds the runtime full and waits; the app restarts while the call waits for its second start, which then fails. Add one test that a greeting which begins while the first call is being ended doesn't prevent the second start, and that a recorded run keeps only the recording of the second call. In `code/management/tests/unit/test_voice_conversation.py`, check which endings count as before the first word, also `caller_silent` and `caller_failed`, and that a time limit doesn't. In `code/management/tests/integration/test_caller_tries.py`, check that a single try ends with an error after one start.
  Correct the two statements in `docs/architecture.md` that a broken item and a broken call aren't repeated, and add to *Go back to an older image* in `docs/runbooks/evaluation.md` that an older image can't read a run in which a call was started twice.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_voice_calls.py tests/integration/test_caller_runs.py tests/integration/test_caller_tries.py tests/unit/test_voice_conversation.py` and the quick check pass.

## Phase 2: User Story 3 - The second start is not hidden (P2)

**Goal**: The result of a run names each call that was started twice.

**Independent test**: The test of T003.

- [ ] T003 [US3] Name the calls in the result (FR-007, FR-008) in `code/management/management_app/state/run_view.py`, `code/management/management_app/state/quality.py` and `code/management/management_app/state/caller_runs.py`, and describe the line in `docs/management-frontend.md`
  Write the test first, in `code/management/tests/integration/test_voice_calls.py`: both pages show "Started twice: " with the names, also of a passed call and of one that is an error, separated by a comma if there are more; a run without a second start, and one stored before this feature, show the text of today.
  Check: that test file, `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_quality_state.py` and the quick check pass.

## Phase 3: User Story 4 - The log names the cause (P2)

**Goal**: An operator sees why the caller's side failed.

**Independent test**: The tests of T004.

- [ ] T004 [US4] Write the cause (FR-009, FR-010) from `code/backend/src/caller_runtime/api/caller_voice.py`, `code/backend/src/caller_runtime/adapters/gpt_live.py` and `code/backend/src/caller_runtime/observability.py` as in contracts/caller-side-cause.md, and explain it in `docs/conversation-endpoints.md` and `docs/runbooks/monitoring.md`
  Write the tests first. In `code/backend/tests/contract/test_caller_voice_endpoint.py`: the cause for a silent voice, an unusable answer, a broken voice connection and an app that went away, and none for a stopped call. In `code/backend/tests/unit/test_admission.py`: a send that fails with and without a close code, one entry for more failed sends of a session, the entry of today for a read that fails after it, none for a session that has ended or was refused, and no text of the error.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_admission.py` and the quick check pass. After the change of the documentation, `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes; it needs Chromium from `ci.py frontend`, otherwise Project checks runs it.

## Dependencies and execution order

T001, T002 and T003 in this order, because T003 reads the fact that T002 stores. T004 needs none of
them. T001 and T002 are pushed together. Project checks must be green before merge.
