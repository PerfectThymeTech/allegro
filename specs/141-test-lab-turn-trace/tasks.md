# Tasks: Test Lab turn trace

After approval, merge `main`, then run T001 → T002 → T003 → T004 → T005. T001 and
T002 don't touch the side panel. T003 to T005 need #389 on `main`; without it, pause
after T002. Each task is one commit that leaves every check green: besides its own
check, `ci.py check` passes after each. Change each task's tests first and see them
fail. Paths are under `code/management/` unless they start with `docs/`. `ci.py` means
`uv run --project code/tools --no-sync python code/tools/scripts/ci.py`
([quickstart](quickstart.md)).

Keep edits to shared files to a few lines. Add no endpoint, setting, storage, log
event or dependency, measure nothing in the browser, and keep v2 off everywhere.
Browser tests wait for what the page shows, never for a time.

## Phase 1: US1 - See at once how a turn went (P1)

**Independent test**: hold a text and a voice conversation with a handover and a tool
call, and compare the chips with the event.

- [X] T001 [US1] Show chips for text turns (FR-001, FR-002, FR-008, FR-010, FR-011;
  data-model.md *Turn*, *Accepted event*, *Words for values*). Tests first in
  `tests/browser/test_test_lab.py`, replacing
  `test_lab_turn_timing_shows_nothing_and_the_conversation_goes_on`: chips in order
  between message and reply with a refused handover and a failed tool, two messages
  waiting at once, a late event, an event of an earlier session, a failed turn, numbers
  that don't fit, an event between **Stop** and the end, nothing announced, and nothing
  left after clearing. Then add `management_app/components/lab_turns.py` and
  `lab_turns_js.py`, the hook in `live_audio_js.py`, the calls in `lab_audio_js.py` and
  the samples in `pages/test_lab.py`. Agents and tools read "Agent" and "Tool" until
  T003. Describe the chips in `docs/management-frontend.md`.
  Check: `ci.py test` passes, with `tests/browser/test_test_page.py` unchanged.
- [X] T002 [US1] Show chips for voice turns with the target (FR-001, FR-002, FR-003,
  FR-008). Tests first in `tests/browser/test_test_lab.py`: "Audible" with and without
  "about", 2,000 ms unmarked and 2,001 ms marked in words, a turn the voice model
  answered itself whose event comes with the next sentence, and an interrupted turn
  whose caller goes on at once, which gives a new message and "Interrupted" on the turn
  before. Then add `management_app/targets.py` and change `lab_turns.py`,
  `lab_turns_js.py` and `lab_audio_js.py`. Add the target to
  `docs/management-frontend.md`.
  Check: `ci.py test` passes.

## Phase 2: US3 - Names for editors only (P1)

**Independent test**: read what the server sends to an editor and to a tester without
that role.

- [ ] T003 [US3] Show agent and tool names to editors (FR-009; data-model.md *Names*).
  Tests first: in `tests/unit/test_test_session_state.py`, tools of the session's
  revision for an editor and none for a tester without that role; in
  `tests/browser/test_test_lab.py`, chips with names, a missing name, names that arrive
  after the chips, and a revision published during the session. Then extend
  `management_app/state/test_session.py` and the name handling in
  `components/lab_audio_js.py` and `components/lab_turns_js.py`. Say who sees names in
  `docs/management-frontend.md`.
  Check: `ci.py test` passes.

## Phase 3: US2 - See where the time went (P1)

**Independent test**: open the tab after a text turn, a voice turn with agents and one
without.

- [ ] T004 [US2] Fill the **Trace** tab for the last turn (FR-004, FR-005, FR-006,
  FR-007, FR-008, FR-009, FR-012). Tests first in `tests/browser/test_test_lab.py`:
  every value equals the event for a text turn, a voice turn with agents, one without
  and an interrupted one; steps left out; a phase of 0 ms and a total of 0 ms; used
  above the limit; a turn without timing; no turn yet; the turn before stays until the
  newest event arrives; the tab is filled while another one is open; and it is empty
  after clearing. Then add `management_app/components/lab_trace.py` and
  `lab_trace_js.py`, and change `lab_audio_js.py` and `pages/test_lab.py`. Describe the
  tab in `docs/management-frontend.md` with links to the existing diagrams, and correct
  the lines in `docs/configuration-guide.md` and `docs/testing.md` that call it empty.
  Check: `ci.py test` passes.

## Phase 4: US3 - Look at an earlier turn (P1)

**Independent test**: select an earlier turn while a new one arrives.

- [ ] T005 [US3] Select a turn (FR-007, FR-010, FR-012, FR-013). Tests first in
  `tests/browser/test_test_lab.py`, as one keyboard journey: **Show trace** on an
  earlier turn opens the tab, marks the turn in words and keeps the focus; a new turn
  changes nothing; **Show last turn** goes back and moves the focus to the heading; a
  turn without timing can be selected; and a new session drops the selection. Check
  both themes, 320 px and reduced motion there too. Then change `lab_turns.py`,
  `lab_turns_js.py`, `lab_trace.py`, `lab_trace_js.py`, `lab_audio_js.py` and
  `pages/test_lab.py` in `management_app/`. Describe the selection in
  `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py test` passes, and quickstart steps 9 and 10 give the described result;
  put the screenshots in the pull request and the observations in ledger history.
