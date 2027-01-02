# Tasks: A test run holds two simulated calls at the same time

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. "Quick check" means
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`, and "docs check" means
`uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`. In each task, write
the tests first and see them fail for the named reason.

Product code stays below 300 new lines, counted with `git diff --numstat` against the default branch
after each task. If it would pass 300, stop and ask, as *Size* in the plan says.

## Phase 1: User Story 2 - Two calls stay separate (P1)

**Goal**: The runtime accepts a second call, and a run can hold two without mixing anything.

**Independent test**: The tests of T001 and T002.

- [X] T001 [US2] Accept the second technical identity (FR-008, FR-009, FR-011, FR-017) in `code/backend/src/caller_runtime/api/caller_voice.py` as in contracts/caller-identities.md, and describe it in `docs/conversation-endpoints.md` and `docs/security.md`
  Write the list of both identities into `code/contracts/permit_vector.py` and compare the runtime with it in `code/backend/tests/contract/test_caller_voice_endpoint.py`. In the same file: both identities have a session at the same time; a second session of the same one is refused as busy; any other identity, also an ordinary one, is refused; neither of them is accepted with a permit whose hash doesn't fit, or on the address for conversations of a person. Before the change, the second identity is refused.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py`, the quick check and the docs check pass.
- [X] T002 [US2] Hold as many calls at the same time as the run says (FR-002, FR-004 to FR-008, FR-010, FR-011, FR-016, FR-017) in `code/management/management_app/models/evaluation_runs.py`, `code/management/management_app/services/evaluation_runs.py`, `code/management/management_app/services/evaluation_talk.py`, `code/management/management_app/services/caller_calls.py`, `code/management/management_app/adapters/caller_voice_client.py` and `code/management/management_app/services/agent_sound.py`, with the field `Run.callsAtOnce` from data-model.md
  In `code/management/tests/voice_double.py`, give each call a made-up runtime of its own. In `code/management/tests/integration/test_voice_calls.py`, add one table of runs with 1 and 2, with and without text conversations: the most calls at the same time, at most four open sides, different identities on both sides, and for each call only its own words, times, ending, recording and scores. Before the change, 2 is refused as an unknown argument. Also with 2: one call breaks, gets a second start or finds a full runtime while the other one goes on; a cancel ends both within two seconds, also from another instance, and no other call starts; the app restarts while both speak; only one place is free; only one call is left; both end at the same moment and each is stored and judged once; judges find no place and ask again; a single try runs beside them. After each case all three places are free. A run with 1 sends the identities of today.
  In `code/management/tests/integration/test_evaluation_runs.py`: 0 and 3 are refused; a run without calls or without the purpose Quality stores no number; a stored run without it stays readable and counts as 1. Compare the identities with `code/contracts/permit_vector.py`. In `code/management/tests/unit/test_agent_sound.py`, six ended calls wait instead of three.
  Correct `docs/architecture.md` with its diagram that says one call at a time, the number of waiting sounds and their memory there and in `docs/security.md`, and add to *Go back to an older image* in `docs/runbooks/evaluation.md` what *Recovery* in the plan says.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_voice_calls.py tests/integration/test_evaluation_runs.py tests/integration/test_caller_runs.py tests/integration/test_caller_tries.py tests/unit/test_agent_sound.py tests/unit/test_voice_conversation.py`, the quick check and the docs check pass.

## Phase 2: User Story 1 - A run is faster (P1)

**Goal**: The editor chooses the number in the dialog.

**Independent test**: The tests of T003.

- [X] T003 [US1] Offer **Calls at the same time** (FR-001, FR-003, FR-004, FR-017) in `code/management/management_app/services/quality_runs.py`, `code/management/management_app/state/quality.py` and `code/management/management_app/components/quality.py`, and describe it in `docs/management-frontend.md` and `docs/runbooks/evaluation.md`
  In `code/management/tests/unit/test_quality_state.py`: the choice is there only for a run with voice calls, is 1 each time the question opens, refuses other values, and reaches the start; the longest time and the total follow it. In `code/management/tests/integration/test_quality_runs.py`: the longest time for 1 and 2, also with one caller and with different limits, and the stored number. Adapt `code/management/tests/editor_app.py`. In `code/management/tests/browser/test_quality.py`: choose 2 with the keyboard in both themes and at 320 px, with the name of the group and the pressed state. Before the change, the dialog has no such choice.
  In `docs/runbooks/evaluation.md`, describe the comparison of both runs in `int` from quickstart.md, and that nobody starts a run with 2 until both apps are updated.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_quality_state.py tests/integration/test_quality_runs.py`, the same for `tests/browser/test_quality.py` after `ci.py frontend`, the quick check and the docs check pass.

## Phase 3: User Story 3 - The log shows the load (P1)

**Goal**: A maintainer sees how many conversations ran and how busy the runtime was.

**Independent test**: The tests of T004.

- [X] T004 [P] [US3] Write `runtime.load` (FR-012, FR-013, FR-017) from the new `code/backend/src/caller_runtime/services/load.py`, started in `code/backend/src/caller_runtime/composition.py` and allowed in `code/backend/src/caller_runtime/observability.py`, as in contracts/load-line.md
  In the new `code/backend/tests/unit/test_load.py`: one line for each interval with conversations and none without; the limit from a file with half a processor, with no limit, with unreadable text and without a file; 100 % at the limit, and one whole processor with `processor_limit_known` false; a blocked event loop shows as the delay; no memory on a system that doesn't tell it; a failed write doesn't end the task. In `code/backend/tests/unit/test_observability.py`, the fields are closed and other ones are dropped. In `code/backend/tests/integration/test_content_privacy.py`, the line of a running conversation has none of the known texts and identities, both sides of a simulated call count, and the task ends with the app. Before the change, the event is unknown.
  Explain the line, how to read it, and that two calls can have entries of the same second, in `docs/runbooks/monitoring.md` and `docs/capacity.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_load.py tests/unit/test_observability.py tests/integration/test_content_privacy.py`, the quick check and the docs check pass.

## Phase 4: User Story 4 - The result names the number (P2)

**Goal**: Nobody compares the times of two runs that were made differently.

**Independent test**: The tests of T005.

- [X] T005 [US4] Name the number in the result and in the comparison (FR-014, FR-015, FR-017, FR-018) in `code/management/management_app/services/quality_comparison.py`, `code/management/management_app/state/answer_times.py` and `code/management/management_app/state/quality.py`, and describe it in `docs/management-frontend.md`
  In `code/management/tests/unit/test_quality_state.py` and `code/management/tests/unit/test_quality_comparison.py`, one table: both runs with 1, both with 2, one with each, and one from before this feature. With the same number, all texts of today stay and the number joins the result. With different numbers, both times are there with their numbers, no text says faster or slower, one sentence says why, and the pass rates are still compared. The line of the last runs, the verdict and the thresholds don't change. A run without calls names no number. Before the change, the result has no number.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_quality_state.py tests/unit/test_quality_comparison.py tests/integration/test_quality_runs.py`, the quick check and the docs check pass.

## Dependencies and execution order

T001, T002, T003 and T005 in this order: a call with the second identity needs T001, and T003 and
T005 use the number that T002 stores. T004 needs none of them and shares no file with them. Each task
is one commit that can be pushed alone. Until T003, every run still holds one call at a time.

The smallest useful part is T001 to T003. Project checks must be green before merge. The comparison in
`int` (SC-001, SC-006) is done by the maintainer after the merge, as in [quickstart.md](quickstart.md).

## Phase 5: Convergence

- [X] T006 Refuse both technical identities of simulated callers for the voice and text conversations of people, with one check for both places, per FR-009 (partial)
  Put the check next to `verify_permit` in `code/backend/src/caller_runtime/api/connection.py`, and use it in `code/backend/src/caller_runtime/api/voice.py` and `code/backend/src/caller_runtime/api/text.py`. In `code/backend/tests/contract/test_caller_voice_endpoint.py` and `code/backend/tests/contract/test_text_endpoint.py`, a permit of each identity without the hash of a caller is refused as `permit_invalid` before anything starts. Before the change, both addresses accept it. Correct `docs/security.md` and `docs/conversation-endpoints.md`. Record the observed results in the ledger.
  Check: both test files, `code/backend/tests/contract/test_voice_endpoint.py`, the quick check and the docs check pass. Product code stays below 320 new lines.
