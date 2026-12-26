# Tasks: Console v2 · Turn timing telemetry

**Inputs:** [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [contract](contracts/turn-timing.md) and
[quickstart](quickstart.md). Resolve analysis and get human approval before
T001. All paths are relative to the repository root.

Each task is one pushed commit. Write its tests first, see them fail for the
intended reason, then implement. Record observed results with `gates.py log`,
never in this file. Unless a task says otherwise, the check command comes from
`quickstart.md` and must pass without changed expectations in existing tests.

## Phase 1: Foundation

**Goal:** A tested collector and log event that nothing uses yet.

- [X] T001 Add the collector in `code/backend/src/caller_runtime/services/turn_timing.py` and allow `test.turn` in `code/backend/src/caller_runtime/observability.py`, with tests in `code/backend/tests/unit/test_turn_timing.py` and `code/backend/tests/unit/test_observability.py`. Cover exact sums, the size limit with 128-character ids and 8 agent runs, interruption, the timeline start and late words of research R5 and R7, and a wait that would be negative (FR-001, FR-006–FR-008, FR-011, FR-014, FR-015; fields in data-model.md: `Turn.mode`, `Turn.delegated`, `Turn.interrupted`, `Turn.estimated`, `Turn.started`, `Turn.accepted`, `Turn.handed_over`, `Turn.ended`, `Turn.runs`, `Turn.tools`).
  Check: `uv run --directory code/backend --locked pytest tests/unit/test_turn_timing.py tests/unit/test_observability.py -q` passes, and `test.turn` refuses any field outside the contract.
- [X] T002 Accept the optional boolean `turnTiming` in `code/backend/src/caller_runtime/api/connection.py`, with tests in `code/backend/tests/unit/test_connection_contract.py` (FR-012, FR-013; contract "Asking").
  Check: `uv run --directory code/backend --locked pytest tests/unit/test_connection_contract.py -q` passes; other keys and values that aren't booleans are still refused with `settings_not_supported`.

## Phase 2: US1 — See where the time of a text turn went (P1, MVP)

**Independent test:** A text turn with a handover and a tool call gives one event with the known delays; without asking, the messages are the same as today.

- [X] T003 [US1] Record and send text turns in `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/text_conversation.py` and `code/backend/src/caller_runtime/api/text.py`, with tests in `code/backend/tests/integration/test_turn_timing.py` and `code/backend/tests/contract/test_text_endpoint.py`. Cover a handover with a tool call, a failed turn, a lost client, a greeting without an entry, and a client that didn't ask. Until T008, `handovers` is empty and the values in `limits` are 0 (FR-001–FR-003, FR-010, FR-012, FR-014, SC-001).
  Check: `uv run --directory code/backend --locked pytest tests/integration/test_turn_timing.py tests/contract/test_text_endpoint.py -q` passes; phases are within 50 ms of the set delays.
- [X] T004 [US1] Let the console ask and check the event for text tests: `code/management/management_app/adapters/backend_connection.py`, `code/management/management_app/adapters/text_relay.py`, `code/management/management_app/adapters/test_session_client.py`, `code/management/management_app/models/test_session.py`, `code/management/management_app/observability.py` and `code/management/management_app/composition.py`. Add tests in `code/management/tests/unit/test_turn_timing.py`, `code/management/tests/unit/test_backend_connection.py` and `code/management/tests/integration/test_live_composition.py`. Cover an invalid event that is dropped and logged without values, and no request for timing with the shell absent, `legacy` or switched back (FR-010, FR-011, FR-013, SC-006; contract "Console").
  Check: `uv run --directory code/management --locked pytest tests/unit/test_turn_timing.py tests/unit/test_backend_connection.py tests/integration/test_live_composition.py -q` passes.

## Phase 3: US2 — See how long a caller waited (P1)

**Independent test:** Simulated voice turns with known delays give the right phases when delegated, undelegated, interrupted and with an unknown end of sentence.

- [X] T005 [US2] Record and send delegated voice turns in `code/backend/src/caller_runtime/api/voice.py` and `code/backend/src/caller_runtime/services/conversation.py`, with tests in `code/backend/tests/integration/test_turn_timing.py` and `code/backend/tests/contract/test_voice_endpoint.py`. Cover a wait remark before the answer, words that arrive after the delegation, a transcript that the runtime doesn't accept, an interruption, a new delegation before the answer, an unknown end of sentence, an end of sentence after the delegation, a clarification request, a failed turn and a client that didn't ask. `handovers` and `limits` follow in T008 (FR-004, FR-006–FR-008, FR-012, FR-014, SC-001, SC-002).
  Check: `uv run --directory code/backend --locked pytest tests/integration/test_turn_timing.py tests/contract/test_voice_endpoint.py -q` passes; the three main phases add up to `totalMs`.
- [X] T006 [US2] Record and send undelegated voice turns in `code/backend/src/caller_runtime/api/voice.py`, with tests in `code/backend/tests/integration/test_turn_timing.py`. Cover the caller speaking again, late words of the same sentence, the goodbye, a stopped test, an end of sentence after the answer audio, a remark before a delegation, a lost client after the answer, and a greeting and goodbye without an entry (FR-001, FR-002, FR-005, FR-007, FR-008).
  Check: `uv run --directory code/backend --locked pytest tests/integration/test_turn_timing.py tests/integration/test_voice_session_end.py tests/integration/test_voice_wait_feedback.py -q` passes; the event comes before the next `transcript.delta` or `ended`.
- [X] T007 [US2] Pass the event on in voice tests: `code/management/management_app/adapters/test_session_client.py` and `code/management/management_app/components/live_audio_js.py`, with tests in `code/management/tests/unit/test_test_console.py`, `code/management/tests/unit/test_turn_timing.py` and `code/management/tests/browser/test_test_lab.py`. Cover an invalid event followed by a valid message, no request for timing outside v2, and a browser that keeps the conversation running after the event (FR-010, FR-013, SC-006; contract "Console").
  Check: `uv run --directory code/management --locked pytest tests/unit/test_test_console.py tests/unit/test_turn_timing.py tests/browser/test_test_lab.py -q` passes.

## Phase 4: US3 — Notice a turn that is close to failing (P2)

**Independent test:** A turn with one applied and one refused handover shows both results and the configured limits.

- [X] T008 [US3] Record handovers, steps and allowed time in `code/backend/src/caller_runtime/services/conversation.py`, and name the step limit `MAX_WORK_STEPS` in `code/backend/src/caller_runtime/services/delegation.py`, with tests in `code/backend/tests/integration/test_turn_timing.py`. Cover a refused handover in both kinds of turn, a changed voice time limit, and an undelegated turn with used values of 0 (FR-009; data-model.md: `Turn.handovers`, `Turn.steps`, `Turn.allowed`).
  Check: `uv run --directory code/backend --locked pytest tests/integration/test_turn_timing.py tests/integration/test_handover_paths.py tests/unit/test_conversation.py -q` passes; the step limit is still 8.

## Phase 5: Proof and documentation

**Goal:** Privacy, cost and inactivity are proven, and the documents match the code.

- [X] T009 [P] Plant words in caller speech, prompts, tool arguments, tool results and answers of text and voice turns in `code/backend/tests/integration/test_content_privacy.py`, and find none of them in a timing event or log entry (FR-010, SC-004).
  Check: `uv run --directory code/backend --locked pytest tests/integration/test_content_privacy.py -q` passes.
- [X] T010 [P] Measure the added work per turn and per frame in `code/backend/tests/load/test_record_capacity.py`, reusing its helpers as described in research R8 (FR-015, SC-003).
  Check: `uv run --directory code/backend --locked pytest tests/load/test_record_capacity.py -k turn_timing -s` reports at most 3 ms per turn and 0.1 ms per frame at p95.
- [X] T011 [P] Document the feature in `docs/conversation-endpoints.md` (new section "Turn timing" with one sequence diagram for each kind of turn, interrupted and estimated turns, the deployment order, and that an undelegated turn before the first delegation can show too short a wait), `docs/runbooks/monitoring.md` (`test.turn`, `test.turn_timing.dropped`) and `docs/architecture.md` (the outdated ten-second budget) (FR-016).
  Check: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes.
- [X] T012 Run the inactivity checks and full checks of `specs/125-turn-timing-telemetry/quickstart.md` and log the results with `gates.py log` in `specs/125-turn-timing-telemetry/gates.md` (SC-005, SC-006).
  Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `uv run --project code/tools --locked python code/tools/scripts/ci.py test` pass, and no file in `code/infra/environments/` selects `management_shell = "v2"`.
