# Tasks: Status lines in text never make an answer later

**Input**: [spec](spec.md), [plan](plan.md), [data](data-model.md) and [contract](contracts/tool-status.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
In a new environment run `<ci> prepare` and `<ci> frontend` once, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. `<backend>` is
`uv run --directory code/backend --no-sync python -m pytest -q`, and `<management>` is
`uv run --directory code/management --no-sync python -m pytest -q`.
In every task, the existing voice tests pass unchanged (FR-013, SC-006). Unless a task names another reason,
an existing test changes only where it uses or expects `report_progress` in text.

## Phase 1: User Story 1 - Get the answer without waiting for status lines (Priority: P1)

**Goal**: The model gets only the requests for handovers and for the answer.

**Independent test**: Count the requests to the model in turns with zero, one and two handovers.

- [ ] T001 [US1] Reproduce `FR-026` (`specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027`) with `code/backend/tests/unit/test_conversation.py::test_a_text_turn_asks_the_model_only_for_handovers_and_the_answer`; expected failure: a turn with one handover makes 4 requests to the model instead of 2; fix task T002
  The stand-in for the model (`controls["route"]`) behaves like the model in the issue: an agent that has `report_progress` first writes a status line with it, and then hands over or answers. The turns start at Routing, because Welcome passes the first message on without a request. One table: no handover, one and two handovers make 1, 2 and 3 requests. No status entry is in the history and no `progress` message is sent (FR-002, SC-001).
  Check: `<backend> tests/unit/test_conversation.py -k only_for_handovers_and_the_answer` fails for this reason.
- [ ] T002 [US1] Fix `FR-026` (`specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027`) in `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/modality_defaults.py`, `code/backend/src/caller_runtime/domain/configuration.py` and `code/management/management_app/services/default_prompts.py`, step 1 of the plan and the added sentence of step 2 (FR-001, FR-002, FR-004); rerun `code/backend/tests/unit/test_conversation.py::test_a_text_turn_asks_the_model_only_for_handovers_and_the_answer`
  Don't change the test of T001. Tests first: an agent that calls the missing tool in text loses only that message, with `progress_unavailable`, and the next message works; each of the four stored texts brings the sentence for text once, and voice keeps its own (`code/backend/tests/contract/test_modality_defaults.py`, which also compares the sentence in both applications); versions with texts at the size limit that ask for reports load in the runtime (`code/backend/tests/unit/test_configuration_cache.py`) and can still be published, in text and unchanged in voice (`code/management/tests/unit/test_default_prompts.py`). Remove the tests of the tool itself. Tests that used it only as an example of a tool call use another one. Old status entries keep their tests for reading and condensing.
  Update what this makes wrong in `docs/conversation-endpoints.md` (both sequence diagrams, progress in text, Progress in voice, limits), `docs/architecture.md`, `docs/configuration-guide.md`, `docs/security.md` and `docs/runbooks/monitoring.md` (`progress_unavailable` also in text, no `test.progress` rows of agents).
  Check: `<backend> tests/unit/test_conversation.py tests/unit/test_agent_composition.py tests/unit/test_configuration_cache.py tests/contract/test_modality_defaults.py tests/contract/test_text_endpoint.py tests/integration/test_handover_boundaries.py tests/integration/test_record_privacy.py tests/integration/test_content_privacy.py`, `<management> tests/unit/test_default_prompts.py tests/unit/test_studio_prompt_stack.py` and `<ci> check` pass.
- [ ] T003 [US1] Replace the section about progress reports in the default text rules in `code/backend/src/caller_runtime/services/modality_defaults.py` and `code/management/management_app/services/default_prompts.py`, step 2 of the plan (FR-003, SC-005)
  Tests first, in `code/backend/tests/contract/test_modality_defaults.py` and `code/management/tests/unit/test_default_prompts.py`: the default rules of both applications are equal and don't mention the tool. They ask the agent to say in its answer what it needs, to end with that question, and to say what failed. Keep the old section as a fixture `code/backend/tests/fixtures/shipped_text_rules/2026-12-31.txt` and test a version that stores it: it loads, gets the added sentence in text, and answers in text and voice. A new version with the default rules gets no added sentence. Update the default rules in `docs/configuration-guide.md` and `docs/architecture.md`.
  Check: `<backend> tests/contract/test_modality_defaults.py tests/unit/test_agent_composition.py tests/unit/test_handover_rules.py tests/unit/test_conversation.py`, `<management> tests/unit/test_default_prompts.py tests/unit/test_studio_prompt_stack.py tests/unit/test_test_console.py` and `<ci> check` pass.

## Phase 2: User Stories 2 and 3 - See what is going on, also with a screen reader or without motion (Priority: P2, P3)

**Goal**: The cue follows the turn from Send to the first words of the answer.

**Independent test**: Ask one question that needs a handover and a slow tool, and watch the cue.

- [ ] T004 [US2] Add the setting `toolStatus` and send `tool.status` in `code/backend/src/caller_runtime/api/connection.py`, `code/backend/src/caller_runtime/api/text.py`, `code/backend/src/caller_runtime/services/text_conversation.py` and `code/backend/src/caller_runtime/services/conversation.py`, step 3 of the plan and the contract (FR-001, FR-008, FR-012)
  Tests first, in the new `code/backend/tests/integration/test_tool_status.py`, through the text endpoint: a slow tool sends `started` while it runs and `ended` when it is done; a tool that fails sends `ended` before the error; two tools one after the other; a tool after a handover comes after `agent.changed`; a client that goes away during a tool gets no error of its own; nothing without the setting, and the answer is the same. Each event has exactly the two fields and the `toolId` of `turn.timing`, isn't logged and isn't stored. If the event can't be sent after a failed tool, the failure of the tool counts. A voice call with the setting sends no such event. In `code/backend/tests/unit/test_connection_contract.py`: the setting, its default and wrong types. Update "Settings", the events of the text stream and the order of deployment in `docs/conversation-endpoints.md`, with the advice for clients with callers (FR-007, FR-014), and add the test file to `docs/testing.md`.
  Check: `<backend> tests/integration/test_tool_status.py tests/integration/test_turn_timing.py tests/unit/test_connection_contract.py tests/contract/test_text_endpoint.py tests/contract/test_voice_endpoint.py` and `<ci> check` pass.
- [ ] T005 [US2] [US3] Show the cue with `code/management/management_app/components/lab_cue_js.py` (new), `code/management/management_app/components/lab_audio_js.py`, `code/management/management_app/components/live_audio_js.py` and `code/management/management_app/pages/test_lab.py`, step 5 and *Page* of the plan with the values of *Cue* in `data-model.md` (FR-005 to FR-011)
  Tests first, in the new `code/management/tests/browser/test_lab_text_cue.py`, with the page's own code, a stopped clock and a stand-in for the connection:
  - `test_the_cue_follows_a_text_turn` is one journey: the dots right after Send while the test still starts, the greeting, "Welcome → Orders" before the first words, no seconds at 3.0 s and then "3 s", a slow tool until it ends, the handover again, the first words (no cue), a tool after words (the cue is back), the complete answer, and a message whose tool fails. "Checking" is announced once for each message, also after a greeting, and never a name or number. At the end no row of a cue is left (SC-002, SC-003).
  - `test_the_cue_in_other_cases` is one table: two messages in a row with the seconds of the second one from the end of the first answer, two handovers, the same agent again, a tool that ends while another runs, an unknown state (the test ends), names that load later, someone who isn't an editor ("Agent", "Tool"), a failed start, and Stop, an end by the service and leaving the page (no cue and no timer is left, and nothing is in the browser's storage or console).
  - `test_the_cue_is_calm_and_readable` runs on the real page: light, dark and 320 px with long names (one line, the seconds visible, Axe finds nothing), the dots move for three rounds at most, and nothing moves with reduced motion. The conversation keeps following its end and keeps its place when someone has scrolled up.
  The existing tests that count the rows of the conversation keep their numbers.
  Describe the cue with the state diagram of the plan next to *Voice status* in `docs/management-frontend.md`, explain it to testers under **Text** in `docs/configuration-guide.md`, and add the test file to `docs/testing.md`. The page knows the event from now on, but nobody sends it before T006.
  Check: `<management> tests/browser/test_lab_text_cue.py tests/browser/test_lab_voice_status.py tests/browser/test_test_lab.py tests/browser/test_test_lab_replay.py tests/browser/test_test_page.py tests/browser/test_test_console_formatting.py` and `<ci> check` pass.
- [ ] T006 [US2] Ask for the event, check it and pass it on in `code/management/management_app/adapters/text_relay.py` and `code/management/management_app/adapters/backend_connection.py`, step 4 of the plan (FR-008, FR-012)
  Tests first, in the new `code/management/tests/unit/test_tool_status.py`: both values reach the browser unchanged; a wrong value or ID, a field too many and an event that nobody asked for end the test; `progress` of an older runtime is still accepted. In `code/management/tests/unit/test_backend_connection.py`: exactly the three keys are allowed. In `code/management/tests/integration/test_live_composition.py`: Test Lab asks in text, and voice, the previous test page, Quality and simulated callers don't. Then through both applications, in `code/e2e/tests/test_live_journey.py`: a text test with an agent that has a tool (with a stand-in for the tool) gets `started` and `ended`, each once and with exactly the fields of the contract. It fails if the console doesn't ask or the runtime doesn't send. Add the setting and "runtime first, then console" to the paragraph about `turnTiming` in `docs/management-frontend.md`, and the end-to-end test to `docs/testing.md`.
  Check: `<management> tests/unit/test_tool_status.py tests/unit/test_turn_timing.py tests/unit/test_backend_connection.py tests/integration/test_live_composition.py tests/browser/test_test_page.py`, `<ci> e2e` and `<ci> check` pass.

## Dependencies and execution order

T001 to T006, one after the other. T001 and T002 are pushed together, so that the branch stays green.
After T002, the old default rules still ask for the tool, and the added sentence turns that off until T003.
T004 comes before T006: the console may ask only for what the runtime knows. T005 comes before T006: the
page must know the event before the console passes it on. After T005 the cue is complete except for tools.

The repeat of the two conversations in `int` (SC-004) is no task: people do it after the merge and the
deployment, as described under *Rollout and recovery* in the plan.
