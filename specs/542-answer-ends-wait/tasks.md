# Tasks: In a voice call, the answer is heard and ends the wait

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Merge `main` before T001. The paths of the code are below
`code/backend/src/caller_runtime/`, those of the tests below `code/backend/tests/`.
`<pytest>` is `uv run --directory code/backend --no-sync python -m pytest -q`, and `<check>`
is `uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Story 1 - The caller hears the answer (Priority: P1)

**Goal**: An answer that nobody heard comes again once, or is recorded as not delivered.

**Independent test**: Let the caller speak right after the answer was sent.

- [X] T001 [US1] Reproduce `wait-sequence` with `code/backend/tests/integration/test_voice_wait_feedback.py::test_an_answer_lost_to_the_caller_is_sent_again_once`; expected failure: the answer is sent only once, although no word of it was spoken; fix task T002
  The caller speaks right after the answer was sent. Expect that the answer isn't sent while the caller speaks, that it comes once more after that, and that it isn't sent a third time once the voice model has said words.
  Check: `<pytest> tests/integration/test_voice_wait_feedback.py -k lost_to_the_caller` fails for this reason.
- [ ] T002 [US1] Fix `wait-sequence` in `code/backend/src/caller_runtime/services/conversation.py` and implement steps 1 and 2 of the plan (FR-001 to FR-005); rerun `code/backend/tests/integration/test_voice_wait_feedback.py::test_an_answer_lost_to_the_caller_is_sent_again_once`
  Tests first: the voice model stays silent (sent twice, then not delivered in the shared history), a newer request comes in between (not sent again, not delivered), the answer is spoken normally (sent once, no event), and late words of the request itself (sent once). Each one checks the `test.delivery` events. Put them into `integration/test_answer_delivery.py`, so that the file of T001 stays the same between the failing and the passing run. Add the event to `observability.py` and `unit/test_observability.py`. Let the voice model in the existing tests speak after an answer, or expect the second attempt. Update "Spoken parts" in `docs/conversation-endpoints.md` and add the event to `docs/runbooks/monitoring.md`.
  Check: the T001 command passes, then `<pytest> tests/integration tests/unit tests/contract/test_voice_endpoint.py` and `<check>` pass.

## Phase 2: User Stories 2 and 4 - The answer ends the wait (Priority: P1, P2)

**Goal**: Nothing about waiting runs into the answer or follows it.

**Independent test**: Let an agent report progress and answer right after it.

- [X] T003 [US2] [US4] Hold the answer behind all earlier words, name it complete and make the quiet update an instruction in `code/backend/src/caller_runtime/services/conversation.py` and `services/speech_parts.py`, steps 3 to 5 and 7 of the plan (FR-006 to FR-008, FR-010)
  Tests first, in `integration/test_answer_delivery.py`: an answer after a progress report, after a remark followed by the report "completed", and while the voice model says words of its own, each sent only after the words have ended; the failure sentence and the question for an unclear request behind a remark, and sent again when nobody heard them. In `unit/test_speech_parts.py`: the fixed text stands before the first part only, a first part of the longest length stays within 500 bytes without losing a word, and the quiet update is an instruction. Check that the history and the records hold the answer without the fixed text. Update "Quiet update", "Progress" and "An answer right after a remark" in `docs/conversation-endpoints.md`.
  Check: `<pytest> tests/integration tests/unit tests/contract/test_voice_endpoint.py` and `<check>` pass.

## Phase 3: User Story 3 - Fewer remarks in the way (Priority: P2)

**Goal**: The caller doesn't hear twice that Allegro is working on it.

**Independent test**: Let the voice model say something after the request.

- [X] T004 [US3] Count the voice model's own words as the first remark in `code/backend/src/caller_runtime/services/wait_feedback.py`, step 6 of the plan (FR-009)
  Tests first, in `unit/test_wait_feedback.py`: words after the request, no words, and words after the first remark, which don't move the next one. In `integration/test_answer_delivery.py`: words just before the request, and old words from before the caller spoke. Update the table and "Progress counts" under "Waits" in `docs/conversation-endpoints.md`, and look at the numbers for the first remark in `docs/runbooks/monitoring.md`.
  Check: `<pytest> tests/unit tests/integration` and `<check>` pass.

## Phase 4: User Story 1 - The answer is not spoken twice (Priority: P1)

**Goal**: An answer whose first word comes late is not sent again.

**Independent test**: Let the voice model say its first word only after the limit.

- [ ] T005 [US1] Give the first word of an answer 4 seconds and count late words in `code/backend/src/caller_runtime/services/conversation.py`, step 1 of the plan (FR-001)
  Tests first, in `integration/test_answer_delivery.py`: the first word comes after 2.5 seconds with the real limit, and it comes after the limit but before the second attempt; both are sent once, with no event, recorded as delivered, and the later parts follow. The caller speaks, the voice model reacts, and the answer comes again. Shorten the new limit where a test needs a silent voice model. Update "An answer that nobody heard" and the diagram in `docs/conversation-endpoints.md`, and `test.delivery` in `docs/runbooks/monitoring.md`.
  Check: `<pytest> tests/integration tests/unit tests/contract/test_voice_endpoint.py tests/load/test_handover_capacity.py` and `<check>` pass.

## Dependencies and execution order

T001 to T005, one after the other: they share `services/conversation.py` and the
documentation. T001 and T002 are pushed together, so that the branch stays green. After T002
the most important case is fixed.
