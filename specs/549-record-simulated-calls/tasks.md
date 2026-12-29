# Tasks: Console v2 · Record and play the voice calls of simulated callers

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contract](contracts/recording-claim.md), [quickstart.md](quickstart.md)

Merge `main` before the first task and before the last push, because #546 and #551 change the voice code
of the runtime and its documents. Each task is one pushed commit. Write its tests first and see them fail.
Results go to the ledger's history, not here.

The pages offer the choice for one call with T002 and on Quality with T003, so each push works by itself.

## Phase 1: Play one recorded call (US1, US3)

**Goal**: An editor records one voice call and plays it next to its transcript.
**Independent test**: one call with the stand-in for the runtime, and the browser journey of the Simulated callers page.

- [ ] T001 [US1] Let the runtime record the answering side of a simulated call for its starter, and keep this change small: `ownerId` in `code/backend/src/caller_runtime/domain/conversation.py`, the narrowed refusal in `adapters/identity.py`, the owner and the fitting source in `services/recording.py`, and `simulatedRecordingAvailable` in `api/status.py`. In the console, add `ownerId` to the claim in `code/management/management_app/models/test_session.py`, accept the new status field in `adapters/runtime_status_client.py`, and leave it out of the page status in `api/status.py`. `services/conversation.py`, `speech_parts.py`, `wait_feedback.py` and `observability.py` of the runtime stay as they are. Update *Test recordings v1* and the status in `docs/conversation-endpoints.md`, and *Sound of simulated calls* and *Test voice recordings* in `docs/security.md`. (FR-002, FR-003, FR-006, FR-009, FR-010, FR-011)
  - Tests first in `code/backend/tests/unit/test_workload_identity.py` and `tests/unit/test_recording_events.py`: one table with each row of both tables of the claim in the contract; the owner is the starter within the tenant of the permit; two calls of the same starter have different places and the same owner. In `tests/unit/test_caller_voice.py` and `tests/contract/test_caller_voice_endpoint.py`: the caller's side with a claim is refused, and the answering side is recorded once with both voices. In `tests/contract/test_status_endpoint.py`: the field is there only while the runtime records. In `tests/integration/test_recording_failures.py`: with all places taken or a recorder that breaks, the call has the same end and transcript as without a recording. Known words and the starter's ID are in no log. In `tests/contract/test_permit_vector.py` of both applications: the same signed permit with `ownerId`. In `code/management/tests/contract/test_status_api.py`: a status with and without the field is accepted, and the page status doesn't show it. The tests of Test Lab pass unchanged.
  - Check: `uv run --locked pytest tests/unit/test_workload_identity.py tests/unit/test_recording_events.py tests/unit/test_caller_voice.py tests/contract/test_permit_vector.py tests/contract/test_caller_voice_endpoint.py tests/contract/test_status_endpoint.py tests/integration/test_recording_failures.py` passes in `code/backend`, and `uv run --locked pytest tests/contract/test_permit_vector.py tests/contract/test_status_api.py` passes in `code/management`.
- [ ] T002 [US1] Record one call and play it: the one function that decides whether recording is possible, and the claim for the answering side in `code/management/management_app/services/evaluation_talk.py` and `services/caller_calls.py`; the ID from `ready` in `adapters/caller_voice_client.py`; the choice and the results in `services/caller_tries.py`, `services/run_reading.py` and `models/evaluation_runs.py` (`data-model.md`, `CallerTry.recordings` and `TryItem.recording`), wired in `composition.py`. Show the choice in `state/caller_try.py` and `components/caller_try.py`, and the player or its sentence in the shared dialog and panel through a second use of the player in `components/lab_recordings.py`, without its **Delete** (*Playing and missing recordings* and *Pages* in the plan). Update `docs/architecture.md` with the Mermaid sequence of a recorded call and the store in the flow of a voice call, both in the section "Evaluation Module", and link them from `docs/management-frontend.md` and `docs/security.md`. Update `docs/management-frontend.md` with the choice and the player. (FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-009, FR-010, FR-011)
  - Tests first in `code/management/tests/integration/test_caller_tries.py`: with the choice, only the answering side has the claim, with the starter as owner, and the ID is stored with the call; without the choice, and for text, there is no claim and nothing new is stored; one table for the availability (no storage, recording off, runtime without the new field, status late or broken), in which the choice isn't offered and a start that asks for it makes the call without the claim; a refused place and a malformed ID of a recording leave the call as it is, without a recording; a person who joins a call that is going on doesn't change its choice; a call that was put back names its latest recording; known words are in no log. In `tests/unit/test_evaluation_models.py`: the rules under *Integrity* in `data-model.md`, and a call stored before keeps its exact form. In `tests/unit/test_callers_state.py`: the choice is off after each start and each change of the caller. In `tests/contract/test_recordings.py`: a second tester plays the recording of a call. In `tests/browser/test_callers.py`, one journey with the keyboard, both themes with axe, and 320 px: choose, start, play, pause and jump; and one table with each row of *Playing and missing recordings*. `tests/browser/test_lab_recordings.py` passes unchanged.
  - Check: `uv run --locked pytest tests/integration/test_caller_tries.py tests/integration/test_live_composition.py tests/unit/test_evaluation_models.py tests/unit/test_callers_state.py tests/contract/test_recordings.py tests/browser/test_callers.py tests/browser/test_lab_recordings.py` passes in `code/management`.

## Phase 2: Play the calls of a run on Quality (US2, US3)

**Goal**: An editor records the calls of a run and opens each of them, also one that no judge failed.
**Independent test**: a run with two voice callers and one text caller, and the browser journey of the Quality page.

- [ ] T003 [US2] Record the calls of a run on Quality: the choice through `code/management/management_app/services/quality_runs.py` and `services/evaluation_runs.py`, with the function of T002 asked again before each call, and the fields in `models/evaluation_runs.py` (`data-model.md`, `Run.recordings` and `CallerItem.recording`). Show the choice in the question before the start and the list **Recorded calls** in `state/quality.py`, `state/run_view.py`, `components/quality.py` and `components/run_view.py`, with the dialog and the player of T002 (*Quality* and *Pages* in the plan). Update `docs/management-frontend.md` and `docs/testing.md`. (FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-009, FR-010, FR-011)
  - Tests first in `code/management/tests/integration/test_voice_calls.py`: each call has the claim with the same ID of the run and its own recording, and text conversations have none; recording ends between two calls, and the next call is made without the claim; the same run with all places taken, with a recorder that breaks and without the choice has the same transcripts, scores, summary and verdict. In `tests/integration/test_quality_runs.py`: the choice is offered only with a voice caller, and a run on a draft stays closed to others. In `tests/integration/test_evaluation_runs.py` and `tests/unit/test_evaluation_models.py`: a run stored before keeps its exact form, and the rules under *Integrity* hold for a run. In `tests/unit/test_quality_state.py`: the choice is off each time the question opens; the list names every recorded call and no other; a position that is in neither list can't be opened. Extend the one journey in `tests/browser/test_quality.py` with the keyboard, both themes with axe, and 320 px: choose, start, and play a failed call and one that no judge failed.
  - Check: `uv run --locked pytest tests/integration/test_voice_calls.py tests/integration/test_quality_runs.py tests/integration/test_evaluation_runs.py tests/unit/test_evaluation_models.py tests/unit/test_quality_state.py tests/browser/test_quality.py` passes in `code/management`.

## Phase 3: Delete the recordings (US4)

**Goal**: The starter deletes all recordings of a call or run, and nobody else can.
**Independent test**: the existing route with a run that goes on, that has just ended and that has ended, and the button on both pages.

- [ ] T004 [US4] Delete the recordings of a call or run: the check for its end before a deletion starts, in `code/management/management_app/services/recordings.py` with a read by the ID of the recordings in `adapters/evaluation_run_store.py`, wired in `composition.py` and `live.py`; the button with its question and answers for the starter in `state/caller_try.py`, `state/run_view.py`, `components/caller_try.py`, `components/quality.py` and the browser code in `components/lab_recordings.py` (*Deleting* in the plan). Update the deletion in `docs/conversation-endpoints.md`, `docs/security.md` and `docs/management-frontend.md`, and the order of the rollout and the way back in `docs/runbooks/recordings.md` and `docs/runbooks/evaluation.md`. (FR-007, FR-008, FR-010, FR-011)
  - Tests first in `code/management/tests/integration/test_recording_erasure.py`: one table for a call and a run that goes on between two calls, that ended 59 and 60 seconds ago, and whose record has expired; a refused deletion deletes nothing, starts no deletion, and a later one takes every recording; a storage that can't be read deletes nothing. In `tests/contract/test_recordings.py`: another editor, a tester and the same ID in another tenant get `404`, also while the run goes on; the results stay as they were after a deletion. In `tests/unit/test_callers_state.py` and `tests/unit/test_quality_state.py`: only the starter gets the ID and the button, after the end, with at least one recording and for less than 30 days. In `tests/browser/test_callers.py`, one table with each row of the answers in *Deleting*, with "deleted" only after `204`; the keyboard, and the focus after the question. Extend the journey in `tests/browser/test_quality.py` with deleting and the sentence of an opened call after it.
  - Check: `uv run --locked pytest tests/integration/test_recording_erasure.py tests/contract/test_recordings.py tests/integration/test_live_composition.py tests/unit/test_callers_state.py tests/unit/test_quality_state.py tests/browser/test_callers.py tests/browser/test_quality.py` passes in `code/management`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Order and coverage

Tasks run in order, because each uses the one before. None can run in parallel. The first usable result is
there after T002.

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-004, FR-005 | T002, T003 |
| FR-002, FR-003, FR-006, FR-009 | T001, T002, T003 |
| FR-007 | T002, T003, T004 |
| FR-008 | T004 |
| FR-010, FR-011 | T001, T002, T003, T004 |

| Success criteria | Tasks |
| --- | --- |
| SC-001, SC-005 | T002, T003 |
| SC-002, SC-003 | T001, T002, T003 |
| SC-004 | T004 |
