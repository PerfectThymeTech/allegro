# Tasks: Switch between voice and text in one conversation

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md), [contract](contracts/switch.md),
[record schema](contracts/conversation-records.openapi.json), [research](research.md) and
[quickstart](quickstart.md)

Run the commands from the repository root. Observed results go to the ledger, never into this file.

`<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`. In a new environment,
run `<ci> prepare` once, and `<ci> frontend` once before browser tests. These checks apply to every task,
before its push:

- `<ci> check` passes. After a change in `docs/`,
  `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes too.
- `git diff --numstat origin/main...HEAD -- code/backend/src code/management/management_app` shows at
  most 500 new lines in total. Above that, the work stops and the maintainer is asked.
- Existing tests of voice and text stay as they are. Only the tests that a task names are changed.

## Phase 1: User Story 1 - From voice to text (Priority: P1)

**Goal**: The person chooses **Switch to text**, and the same agent goes on by text with everything that
was said.

**Independent test**: Talk to an agent after a handover, switch, and ask by text about something that was
only spoken.

- [X] T001 [US1] Store a copy of a call as a text conversation in `code/backend/src/caller_runtime/services/channel_switch.py` (new), `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/domain/text_history.py` and `code/backend/src/caller_runtime/composition.py` (FR-002, FR-003, FR-011)
  First write the failing tests in `code/backend/tests/integration/test_channel_switch.py` (new) and `code/backend/tests/unit/test_text_history_repository.py`. One table for the store: it confirms, loses its answer although the copy is there, refuses, and gives no clear answer; only the first one succeeds, nothing is read back, and every other one says that the words may be kept. One table for the comparison, with something new during the write: a word of the caller, a word that was accepted but isn't in the history yet, a tool result, a handover and a new request are written again to the same id; more words of the sentence that the agent is just saying are not; after 4 seconds in total the switch fails. One table for the copy: a half sentence, an open request, a tool that is still running, a pending handover, and a conversation above a limit. Two presses use two ids, and the second document has what was said in between. The stored copy gets the same `ttl` as a typed conversation. A document without the new fields is written byte for byte as today.
  Implement the copy as *Design* 1 and 2 in the plan say. `TextConversation.continuedFrom`, `TextConversation.policyHash` and `TextConversation.entries` follow `data-model.md`. `composition.py` creates the service, because the check for unused modules refuses a module that only tests import. Nothing calls the copy yet.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_channel_switch.py tests/unit/test_text_history_repository.py` passes.
- [X] T002 [US1] Go on with the stored conversation by text in `code/backend/src/caller_runtime/services/text_conversation.py` (FR-002, FR-010)
  First write the failing tests in `code/backend/tests/integration/test_channel_switch.py`: the agent that the person talked to answers without a greeting and has the spoken words; a pending handover goes on; another person, an unknown id, another version and a changed draft all get `conversation_not_found`, also at a later turn. After several turns, `policyHash` and `continuedFrom` are still stored. An expired conversation can't go on, and each turn starts its time again, as with typed ones. A tool that finished during the call is in the input of the agent with its result, and the switch and the first text turn don't run it again (the test counts its runs); a tool that was still running is there with the note that it may have finished. A conversation without `policyHash` runs as today.
  Compare the fingerprint of the ticket with `TextConversation.policyHash`, and keep this field and `TextConversation.continuedFrom` at every save (`data-model.md`).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_channel_switch.py tests/contract/test_text_endpoint.py` passes.
- [X] T003 [US1] Accept `switch` on the voice socket in `code/backend/src/caller_runtime/api/voice.py`, `code/backend/src/caller_runtime/composition.py` and `code/backend/src/caller_runtime/observability.py` (FR-001, FR-003, FR-007, FR-009, FR-010, FR-014)
  First write the failing tests in `code/backend/tests/integration/test_channel_switch.py` and `code/backend/tests/unit/test_observability.py`. After a switch, `ended` has `conversationId`, and the slot is free as after `stop`. If cleaning up is still `pending`, `ended` has the id too, and a text turn gets `manager_busy` until the slot is free. A refused or unclear save sends `switch.failed` with the right `mayBeKept` and no id, and the next spoken sentence gets an answer (SC-003). Something new that arrives directly before the end is in the stored conversation. If the connection is lost, `stop` arrives, or the call ends by silence or the time limit while it is being saved, also with a goodbye that isn't finished when the save is confirmed, no id is sent and the call ends as today. While it is being saved, played audio is still credited, so a playback that already waits doesn't break the call. The timing of the last turn arrives before `ended`, as after `stop`. Further cases: twice, also during the saving, during an answer, after `stop`, after the end by silence or the time limit, and a simulated call. While the voice is open, a text turn gets `manager_busy`. A call without a switch stores nothing and sends the messages of today. The event `test.switch` has the result, the mode and `switch_seconds`, and has no words and no id (SC-005).
  Follow `contracts/switch.md` and the table of start, end and slot in the plan. Add the message to `docs/conversation-endpoints.md` and the sequence diagram, with a switch and a failed one, to *Text Conversation History* in `docs/architecture.md`; link them. In `docs/security.md` and `docs/runbooks/text-history.md`, say which spoken words are kept, how long, and who may go on with them, also for half sentences and backups. Add the event to `docs/runbooks/monitoring.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_channel_switch.py tests/unit/test_observability.py tests/contract/test_voice_endpoint.py tests/integration/test_voice_records.py` passes.
- [X] T004 [US1] Carry the switch through the console in `code/management/management_app/models/test_session.py`, `code/management/management_app/api/test_sessions.py`, `code/management/management_app/adapters/test_session_client.py`, `code/management/management_app/adapters/text_relay.py`, `code/management/management_app/adapters/relay_frames.py` and `code/management/management_app/state/test_session.py` (FR-002, FR-010)
  First write the failing tests in `code/management/tests/contract/test_channel_switch.py` (new): `switch` reaches the runtime, `switch.failed` and the id on `ended` reach the page; an application is refused and the call goes on; `conversationId` is valid only with text and a revision; a repeated request with another id is a conflict; a text test with an id sends no request for a greeting; without the new fields every message is the one of today.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_channel_switch.py tests/unit/test_test_session_state.py` passes.
- [X] T005 [US1] Add the button, the notice, the line and the sentences to Test Lab in `code/management/management_app/components/lab_audio_js.py`, `code/management/management_app/components/live_audio_js.py` and `code/management/management_app/pages/test_lab.py` (FR-001, FR-006, FR-007, FR-012)
  First write the failing tests in `code/management/tests/browser/test_lab_switch.py` (new): the button is there only during a call, directly next to the microphone, and the notice before the switch; "Switching…" with the microphone muted; one switch after two presses; an end without an id, and **End** while "Switching…", show the end of today and start no text; leaving the page or hiding it while "Switching…" starts no text, also if the person is back before `ended` with an id; the thread stays, with the line and its announcement; the focus is in the text field; the version of the call is used although the page has another choice by now. A failed switch sets the microphone back to how it was and shows one sentence, with the addition that the words may be kept after an unclear save. If text can't start, also because the slot isn't free yet, the thread stays and the button tries again with the same id; after a changed draft, the page says why. After a reload, the conversation is gone, as today. Keyboard, both themes and 320 px are covered.
  Follow *Interaction* in the plan. Describe the button in `docs/configuration-guide.md` and correct its sentence that the channel never changes.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_lab_switch.py tests/browser/test_test_lab.py tests/browser/test_lab_text_cue.py tests/browser/test_lab_voice_status.py tests/browser/test_wcag.py` passes.

## Phase 2: User Story 2 - Two entries that name each other (Priority: P2)

**Goal**: An editor sees in **Conversations** that a call went on by text, and can open the other entry.

**Independent test**: Switch a call to text, write one message, and open both entries.

- [X] T006 [US2] Name the other entry in `code/backend/src/caller_runtime/domain/records.py`, `code/backend/src/caller_runtime/services/record_writer.py`, `code/backend/src/caller_runtime/services/text_conversation.py`, `code/backend/src/caller_runtime/api/voice.py`, `code/backend/src/caller_runtime/services/record_queries.py` and `code/backend/src/caller_runtime/api/records.py` (FR-013)
  First write the failing tests in `code/backend/tests/integration/test_channel_switch.py`, `code/backend/tests/unit/test_record_writer.py`, `code/backend/tests/integration/test_record_queries.py` and `code/backend/tests/contract/test_record_reads.py`: both entries name each other; the text entry starts with the first message and not at the switch; a first message that fails and is sent again gives one entry with both tries, also if the first look misses the entry and the creation is refused because it exists; a long conversation whose typed words were condensed continues its entry; the link is sent only in the detail and only with `linked-record` in `Prefer`; an old entry reads as before.
  `Record.linkedId` follows `data-model.md`. Copy `contracts/conversation-records.openapi.json` of this feature to `code/contracts/conversation-records.openapi.json` byte for byte, name version 1.4.0 in `code/contracts/README.md`, and set the source and the version in `code/backend/tests/contract/test_record_schema.py`. Describe the field in `docs/conversation-endpoints.md`, and the way back to an older runtime in `docs/runbooks/conversation-records.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_channel_switch.py tests/integration/test_text_records.py tests/integration/test_voice_records.py tests/integration/test_record_queries.py tests/contract/test_record_reads.py tests/contract/test_record_schema.py tests/unit/test_record_writer.py` passes.
- [X] T007 [US2] Show the lines that lead to the other entry in `code/management/management_app/adapters/record_client.py`, `code/management/management_app/state/conversation_timeline.py`, `code/management/management_app/state/conversation_panel.py` and `code/management/management_app/components/conversation_panel.py` (FR-013)
  First write the failing tests in `code/management/tests/unit/test_conversation_timeline.py`, `code/management/tests/unit/test_conversations_state.py` and `code/management/tests/browser/test_conversations.py`: the line is at the end of the call and at the start of the text; it opens the other entry, with the keyboard too, also if that entry isn't in the list; a link without an entry says that the conversation isn't available; an entry without a link looks as before (SC-004). In `code/management/tests/contract/test_record_client.py`, the expected preference and record get the new field, and so does the expected detail in `test_conversations_state.py`.
  The value is `Record.linkedId` of `data-model.md`. Describe the two lines in `docs/configuration-guide.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_conversation_timeline.py tests/unit/test_conversations_state.py tests/contract/test_record_client.py tests/browser/test_conversations.py` passes.

## Phase 3: Review of the finished code

- [X] T008 Let an independent review agent check `code/backend/src/caller_runtime/services/channel_switch.py` and every other changed file for two questions: how long spoken words are kept, and who may go on with a conversation (FR-010, FR-011, FR-012, FR-014)
  The agent had no part in the work. It gets the points of the first review in `research.md` and checks each one in the code. Repair what is CRITICAL or HIGH, and every point that weakens one of the four requirements, each with a test first. Put the result into `research.md` and the pull request.
  Check: the review names no open CRITICAL or HIGH point, and the tests of T001 to T007 pass.

## Dependencies and execution order

T001 → T002 → T003 → T004 → T005 is one chain, because each step uses the one before. T006 follows T003,
and T007 follows T006. T008 is last. No task is marked as parallel: T001, T002, T003 and T006 share files,
T005 and T007 share a document, and only one heavy command runs at a time.

Each push leaves a working product: until T005, nobody can reach the switch in the console.

## Implementation strategy

User story 1 alone (T001 to T005) is the smallest useful version. `Project checks` runs the complete
suite and must be green before the merge. SC-001 and SC-002 are checked by hand in `int` after the
rollout there and before the release, as the [quickstart](quickstart.md) says: the runtime first, then the
console. They pass if nobody has to repeat anything, and if typing is possible within 2 seconds in 9 of
10 switches. The maintainer links the result in the pull request. They aren't a task here, because every
task has to be done before the merge.

## Phase 4: Convergence

- [X] T009 Run the switch from voice to text through both real applications in `code/e2e/tests/test_live_journey.py` per US1/AC1 (missing). A signed-in person speaks, switches, and writes. Expected: the call ends with the id of the conversation, text starts without a greeting, the same agent and version answer, the model gets the words of the call, and only one conversation is stored. Check: `uv run --directory code/e2e --no-sync python -m pytest -q tests/test_live_journey.py`.
- [X] T010 Check in `code/backend/tests/integration/test_channel_switch.py` that a failed switch also logs how long it took per FR-014 (partial). Expected: the event `test.switch` of a failure has `switch_seconds` and a value. Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_channel_switch.py`.
