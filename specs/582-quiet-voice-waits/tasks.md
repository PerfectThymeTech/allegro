# Tasks: In a voice call, waits sound natural and stay short

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Merge `main` before T001. The paths of the code are below
`code/backend/src/caller_runtime/`, those of the tests below `code/backend/tests/`, unless
they start with `code/` or `docs/`. `<pytest>` is
`uv run --directory code/backend --no-sync python -m pytest -q`, and `<check>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Story 1 - The caller hears only what is meant for them (Priority: P1)

**Goal**: The voice model gets no internal step, no team name and no question twice.

**Independent test**: Let an agent try to report progress in a voice call, and check every
text that the voice model gets.

- [ ] T001 [US1] Reproduce `quiet-handovers-fr-026-fr-027` with `code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model`; expected failure: the voice model gets the words of the report to say; fix task T002
  The test replaces `test_progress_is_spoken_with_the_delegation_and_sent_to_the_browser`, which expects the opposite. The scripted agent tries to report progress. Expect that its words reach neither the voice model nor the console.
  Check: `<pytest> tests/contract/test_voice_endpoint.py -k never_reaches_the_voice_model` fails for this reason.
- [ ] T002 [US1] Fix `quiet-handovers-fr-026-fr-027` in `code/backend/src/caller_runtime/services/conversation.py` and implement steps 1 to 3 of the plan (FR-001 to FR-003, FR-008, FR-009); rerun `code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model`
  Tests first. In `contract/test_modality_defaults.py`: the default voice rules don't ask for reports, the text rules are unchanged, and the line is added in voice only and only when one of the four texts asks for reports. In `unit/test_conversation.py`: a voice agent isn't offered `report_progress`, a text agent is, a question of an agent is sent once, and a failure gives the fixed sentence once. A composed text at 36 KiB still loads with the line on top, and a longer one doesn't. In `code/management/tests/unit/test_default_prompts.py`: equal default texts, and the line is in the layer with the platform rules. Then change `services/modality_defaults.py`, `domain/configuration.py`, `adapters/foundry_text.py` and `code/management/management_app/services/default_prompts.py`. Existing voice tests that report progress use a remark, a tool or an answer instead, or go away when they only test the removed branch; tests of text conversations keep what they expect. Update the text progress and "Progress" sections in `docs/conversation-endpoints.md`, the sentence and the arrow for progress in `docs/architecture.md`, the added line in "Prompt stack" and "Voice and text behavior" in `docs/configuration-guide.md`, and `test.progress` in `docs/runbooks/monitoring.md`.
  Check: the T001 command passes, then `<pytest> tests/unit tests/contract tests/integration`, `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py tests/unit/test_studio_prompt_stack.py tests/unit/test_test_console.py tests/contract/test_runtime_configuration.py` and `<check>` pass.

## Phase 2: User Story 2 - A long wait isn't silent (Priority: P1)

**Goal**: Remarks come soon at first and then at growing distances.

**Independent test**: Let answers take 3, 7, 15 and 28 seconds, with and without words of
the voice itself.

- [ ] T003 [US2] Give the remarks their new times in `code/backend/src/caller_runtime/services/wait_feedback.py`, steps 5 to 7 of the plan (FR-004 to FR-006, FR-010)
  Tests first. In `unit/test_wait_feedback.py`, one table with a simulated clock for the four answer times, without words of the voice, with words after the request, and with words between two remarks; also a remark that stays unspoken, a remark for another open request, and no cue twice in a row. In `integration/test_answer_delivery.py`: an answer that is ready before a planned remark is sent at once, and the remark never comes. In `integration/test_voice_wait_feedback.py` and `load/test_slot_release_capacity.py`: shorten the new times instead of the old one. In `code/tools/tests/test_probes.py`: the probe uses the new times. Then change `services/conversation.py` where it passes on remarks for other requests, and `code/tools/scripts/probes/wait_feedback_timing.py`. Update "Waits" with its table and diagram in `docs/conversation-endpoints.md`, the row in `docs/capacity.md`, and the normal values for `test.wait` in `docs/runbooks/monitoring.md`.
  Check: `<pytest> tests/unit tests/integration tests/load/test_slot_release_capacity.py`, `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_probes.py` and `<check>` pass.

## Phase 3: User Story 3 - Progress stays visible in text and in the console (Priority: P2)

**Goal**: A voice test shows which agent and which tool is working.

**Independent test**: Run a voice test in which an agent hands over and uses a tool, and
read the status lines.

- [ ] T004 [US3] Send the status lines of a voice test from `code/backend/src/caller_runtime/services/conversation.py`, step 4 of the plan (FR-007, FR-008, FR-010)
  Tests first, in `unit/test_conversation.py`: a line for the first agent, for the agent after a handover and for a tool; no line twice in a row, at most 6 per request, and at most 200 characters with long names. The lines aren't in the text for the voice model, the shared history or the logs, and they don't move a remark. A text conversation gets none. In `contract/test_voice_endpoint.py`: the message has the same fields as before. Update "Progress" in `docs/conversation-endpoints.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration` and `<check>` pass.

## Dependencies and execution order

T001 to T004, one after the other: they share `services/conversation.py` and the
documentation. T001 and T002 are pushed together, so that the branch stays green. After T002
callers no longer hear internal steps, which is the most important part.
