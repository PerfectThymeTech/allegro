# Tasks: Console v2 - Save test cases from Test Lab and conversations

After approval, merge `main` and run T001 → T002 → T003. Each is one commit that leaves every check
green. Paths are under `code/management/` unless they start with `docs/`; write each task's tests
first. For every task, `uv run --project code/tools --locked python code/tools/scripts/ci.py check`
passes too. Merge `main` again before the last push.

## Phase 1: US3 - Save safely (P1)

Independent test: the state tests of the dialog against the store double, without a page.

- [X] T001 [US3] Add the dialog and its save per [data-model.md](data-model.md). Move the case form
  of `management_app/state/datasets.py` and `management_app/pages/datasets.py` into
  `management_app/state/case_form.py` and `management_app/components/case_form.py`, for
  `Case.turns`, `Case.name`, `Case.scenario`, `Case.expectedOutcome` and `Case.expectedAgent` of
  [data-model.md](data-model.md#case); the Datasets page and its tests keep their behavior (FR-004,
  FR-005). `management_app/state/save_case.py` and `management_app/components/save_case.py` hold the
  dialog: the choice of dataset with "Test Lab saves" first, the notice, the confirmation, the
  [save](data-model.md#save), its messages, **Retry** for a failed read, and the link afterwards
  (FR-006 to FR-012). Cover in the new `tests/unit/test_save_case.py`: a first save; two first saves
  at once, which give one dataset with both cases, also in the last free place; another person's
  change during a save, also with the same case, which asks for another name; three conflicts; an
  unclear save that did arrive, also if someone then removed the case, and one that didn't, each
  tried again, and one that is still open when the next try is refused; a time limit before and
  after the save was sent; an audit record that is pending before and after the save; a failed read
  with **Retry**; more turns than a case may have, none cut off; no confirmation, also from a forged
  event; a full dataset, an archived one, also after an unclear save, a name that exists and a text
  that looks like a credential, each with everything entered kept; a tester and an editor who loses
  the role while the dialog is open, both refused by the server; the saved content, which has the
  turns and entries only; and no text of the case in logs or audit records after a save, a failure
  and a malformed event with turns. Use the store's double and events, not real waits.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick` passes; the new
  cases fail before the change.

## Phase 2: US1 - Save a test session (P1)

Independent test: have a test session, save it and find the case in the dataset.

- [X] T002 [US1] Place **Save to dataset** in Test Lab. `management_app/components/save_case_js.py`
  reads the caller's turns and the agent that answered last from the turn list when the button is
  chosen, sends them in an event with exact types, and turns the button off with its reason while
  there is no caller turn (FR-001, FR-002, FR-005). `management_app/pages/test_lab.py` and
  `management_app/components/lab_audio_js.py` only place the button and connect the module (FR-012).
  If #447 isn't in `main` yet, make its line changes in `management_app/components/lab_turns_js.py`
  that keep every message before an answer. Start `tests/browser/test_save_case.py` with a keyboard
  journey in both themes and at 320 px: the button is off without a turn; a session with typed and
  spoken turns, two of them before one answer; the dialog without any reply, handover or tool
  result; change one turn and remove another; a missing confirmation, with the focus on it; the
  session goes on while the dialog keeps its turns; save, the focus back on the button, and the link
  to the case; and no button for a tester or without the evaluation setting (FR-007, FR-009, FR-010,
  FR-014). Wait only for what the page shows. Describe the button in `docs/management-frontend.md`
  and `docs/configuration-guide.md`, and who can read a saved case and for how long in
  `docs/security.md`. Add the new tests to `docs/testing.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test` passes; the
  journey fails before the change.

## Phase 3: US2 - Turn a conversation into a test case (P2)

Independent test: select a recorded conversation, write its turns, save and find the case.

- [ ] T003 [US2] Place **Turn into test case** in the conversation detail, with the documentation.
  `management_app/state/conversation_timeline.py` gives the agents, tools, outcome and current agent
  of the loaded record to the dialog, and `management_app/state/conversation_panel.py` clears them
  with the panel (FR-003, FR-005). `management_app/components/conversation_panel.py` places the
  button left of **Copy id**, sets the heading "Conversation" and puts zone, start and duration in
  the line below through `components/time_display.py` (FR-012, FR-013). Extend
  `tests/unit/test_conversation_timeline.py` for a finished and a running conversation and adapt the
  heading in `tests/browser/test_conversations.py`. Extend the journey in
  `tests/browser/test_save_case.py`: open the dialog from a conversation, read its flow and that the
  words weren't stored in it, add, change and remove turns, save to the same dataset and find both
  cases; no button for a tester (FR-010, FR-014). Describe the button and the heading in
  `docs/management-frontend.md` and `docs/configuration-guide.md`, and correct the row of
  `tests/browser/test_conversations.py` in `docs/testing.md`. Compare with the issue's images and
  put one screenshot per theme in the pull request.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test` passes,
  including the stays-off tests of [quickstart.md](quickstart.md); the new steps fail before the
  change.

## Order

T001 → T002 → T003, one after the other. T002 and T003 use the dialog of T001, and T003 extends the
journey of T002. T001 and T002 together are a usable increment.
