# Tasks: Allegro asks whether the caller is still there before it hangs up

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Merge `main` before T001. The paths of the runtime are below
`code/backend/src/caller_runtime/`, those of its tests below `code/backend/tests/`.
`<pytest>` is `uv run --directory code/backend --no-sync python -m pytest -q`, and `<check>`
is `uv run --project code/tools --locked python code/tools/scripts/ci.py check`. Both come
from the [project instructions](../../.github/copilot-instructions.md). `observed_speech`
in `api/voice.py` and its use stay as they are.

## Phase 1: User Story 1 - Allegro asks before it hangs up (Priority: P1)

**Goal**: A silent caller hears the question first, and the goodbye one idle limit later.

**Independent test**: Stay silent until the idle limit, with and without an answer.

- [X] T001 [US1] Reproduce `FR-001` with `code/backend/tests/integration/test_idle_question.py::test_a_silent_caller_is_asked_before_the_goodbye`; expected failure: the goodbye starts at the first idle limit, and no question is sent; fix task T002
  The caller says nothing until the idle limit. Expect one fixed question to the voice model, no goodbye and an open call. After another idle limit expect the goodbye and the reason `inactivity`.
  Check: `<pytest> tests/integration/test_idle_question.py -k asked_before` fails for this reason.
- [X] T002 [US1] Fix `FR-001` with the new `code/backend/src/caller_runtime/services/idle_question.py` and implement steps 1 to 4 of the plan without the phrases (FR-001 to FR-003, FR-006 to FR-009); rerun `code/backend/tests/integration/test_idle_question.py::test_a_silent_caller_is_asked_before_the_goodbye`
  Tests first, in `unit/test_idle_question.py`: a table of question, goodbye and nothing. In `integration/test_voice_session_end.py`, so that the file of T001 stays the same between the failing and the passing run: the caller answers and gets a new question at a later silence, a request after the question is handled, the second limit counts from the end of the question, the question can't be sent or isn't spoken and the call still ends, the time limit comes between question and goodbye, and a text conversation gets no question. Add the event to `observability.py` and `unit/test_observability.py`, and check that it holds no words. Let the existing tests of the goodbye for inactivity in `integration/test_voice_session_end.py`, `integration/test_turn_timing.py` and `integration/test_voice_records.py` pass two idle limits; the tests of the other limits stay unchanged. Update `docs/conversation-endpoints.md` with its diagram, `docs/architecture.md`, `docs/runbooks/scaling.md`, `docs/capacity.md`, `docs/configuration-guide.md` and `docs/runbooks/monitoring.md`, step 6 of the plan.
  Check: the T001 command passes, then `<pytest> tests/integration tests/unit tests/contract/test_voice_endpoint.py` and `<check>` pass.
- [X] T003 [P] [US1] Correct the help text of the idle timeout with one constant in `code/management/management_app/state/settings.py`, used by `code/management/management_app/pages/channels.py` and `code/management/management_app/pages/settings.py`, step 5 of the plan (FR-010)
  Test first, in the new `code/management/tests/unit/test_idle_timeout_help.py`: both pages show the range and the same sentences, and neither says that every conversation ends after this time.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_idle_timeout_help.py` and `<check>` pass.

## Phase 2: User Story 2 - A caller who asked for a moment gets time (Priority: P2)

**Goal**: After "Take your time", the question comes after 60 seconds at the earliest.

**Independent test**: Let Allegro agree to a moment, stay silent and measure the time.

- [X] T004 [US2] Recognize the listed phrases in Allegro's words and wait 60 seconds in `code/backend/src/caller_runtime/services/idle_question.py`, steps 1 to 3 and "The list of phrases" of the plan (FR-004, FR-005)
  Tests first, in `unit/test_idle_question.py`: a table with each phrase in a sentence, both forms of the apostrophe, a phrase in two pieces, and sentences that must not match ("No problem", "One moment please, I'm checking"). Then the times: 60 seconds with a limit of 30, the idle limit with 120, words of the caller that arrive late, words of the caller that end the moment, also after a new connection of the voice model, and a phrase in the question itself. In `integration/test_voice_session_end.py`: the call of the issue from "One moment" to the question, and `moment` in the event. Add the requested moment to `docs/conversation-endpoints.md` with its diagram, `docs/architecture.md`, `docs/runbooks/scaling.md`, `docs/configuration-guide.md`, `docs/capacity.md` and `docs/runbooks/monitoring.md`.
  Check: `<pytest> tests/integration tests/unit tests/contract/test_voice_endpoint.py` and `<check>` pass.

## Dependencies and execution order

T001, T002, then T004: they share the module, `services/conversation.py` and the
documentation. T001 and T002 are pushed together, so that the branch stays green. T003
touches only the management application and can run at any time, but its text is true only
with T002, so both are in this pull request. After T002 the hang-up of the issue is fixed.

## Phase 3: Convergence

- [X] T005 Give the double of a voice call in `code/backend/tests/load/test_record_capacity.py` the real `IdleQuestion`, so that the load tests of the voice endpoint pass with the question before the goodbye, per Constitution IX (partial)
  Check: `<pytest> tests/load/test_record_capacity.py` and `<check>` pass. Record the results in the ledger.

## Phase 4: Review

- [X] T006 Withhold the question when the caller speaks before it is sent, keep Allegro's words that began after the caller's late words ended, and forget them at the end of the call, in `code/backend/src/caller_runtime/services/idle_question.py` and `code/backend/src/caller_runtime/services/conversation.py` (FR-002, FR-004, FR-008)
  Tests first: words of the caller that arrive while the send waits, in `integration/test_voice_session_end.py`; the question, a new "Take your time" and the late "One moment", in `unit/test_idle_question.py`; the cleanup in `integration/test_content_privacy.py`.
  Check: `<pytest>` with these three files and `tests/load/test_record_capacity.py`, and `<check>` pass. Record the results in the ledger.
- [X] T007 Let the help text of the idle timeout speak only of voice calls, in `code/management/management_app/state/settings.py` and `docs/configuration-guide.md`, step 5 of the plan (FR-010, SC-004)
  Test first, in `code/management/tests/unit/test_idle_timeout_help.py`: both pages show the new sentences, and neither says that a conversation ends after this time.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_idle_timeout_help.py` and `<check>` pass. Record the results in the ledger.
