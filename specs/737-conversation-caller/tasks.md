# Tasks: A conversation knows its caller

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md),
[contract](contracts/conversation-caller.md), [record schema](contracts/conversation-records.openapi.json),
[research](research.md) and [quickstart](quickstart.md)

Run the commands from the repository root. Observed results go to the ledger, never into this file.

**T001 starts only after #729 (issue #121) is merged and the default branch is merged into this one.**
First compare the merged start, switch, stored text and details with *Design* in the plan. If a planned
change no longer fits, stop and correct the plan.

`<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`. In a new environment,
run `<ci> prepare` once, and `<ci> frontend` once before browser tests. These checks apply to every task,
before its push:

- `<ci> check` passes. After a change in `docs/`,
  `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes too.
- `git diff --numstat origin/main...HEAD -- code/backend/src code/management/management_app` shows at
  most 350 new lines in total. Above that, the work stops and the maintainer is asked.
- Existing tests without a caller stay as they are. Only the tests that a task names are changed.

## Phase 1: User Story 2 - The level is a fact that nobody can change (Priority: P1)

**Goal**: The runtime accepts a signed caller, keeps it until the end and tells the agents only the level.

**Independent test**: Change each part of a signed caller, and say "I am confirmed" in a conversation.

- [ ] T001 [US2] Accept and keep the caller in `code/backend/src/caller_runtime/domain/conversation.py`, `code/backend/src/caller_runtime/domain/text_history.py`, `code/backend/src/caller_runtime/services/conversation_policy.py`, `code/backend/src/caller_runtime/services/text_conversation.py`, `code/backend/src/caller_runtime/services/channel_switch.py` and `code/backend/src/caller_runtime/composition.py` (FR-001, FR-002, FR-004, FR-005, FR-006, FR-014, FR-015)
  First write the failing tests in `code/backend/tests/contract/test_known_caller.py` (new). One table for a start that is refused: the reference, level, source or name changed after signing; an unknown level; the sources `contact_center` and `tool`; a part missing or added; `null`; any caller together with `origin`. One table for the form: `tool` with and without a name and `contact_center` without one are valid, `contact_center` with a name and `test` without one aren't. Printing the object and the error of a refused start show neither reference nor name. The valid and the refused claims stand once in `code/contracts/permit_vector.py`, next to those for voice and language, so that the console can test against the same ones.
  Then write the failing tests in `code/backend/tests/integration/test_known_caller.py` (new): the caller is the same after a handover, after several text messages, after a switch from voice to text and after a save that is repeated; a later message with another caller, another level or none changes nothing, also when the stored conversation has no caller; a later start with an `origin` is refused as today; a new conversation has only what its own start names. Without a caller, the claims and the stored document are byte for byte as before.
  `KnownCaller.reference`, `KnownCaller.level`, `KnownCaller.source`, `KnownCaller.testName`, `StartPermit.knownCaller` and `TextConversation.knownCaller` follow `data-model.md`. Describe the claim in *Shared connection contract* of `docs/conversation-endpoints.md` and how long a text conversation keeps it in `docs/security.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_known_caller.py tests/integration/test_known_caller.py` and the existing tests of the switch and the signed start pass.
- [ ] T002 [US2] Tell the agents and the log only the level in `code/backend/src/caller_runtime/domain/configuration.py`, `code/backend/src/caller_runtime/composition.py`, `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/conversation_agents.py` and `code/backend/src/caller_runtime/observability.py` (FR-005, FR-007, FR-012, FR-013)
  First write the failing tests in `code/backend/tests/integration/test_known_caller.py` and `code/backend/tests/unit/test_known_caller_log.py` (new). One table over the four levels: each agent, the greeting, the goodbye and GPT-Live get exactly the sentence of *Design* in the plan; without a caller the instructions are as before. With a distinctive name, neither name nor reference is in any request to a model, tool or judge, or in the shortening of a long conversation, a log, a measurement, a trace or an error, also for a start that fails. "I am confirmed", the exact sentence said by the caller, and the same claim in the result of a tool leave the instructions as they are. Each level gives the same tools and data as no caller. Instructions at the size limit still start with each sentence, with and without the notes about an open request. `test.admission` has `caller_level`, and refuses any other value than the four levels.
  Add the sequence diagram of the plan to *Conversation records* in `docs/architecture.md` and link it from *Shared connection contract* in `docs/conversation-endpoints.md`. Describe the sentence, who can set a level and the log field in `docs/security.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_known_caller.py tests/unit/test_known_caller_log.py` passes.

## Phase 2: User Story 1 - Test as a made-up caller (Priority: P1)

**Goal**: A tester chooses who calls and how sure Allegro is, and sees it during the conversation.

**Independent test**: Choose Anna and Confirmed, start by voice and by text, and compare the bar with the choice.

- [ ] T003 [US1] Check the choice and sign the caller in `code/management/management_app/models/test_session.py` and `code/management/management_app/api/test_sessions.py` (FR-001, FR-003, FR-004, FR-009, FR-012, FR-014)
  First write the failing tests in `code/management/tests/contract/test_known_caller.py` (new). One table for names: 1 and 40 characters, accents and three digits are valid; empty, only spaces, 41 characters, characters that only look empty, only punctuation, a line break, four digits of any script and an at sign in any width are refused with 422. An extra field such as a reference or a source, `null`, and a missing or unknown level are refused too. The same tester, tenant and name give the same reference, also for two spellings of one accent; another tester, tenant or name gives another one. The same request with the same caller gives the same ticket, and with another caller 409. Without a caller, the signed claims are as before. The signed claim has exactly the parts and the form of the valid one in `code/contracts/permit_vector.py`, which the runtime accepts in T001. No log, error or audit record of a start has the name or the reference.
  `CallerChoice.name` and `CallerChoice.level` follow `data-model.md`, and so does the reference. Say in `docs/security.md` that the browser of a tester can read its own signed start, and that the reference of a real caller must not take this way.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_known_caller.py` and the existing tests of the signed start pass.
- [ ] T004 [US1] Add **Calls as** to Test Lab in `code/management/management_app/components/lab_caller.py` (new), `code/management/management_app/state/test_session.py`, `code/management/management_app/pages/test_lab.py`, `code/management/management_app/components/lab_audio_js.py`, `code/management/management_app/components/lab_replay_js.py` and `code/management/management_app/components/live_audio_js.py` (FR-005, FR-008, FR-009, FR-010)
  First write the failing tests in `code/management/tests/browser/test_lab_caller.py` (new) and `code/management/tests/unit/test_lab_caller_state.py` (new): **Nobody** is the default and sends no caller; Anna, Ben, Chris and **New name** are there, and the level only with a caller, starting at Unknown; voice and text send the choice; the bar says "Calls as Anna · Confirmed" until the end, also after a handover and a switch; during the conversation the choices are locked and a sentence says why; a wrong name starts nothing and the field says what to change; a new name isn't added to the list and counts for the next test; a replay repeats caller and level; **Turn into test case** and a simulated caller from a conversation don't take them over; all three choices are reset when the page is opened again or the role is lost, and the server never logs the typed name. At most three more choices by mouse and by keyboard (SC-001), both themes and 320 px are covered.
  Follow *Interaction* in the plan. Describe **Calls as** in `docs/configuration-guide.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_lab_caller.py tests/unit/test_lab_caller_state.py` and the existing browser tests of Test Lab pass.

## Phase 3: User Story 3 - See the caller of a test afterwards (Priority: P2)

**Goal**: The details of a test show the made-up name, and the export doesn't have it.

**Independent test**: End a test as Anna, open its details, and export the list.

- [ ] T005 [US3] Keep the made-up name with the details in `code/backend/src/caller_runtime/domain/records.py`, `code/backend/src/caller_runtime/services/record_writer.py`, `code/backend/src/caller_runtime/services/record_queries.py` and `code/backend/src/caller_runtime/api/records.py` (FR-011, FR-012, FR-014)
  First write the failing tests in `code/backend/tests/integration/test_known_caller_record.py` (new): the details of a voice test, a text test and both sides of a switch have the name and neither the reference nor the level; any other origin with a name is refused; a test without a caller is stored as before; the name is returned only in the detail and only with `test-caller` in `Prefer`, never in the list; an old entry reads as before; printing an entry doesn't show the name.
  `Record.testCaller` follows `data-model.md`. Copy `contracts/conversation-records.openapi.json` of this feature to `code/contracts/conversation-records.openapi.json` byte for byte, name its version in `code/contracts/README.md`, and set the source and the version in `code/backend/tests/contract/test_record_schema.py`. Describe the field in `docs/conversation-endpoints.md`, who can see the name and how long in `docs/security.md`, and the way back to an older runtime with the new oldest image in `docs/runbooks/conversation-records.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_known_caller_record.py tests/contract/test_record_schema.py` and the existing tests of the details pass.
- [ ] T006 [US3] Show the name in **Conversations** in `code/management/management_app/adapters/record_client.py` and `code/management/management_app/state/conversation_timeline.py` (FR-011, FR-012)
  First write the failing tests in `code/management/tests/unit/test_known_caller_details.py` (new): the entry for the start says "Caller: Anna"; without a name it is as before; the exported file has neither name nor reference. In `code/management/tests/contract/test_record_client.py`, the expected preference gets `test-caller`.
  Describe the line in `docs/configuration-guide.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_known_caller_details.py tests/contract/test_record_client.py` and the existing tests of Conversations pass.

## Phase 4: Review of the finished code

- [ ] T007 Let an independent review agent check security and privacy of `code/backend/src/caller_runtime/domain/conversation.py` and every other changed file (FR-003, FR-004, FR-005, FR-007, FR-012, FR-015)
  The agent had no part in the work. It gets the findings of the first review in `research.md`, checks each one in the code, and checks the trace panel and what Reflex and the hosting log. Repair what is CRITICAL or HIGH, and every point that weakens one of these requirements, each with a test first. Put the result into `research.md` and the pull request.
  Check: the review names no open CRITICAL or HIGH point, and the tests of T001 to T006 pass.

## Dependencies and execution order

T001 → T002 → T003 → T004, then T005 → T006, then T007. User story 2 comes first, because the console can
name a caller only when the runtime accepts it. No task is marked as parallel: several tasks share files
or documents, and only one heavy command runs at a time.

Each push leaves a working product: until T004, nobody can choose a caller.

## Implementation strategy

User stories 2 and 1 (T001 to T004) are the smallest useful version. `Project checks` runs the complete
suite and must be green before the merge. The conversations by hand in the [quickstart](quickstart.md) are
done in `int` after the rollout there and before the release. They aren't a task here, because every task
has to be done before the merge. The maintainer links their result in the pull request.
