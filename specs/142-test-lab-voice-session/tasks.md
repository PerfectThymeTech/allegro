# Tasks: Test Lab voice choice and Session tab

After approval, merge `main`, then run T001 → T002 → T003 → T004 → T005 → T006 →
T007. The order matters: the runtime accepts a voice before management sends one,
and T003 to T006 share the page and its scripts. Each task is one commit that
leaves every check green: besides its own check, `ci.py check` passes after each.
Change each task's tests first and see them fail. Paths are under
`code/management/` unless they start with `code/` or `docs/`. `ci.py` means
`uv run --project code/tools --no-sync python code/tools/scripts/ci.py`
([quickstart](quickstart.md)).

Keep edits to shared files to a few lines. Add no endpoint, setting, storage or
dependency, and keep v2 off everywhere.

## Phase 1: US1 - Try another voice (P1)

**Independent test**: pick a voice, start a voice session and hear it, while the
configuration and a second session stay unchanged.

- [X] T001 [US1] Let the runtime accept a voice in the start permit (FR-002, FR-005;
  [contract](contracts/start-permit-voice.md), data-model.md `StartPermit.voice`).
  Tests first in `code/backend/tests/`: extend `contract/test_permit_vector.py` and
  the existing permit and composition tests. The picked voice opens this session's
  voice connection, and the next session without one uses the revision's. An
  unknown voice, `null`, a voice with text, and a changed, reused or expired permit
  are refused before a connection opens. The existing vector without a voice stays
  as it is, and the public endpoints still refuse `settings`. Then change
  `domain/conversation.py`, `adapters/identity.py` and `composition.py` in
  `code/backend/src/caller_runtime/`, and describe the claim in
  `docs/conversation-endpoints.md`.
  Check: `ci.py test` passes.
- [X] T002 [US1] Let management sign a voice (FR-002, FR-005, FR-012; data-model.md
  `TicketRequest.voice` and `StartPermit.voice`). Tests first in
  `tests/contract/test_permit_vector.py` and `tests/contract/test_browser_tests.py`:
  each management row of the contract table, a changed permit at the socket, and no
  catalog read without a voice. Then change `management_app/models/test_session.py`,
  `management_app/api/test_sessions.py` and the wiring in
  `management_app/composition.py`, and describe the ticket field in
  `docs/conversation-endpoints.md`.
  Check: `ci.py test` passes.
- [ ] T003 [US1] Add the voice picker and the restart (FR-001, FR-002, FR-003,
  FR-004, FR-011; data-model.md `ConsoleSnapshot.voice`). Tests first: in a new
  `tests/unit/test_test_session_state.py`, what each role receives for the voice,
  that the own voice removes an editor's choice but stays a pick for a tester without
  that role, nothing published, a failed catalog read, and no change to the
  configuration; in `tests/browser/test_test_lab.py`, the ticket carries a picked
  voice and none without a pick, a pick during a text session, cancel, confirm with one stop and no start before the microphone, no
  carried-over recording choice, and the disabled reason. Then add
  `management_app/components/lab_voice.py` and `management_app/state/test_session.py`,
  and change `components/live_audio_js.py`, `components/lab_audio_js.py`,
  `state/test_console.py`, `pages/test_lab.py`, `page_registry.py` and
  `composition.py` in `management_app/`. Update the Test Lab flowchart and text in
  `docs/management-frontend.md` and the tester's guide in
  `docs/configuration-guide.md`.
  Check: `ci.py test` passes, with `tests/browser/test_test_page.py` unchanged.

## Phase 2: US2 - Read and copy the session's facts (P1)

**Independent test**: open the Session tab before, during and after a text and a
voice session, and copy both ids.

- [ ] T004 [US2] Fill the Session tab (FR-006, FR-007, FR-008, FR-011, FR-012;
  data-model.md `ConsoleSnapshot.conversationId` and Session facts;
  [contract](contracts/conversation-started.md)). Tests first: the relay sends the
  id once and before the reply, in `tests/contract/test_browser_tests.py`; the facts
  come from the session's own revision after a newer one is published, stay after
  the session ended and another voice was picked, and leave out what a tester
  without the editor role may not see, and nothing is invented when nothing is
  published, in `tests/unit/test_test_session_state.py`; copying and a refused clipboard, in `tests/browser/test_test_lab.py`. Then add
  `management_app/components/lab_session.py`, and change `adapters/text_relay.py`,
  `models/test_session.py`, `components/live_audio_js.py`, `state/test_console.py`,
  `state/test_session.py` and `pages/test_lab.py` in `management_app/`. Update
  `docs/management-frontend.md`, `docs/configuration-guide.md` and
  `docs/conversation-endpoints.md`, and correct the lines on the empty tab in
  `docs/testing.md` and on the conversation id in `docs/architecture.md`.
  Check: `ci.py test` passes, with `tests/browser/test_test_page.py` unchanged.

## Phase 3: US3 - Names for editors only (P1)

**Independent test**: hold a conversation with a handover as an editor and as a
tester without that role, and compare what each one receives.

- [ ] T005 [US3] Show agent names to editors (FR-009). Tests first: an editor gets
  the names of the session's revision, a tester without the editor role receives
  none, and a lost role removes them, in `tests/unit/test_test_session_state.py`;
  the bar, bubbles and Session tab show the name before and after a handover, and
  "Agent" when it is missing, in `tests/browser/test_test_lab.py`. Then change
  `state/test_session.py`, `components/lab_audio_js.py`, `components/lab_session.py`
  and `pages/test_lab.py` in `management_app/`. Replace the text that says everyone
  sees "Agent" in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py test` passes.

## Phase 4: Look and proof

- [ ] T006 Match the composer and the thread to the images (FR-010, FR-011): round
  microphone first, then the field with its placeholder, then send, the keyboard
  hints below, and no thread frame, in `management_app/pages/test_lab.py`. Extend
  one browser journey in `tests/browser/test_test_lab.py`: with the keyboard only,
  in dark and light, pick a voice, start, change it, confirm, and copy an id. Update
  the page description in `docs/configuration-guide.md`.
  Check: `ci.py test` passes, and Space still types a space inside the field.
- [ ] T007 Merge `main`, then follow steps 1, 7 and 8 of
  `specs/142-test-lab-voice-session/quickstart.md`: compare the page with the images
  in both themes and widths, and prove that v2 is off everywhere and that today's test page
  sends no voice (FR-010, FR-013). Put the screenshots in the pull request and the
  results in ledger history (`gates.py log`).
  Check: every listed step has its expected outcome.
