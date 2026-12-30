# Tasks: Allegro says once at the start that it is an AI

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md) and
[contract](contracts/ai-introduction.md)

Run the commands from the repository root. In every task, write the tests first and see them
fail for the expected reason. Each task ends with
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` before the push.
Record observed results in the ledger, not here.

T003 to T006 change texts that many existing tests compare. Each of these tasks also updates the
other tests that its own change affects, in the same commit: only the expected greeting, first
answer or instructions may change there, and no check is removed or made weaker. Known places are
`test_conversation.py`, `test_handover_paths.py`, `test_handover_boundaries.py` and
`test_content_privacy.py` in `code/backend/tests/integration/`,
`code/backend/tests/load/test_record_capacity.py`, `code/backend/tests/unit/test_admission.py` and
`code/e2e/tests/test_live_journey.py`.

Their checks name the **affected backend tests**, which are:
`uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_ai_introduction.py tests/unit/test_conversation.py tests/unit/test_agent_composition.py tests/unit/test_admission.py tests/unit/test_configuration_cache.py tests/unit/test_handover_rules.py tests/unit/test_delegation_update.py tests/contract/test_text_endpoint.py tests/contract/test_voice_endpoint.py tests/contract/test_modality_defaults.py tests/integration/test_conversation.py tests/integration/test_handover_paths.py tests/integration/test_handover_boundaries.py tests/integration/test_content_privacy.py tests/integration/test_voice_delegation_context.py`.
The complete suite, with the load tests, runs in Project checks. If it fails after a push, that is
fixed before the next task is ticked.

## Phase 1: Setup

- [X] T001 Merge `origin/main` into the branch, and compare what #594 and #608 changed with the files in `specs/604-say-ai-once/plan.md`
  If one of them has merged, keep its version and add only the parts of this plan. If a decision of the plan no longer fits, stop and reopen the plan.
  Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` and `check` pass.

## Phase 2: Foundation

- [X] T002 Add the words, the word check and the two functions in `code/backend/src/caller_runtime/domain/ai_introduction.py` (FR-001 to FR-004, FR-007, FR-012)
  Test in the new `code/backend/tests/unit/test_ai_introduction.py`, in tables:
  - texts that say it and texts that don't, in the seven languages of the [research](research.md), with "I can explain AI products.", "Ich bin Ihr Assistent." and "We repair digital assistants." among those that don't, and own words in Czech and Swedish, such as "váš digitální asistent" and "din AI-assistent", among those that do (FR-002);
  - whole greetings in English, German and Czech: marked, unmarked and without the half sentence; with default words, own words, and own words that don't say it; a first sentence that is a question; "Welcome to St. Mary's clinic!"; a French text with a space before "!"; a text without an end mark. The result says it once and has no marks (FR-001, FR-003, FR-007, FR-008);
  - a first answer in pieces of 1, 3, 7 and 500 characters: the same result each time, at most 200 characters are held, a list or table starts in its own paragraph, and a mark that is never closed is removed (FR-004).

  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_ai_introduction.py` passes.

## Phase 3: User Story 1 - People know that they talk to an AI (P1)

**Goal**: Every conversation says it exactly once at the start.

**Independent test**: The voice and text conversations of T003 and T004.

- [X] T003 [US1] Say it in the greeting in `code/backend/src/caller_runtime/services/greeting.py` and `code/backend/src/caller_runtime/services/conversation.py` (FR-001, FR-002, FR-003, FR-012, SC-001, SC-002)
  Add the request for the half sentence to both greeting inputs, let another language apply only if the instructions ask for it, and complete the model's greeting and the fixed text greeting. In the same commit:
  - `code/backend/tests/contract/test_text_endpoint.py` and `code/backend/tests/contract/test_voice_endpoint.py`: with the default texts, an own prompt that doesn't mention it and one that does, in English, German and Czech, the text that a person or the voice gets says it exactly once, without marks, and one greeting makes one model request;
  - the existing greeting tests in `code/backend/tests/unit/test_conversation.py`, `code/backend/tests/integration/test_voice_delegation_context.py` and `code/backend/tests/load/test_greeting_capacity.py`: only the expected texts change;
  - `docs/conversation-endpoints.md`: the greeting and the fixed greeting in voice and text, with both sequence diagrams, and that simulated calls and Test Lab use the same endpoints and so the same rule;
  - `docs/configuration-guide.md`: a section with the rule, which words count, why it can't be switched off, and that it isn't legal advice (FR-011).

  Check: the affected backend tests and `uv run --project code/tools --locked python code/tools/scripts/ci.py e2e` pass.
- [X] T004 [US1] Say it in the first answer if there was no greeting in `code/backend/src/caller_runtime/services/conversation.py` and `code/backend/src/caller_runtime/api/voice.py` (FR-004, FR-005, SC-002)
  Keep whether it was said as the [data model](data-model.md) describes, and pass the first answer through the function of T002. In the same commit:
  - `code/backend/tests/contract/test_text_endpoint.py`: a conversation that starts with a question says it once, before the answer; the second answer, another agent and an answer in another language don't repeat it, and their instructions don't ask for it. Text before a tool call or a handover says it, and the text after it doesn't. The stored history has the text that the person saw, without marks;
  - `code/backend/tests/contract/test_voice_endpoint.py`: the same after a skipped greeting, a late one and a failed one; an interrupted greeting counts as said; if the transcript of the voice says it, the answer doesn't; a wait remark and a question back don't count;
  - `docs/conversation-endpoints.md`: the first answer without a greeting, also in both sequence diagrams.

  Check: the affected backend tests and `uv run --project code/tools --locked python code/tools/scripts/ci.py e2e` pass.

## Phase 4: User Story 2 - An honest answer (P1)

**Goal**: No editor's text can remove the rule for honest answers.

**Independent test**: The composed instructions of every agent and of the voice contain it.

- [X] T005 [US2] Add the fixed lines in `code/backend/src/caller_runtime/domain/configuration.py`, `code/backend/src/caller_runtime/composition.py`, the new `code/management/management_app/services/ai_introduction.py` and `code/management/management_app/services/default_prompts.py` (FR-005, FR-006, FR-010)
  `VOICE_INSTRUCTIONS` and the other default texts stay unchanged. In the same commit:
  - `code/backend/tests/unit/test_agent_composition.py`: the line follows the platform rules in voice and text, also with empty and with own platform rules, and with an own text that asks Allegro to pose as a person. The voice gets its line with own instructions, too. Texts at today's size limits still load, and the start instructions of the voice stay within 16 KiB;
  - `code/management/tests/unit/test_default_prompts.py` and `code/management/tests/unit/test_studio_prompt_stack.py`: the Studio view shows the line, and it doesn't count towards the size limit in `code/management/management_app/services/configuration_validation.py`;
  - `code/backend/tests/contract/test_modality_defaults.py`: the words, the check and the line for agents are the same in both applications;
  - `code/backend/tests/unit/test_configuration_cache.py`, `code/backend/tests/unit/test_handover_rules.py`, `code/backend/tests/unit/test_delegation_update.py` and `code/backend/tests/unit/test_conversation.py`: only the expected instructions change, by the new line;
  - `docs/configuration-guide.md`: the fixed line in the order of the instructions.

  Check: the affected backend tests, `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py tests/unit/test_studio_prompt_stack.py tests/unit/test_configuration_validation.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py e2e` pass.

## Phase 5: User Story 3 - The editor chooses the words (P2)

**Goal**: Own words in one place, which can't be used to switch it off.

**Independent test**: Publish own words, start a conversation, then restore the default.

- [ ] T006 [US3] Add the setting `conversationSettings.aiIntroduction` with schema `2.4.0` in both applications (FR-007, FR-008, FR-010, SC-003)
  Implement the field as defined in `data-model.md`, `conversationSettings.aiIntroduction`, and the errors of the contract, in `code/management/management_app/models/configuration.py`, `code/management/management_app/services/configuration_validation.py`, `code/management/management_app/services/configuration_publication.py`, `code/management/management_app/api/configuration.py`, `code/backend/src/caller_runtime/domain/configuration.py` and `code/backend/src/caller_runtime/domain/visibility.py`. Pass the own words to the functions of T002 and to the line for the voice. In the same commit:
  - `code/management/tests/contract/test_configuration_api.py`, `code/management/tests/contract/test_runtime_configuration.py` and `code/management/tests/unit/test_configuration_validation.py`: `2.4.0` only with the field; versions without it keep schema and hash; each refusal of the contract with its path; users with only the tester role don't get it;
  - `code/management/tests/unit/test_issue_wording.py`: the message names words that count, also for other languages;
  - `code/backend/tests/contract/test_text_endpoint.py` and `code/backend/tests/contract/test_voice_endpoint.py`: a conversation with published own words says exactly these, in the greeting and in a first answer;
  - `code/backend/tests/unit/test_configuration_cache.py`: a version with own words loads and uses them, one whose words don't say it loads and uses the default words, and older versions load as before;
  - `code/contracts/configuration.schema.json`, `code/contracts/README.md`, `docs/architecture.md`, `docs/configuration-guide.md` and `docs/runbooks/configuration.md`: the field, the version, and the order of deployment and of going back.

  Check: the affected backend tests, `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_configuration_api.py tests/contract/test_runtime_configuration.py tests/unit/test_configuration_validation.py tests/unit/test_issue_wording.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py e2e` pass.
- [ ] T007 [US3] Add the section *Introduction* in `code/management/management_app/state/settings.py`, `code/management/management_app/pages/channels.py` and `code/management/management_app/pages/settings.py` (FR-006, FR-008, FR-009, SC-003)
  In the same commit:
  - `code/management/tests/unit/test_settings_state.py`: empty text and the default words are saved as no own words, **Restore default** removes them, and drafts, versions and the review dialog name the change;
  - `code/management/tests/browser/test_channels_page.py`: the default words, *Default* and *Changed*, both fixed sentences, the refusal linked to the field, use by keyboard, the accessibility check, and no overflow at 320 px;
  - `code/management/tests/browser/test_settings_page.py`: the same field on the older page;
  - `docs/configuration-guide.md`: where an editor finds the words.

  Check: after `uv run --project code/tools --locked python code/tools/scripts/ci.py frontend`, `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_settings_state.py tests/browser/test_channels_page.py tests/browser/test_settings_page.py` passes.

## Phase 6: Completion

- [ ] T008 Follow `specs/604-say-ai-once/quickstart.md`, except its part about `int`, and confirm that `code/backend/src/caller_runtime/services/modality_defaults.py` and the default texts in `code/management/management_app/services/default_prompts.py` have no changed text
  The calls in `int` (SC-004) are a check of the maintainer after the merge and no task here. The description of the pull request names them.
  Check: every step gives the expected result, and Project checks is green for the pushed head.

## Dependencies and execution order

T001, T002, T003, T004, T005, T006, T007, T008. T003 and T004 need T002. T006 needs the check of
T005 in management, and T007 needs the setting of T006. User Stories 1 and 2 already work
with the default words, without User Story 3. T005 could run in parallel with T003, but one
session does the tasks in this order.
