# Tasks: A short summary after each conversation

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md) and
[contract](contracts/conversation-summary.md)

Run the commands from the repository root; `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`, `<backend>` is
`uv run --directory code/backend --no-sync python -m pytest -q`, `<console>` the same with
`code/management`, and `<docs>` is
`uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`. Every task writes the
named tests first and sees them fail for the named reason, changes the documents in the same commit,
and ends with `<ci> check` and, after a change of documents, `<docs>`. Browser tests need `<ci> frontend`
once. After each task, count the new lines of product code as in the plan, *Size*. Above 700, stop and ask. All names, numbers and addresses in tests are made up. Record observed results in the ledger, not here.

## Phase 1: Foundation

**Goal**: A summary can be checked, stored and read, and has a place under the limits. Nothing asks for one yet.

- [X] T001 Describe and check a summary (FR-002, FR-004, FR-005, FR-013) in the new `code/backend/src/caller_runtime/domain/summary.py`
  Fields: data-model.md `Summary.reason`, `Summary.result`, `Summary.nextStep`, `Summary.openQuestion` and `Summary.mood`. The file has the instructions, the strict answer format, the input made from the conversation and the check in the order of the plan, *Runtime* 6.
  First write `code/backend/tests/unit/test_summary.py` as tables: every kind of secret of FR-005, e-mail address, link and domain drop everything; digits with and without separators, in other scripts and in "12b"; only digits; five and six words; both lengths and one character more; two lines; a wrong mood and a wrong form; a control character and an invisible one, also inside an e-mail address, which drop everything; markup that stays as text. An error has no cause, and neither an error nor the printed form of a summary has the text. The input has only what the person and Allegro said, the beginning and the end of a long conversation, a part of a single message that is too long, and is missing without a word of the person. Expected failure: the module doesn't exist.
  Check: `<backend> tests/unit/test_summary.py` passes.
- [X] T002 Store a summary with its record (FR-001, FR-010) in `code/backend/src/caller_runtime/domain/records.py` and `adapters/record_repository.py`
  Field: data-model.md `Record.summary`, with *Integrity* and *Transition* there. No read returns it yet.
  First extend `code/backend/tests/unit/test_record_model.py` with a record with and without a summary, going on with a conversation, and a record that would be too large; and `code/backend/tests/unit/test_record_repository.py` with a goodbye record that accepts a new summary once, but no other change and no identical copy, an unchanged expiry, and a write on an old version. Add to `code/backend/tests/contract/test_record_reads.py` that list, details and numbers have no summary. Expected failure: the record refuses the field.
  Documents: the field and the oldest version to go back to in `docs/runbooks/conversation-records.md`, *Roll back or restore*.
  Check: `<backend> tests/unit/test_record_model.py tests/unit/test_record_repository.py tests/unit/test_record_lifecycle.py tests/contract/test_record_reads.py` passes.
- [X] T003 Send a summary only on request (FR-007) in `code/backend/src/caller_runtime/services/record_queries.py`, `api/records.py` and `code/contracts/conversation-records.openapi.json`
  As in the contract, *Runtime to console*. The reads are told whether the setting is on; until T005 it is off. The published contract is a copy of [version 1.4.0](contracts/conversation-records.openapi.json), and `SOURCE` in the contract test points to it.
  First extend `code/backend/tests/contract/test_record_reads.py` with each row of that table, also with the setting on and off for a record that has a summary, and `code/backend/tests/contract/test_record_schema.py` with the new field. Expected failure: the answer has no summary.
  Documents: `docs/conversation-endpoints.md`, *Conversation record reads* and *Record fields and compatibility*; `code/contracts/README.md`.
  Check: `<backend> tests/contract/test_record_reads.py tests/contract/test_record_schema.py tests/contract/test_record_aggregates.py` and `<console> tests/contract/test_record_client.py` pass.
- [X] T004 Give a summary only a free place (FR-003, FR-009) in `code/backend/src/caller_runtime/services/judging.py` and `adapters/foundry_judge.py`
  As in the plan, *Runtime* 4 and 5. The adapter also returns the tokens of an answer. The answer of a judge stays as it is.
  First extend `code/backend/tests/unit/test_judging.py`: one free place; both taken until the deadline; a place for which no conversation could start; two summaries at once; a judge and a simulated caller while a summary runs, who get the other place or, if it is taken, the same refusal as today, and a place after the summary; a running summary that isn't stopped; a judge right after the deadline of a summary, who gets the place; "too many requests" without a second request; and the request with the fast model, the strict format and `store` off. Expected failure: there is no way to ask for a summary.
  Documents: how summaries share the places of the judges in `docs/conversation-endpoints.md`, *Judge a test conversation*.
  Check: `<backend> tests/unit/test_judging.py tests/contract/test_judge_endpoint.py` passes, with the existing cases unchanged.
- [X] T005 Add the setting, off everywhere (FR-011) in `code/backend/src/caller_runtime/settings.py`, `composition.py` and `live.py`, `code/infra/terraform/app_environment/container_apps.tf` and `variables.tf`, and `code/tools/scripts/check_environment.py`
  As in the data model, *Setting*. The reads of T003 get it here. No file in `code/infra/environments/` changes.
  First extend `code/backend/tests/unit/test_settings.py` and `test_live_settings.py` with a missing, an invalid and a true value with and without records; `code/backend/tests/contract/test_record_reads.py` with the composed application, which sends a stored summary only while the setting is on; `code/tools/tests/test_application_settings_contract.py` with the name in all places and with no environment that switches it on; `code/tools/tests/test_check_environment.py`; and `code/infra/terraform/app_environment/tests/records.tftest.hcl` with off by default, on, and on without records. Expected failure: the setting is unknown.
  Documents: the setting in `docs/runbooks/conversation-records.md`, *The two values*, *Switch on* and *Switch off*, which also hides the stored summaries, and that it is off in `int` in `docs/environments.md`.
  Check: `<backend> tests/unit/test_settings.py tests/unit/test_live_settings.py tests/contract/test_record_reads.py` and `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_application_settings_contract.py code/tools/tests/test_check_environment.py` pass, and `uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check` (a job of `Project checks`) passes.

## Phase 2: User Story 1 - Understand a conversation in ten seconds (P1)

**Goal**: Every conversation with content gets a summary, and its details show it.

**Independent test**: End one text and one voice conversation with a stand-in for the model and read both details.

- [X] T006 [US1] Write the summary of a text conversation after its end (FR-001, FR-003, FR-008, FR-009, FR-011, FR-012) in the new `code/backend/src/caller_runtime/services/conversation_summary.py`, and in `services/record_writer.py`, `services/text_conversation.py`, `composition.py` and `observability.py`
  As in the plan, *Runtime* 1 to 3, 7 and 8. Log entry: data-model.md, *Log entry*. It is the only place that logs a summary.
  First write `code/backend/tests/unit/test_conversation_summary.py` with a clock that the test moves: a goodbye; an end after the waiting time; two notices of one end and one request; a conversation that goes on before, during and after the summary; a record that arrives late, never arrives or is changed in between, which means no summary and no second write; no word of the person; an unusable answer and a model that fails or hangs; the 257th waiting summary; a shutdown; and the setting off with no request and no write. Every case compares the rest of the record with the same case without a summary. Extend `code/backend/tests/unit/test_record_telemetry.py` with the log entry: a correlation id and a trace that no other entry of the conversation has, and a `failed` that doesn't count as a failure of `record_store`. For a success and each failure, search all log entries, also those of Python and its libraries, spans and metrics for the words of the conversation and of the answer. Expected failure: no record gets a summary.
  Documents: the diagram of the plan under *Conversation records* in `docs/architecture.md`; what is stored, sent to the model and kept, also by its abuse monitoring, who can read it, that a summary lives longer than the text of its conversation, and the limits of the check in `docs/security.md`, *Conversation records and model last calls*; the log entry in `docs/runbooks/monitoring.md`, *Diagnostic Events*; "No summary" in `docs/runbooks/conversation-records.md`, *Diagnose and recover*.
  Check: `<backend> tests/unit/test_conversation_summary.py tests/unit/test_record_telemetry.py tests/unit/test_record_writer.py tests/contract/test_text_endpoint.py` passes.
- [X] T007 [US1] Write the summary of a voice call, a simulated call and a run (FR-001, FR-006) in `code/backend/src/caller_runtime/services/conversation.py` and `api/voice.py`
  As in the plan, *Runtime* 2: the words are handed over before they are forgotten, and only if the setting is on.
  First extend `code/backend/tests/contract/test_voice_endpoint.py` and `test_caller_voice_endpoint.py`: a goodbye, a caller who hangs up, a lost connection, a failure, and a call with only the greeting of Allegro. After a stored and after a failed summary, no store and no log has a word of the call, and nothing in memory still holds the words after 30 seconds. With the setting off, nothing is handed over. Expected failure: a voice call gets no summary.
  Documents: voice words in `docs/security.md`, *Conversation records and model last calls*.
  Check: `<backend> tests/contract/test_voice_endpoint.py tests/contract/test_caller_voice_endpoint.py tests/unit/test_conversation_summary.py` passes.
- [X] T008 [US1] Show the card "Summary" in the details (FR-007, FR-008) in `code/management/management_app/adapters/record_client.py`, `state/conversations.py`, `state/conversation_timeline.py`, `components/conversation_panel.py` and `pages/conversations.py`, and the texts in `pages/test_console.py`, `components/lab_replay.py` and `state/test_session.py`
  As in the plan, *Console* and *Page*, with the note that a model wrote the summary. The code uses the result of both checks of the role, which return no for a tester instead of refusing. Fields: data-model.md `Summary.nextStep`, `Summary.openQuestion` and `Summary.mood`. The sentence "Events, timings and outcomes only" changes here for editors, and the three texts of the Test Lab name the summary.
  First extend `code/management/tests/contract/test_record_client.py` with a request with and without summaries; `code/management/tests/unit/test_conversation_timeline.py` with the lines for two, four and five values and each mood; `code/management/tests/unit/test_conversations_state.py` with an editor, a tester for whom the server doesn't ask, and an editor who loses the role while reading; and `code/management/tests/browser/test_conversations.py` with a whole summary and its note, "No summary" without the note, markup as plain text, the reading order, 320 px, and a tester without the card and with the sentence of today; and `code/management/tests/unit/test_test_console.py` and `code/management/tests/browser/test_test_lab.py` with the new texts. Expected failure: the details have no card.
  Documents: `docs/management-frontend.md`, *Conversations*; the notice about text tests in `docs/development-setup.md`.
  Check: `<console> tests/contract/test_record_client.py tests/unit/test_conversation_timeline.py tests/unit/test_conversations_state.py tests/unit/test_test_console.py tests/unit/test_frame_components.py tests/browser/test_conversations.py tests/browser/test_test_lab.py tests/browser/test_wcag.py` passes.

## Phase 3: User Story 2 - See why people got in touch (P1)

**Goal**: An editor reads the reasons down the list.

**Independent test**: Open a list with and without summaries, as an editor and as a tester.

- [X] T009 [US2] Show the column "Reason" in the list (FR-007, FR-008) in `code/management/management_app/state/conversations.py` and `pages/conversations.py`
  Field: data-model.md `Summary.reason`. A tester keeps the table of today.
  First extend `code/management/tests/unit/test_conversations_state.py` with rows with and without a summary for an editor and a tester, and an editor who loses the role while the list is read, and `code/management/tests/browser/test_conversations.py` with the column after "Started", "No summary", 320 px and a tester without the column. Expected failure: the column doesn't exist.
  Documents: `docs/management-frontend.md`, *Conversations*.
  Check: `<console> tests/unit/test_conversations_state.py tests/browser/test_conversations.py tests/browser/test_wcag.py` passes.

## Phase 4: User Story 3 - As little personal data as possible (P1)

**Goal**: The export has the checked summary, and no dropped text gets out.

**Independent test**: Export conversations whose answers had each forbidden kind of text, and search the file.

- [X] T010 [US3] Put the summary into the exported file (FR-010) in `code/management/management_app/state/conversation_export.py`
  First extend `code/management/tests/unit/test_conversation_export.py` with a conversation with and without a summary, a tester who gets no file, and an unchanged audit record; and `code/management/tests/unit/test_conversation_insights.py` with a read that doesn't ask for summaries. Expected failure: the file has no summary.
  Documents: the row about the exported file in `docs/security.md`, which says today that the file never has what was said, and `docs/management-frontend.md`, *Conversations*.
  Check: `<console> tests/unit/test_conversation_export.py tests/unit/test_conversation_insights.py` passes.

## Phase 5: User Story 4 - Conversations come first (P1)

**Goal**: Proof that callers notice nothing.

**Independent test**: The same conversations with a summary that hangs, one that fails, and the setting off.

- [X] T011 [US4] Prove that conversations never wait for a summary (FR-009, FR-011) in the new `code/backend/tests/integration/test_summary_load.py`
  Run voice and text conversations through the composed application while the request for a summary hangs, fails or is refused, and with the setting off. Starts, answers, endings and records are the same in all four cases, and no start is refused. These tests pass at once, because T004 and T006 build the behavior. To see that they can fail, let a summary wait in the queue of the judges for one local run, without a commit. A real failure is fixed in this task, in `code/backend/src/caller_runtime/services/judging.py` or `conversation_summary.py`.
  Check: `<backend> tests/integration/test_summary_load.py` passes.

## Phase 6: Finish

- [X] T012 Check the whole feature against its limits and hand over the second privacy review (FR-014) in `docs/` and `code/contracts/README.md`
  Search the documents and the texts of the console for sentences that still say that records never hold content or that only the owner sees a text test, and correct them. Count the new lines of product code for each file as in the plan, *Size*, and log both numbers with `gates.py log`. Above 700, stop and ask before converge. In the pull request, hand the second privacy review over to #297 with its points from the plan, *Rollout* and *Privacy review*: the code, backups, log retention and access in `int`, and the count of summaries with a name among about 20 made-up conversations, which decides what has to be better before real callers. Name the abuse monitoring as a point of #297 that is due before real callers. Add screenshots of the list and the details with made-up data to the pull request.
  Check: `<docs>` passes, the search finds no such sentence, and the pull request names each point of the second review.

## Dependencies

T001, then T002, then T003. T004 needs T001; T005 stands alone. T006 needs T001 to T005, T007 needs T006.
T008 needs T003; T009 and T010 need T008. T011 needs T007. T012 is last. No task is marked `[P]`,
because one agent does them in this order, and most share a file with the task before.

## Strategy

The smallest useful part is Phase 1 and Phase 2. Every push leaves the setting off, so nothing changes
for anybody until the separate pull request switches `int` on. If the limit of 700 lines gets close, stop
and ask; what could still be left out is in the plan, [Size](plan.md#size).

## Phase 7: Convergence

- [ ] T013 Prove in `code/backend/tests/unit/test_judging.py` that a summary doesn't join the queue of the judges when a judge takes the last place while the free slots are read; it asks the model only after a place is free again. Break the second look at the places once in a local run to see the test fail. Check: `<backend> tests/unit/test_judging.py` passes per FR-009 (partial)
- [ ] T014 Prove in `code/backend/tests/unit/test_conversation_summary.py` that the 30 seconds start only when the waiting time of a text conversation is over, and that the guessed end after a restart gets no summary but the real end does. Break each statement once in a local run to see its test fail. Check: `<backend> tests/unit/test_conversation_summary.py` passes per FR-001 (partial)
- [ ] T015 Prove in `code/management/tests/unit/test_conversations_state.py` that the column **Reason** goes away when a person loses the editor role before a later page of the list is read. Break the statement once in a local run to see the test fail. Check: `<console> tests/unit/test_conversations_state.py` passes per FR-007 (partial)
