# Tasks: Test Lab replay and compare

After approval, merge `main`, then run T001 to T003 in order, one commit each, and merge
`main` again before the last push. Write the tests of a task first and see them fail.
`mgmt/` is `code/management/management_app/` and `tests/` is `code/management/tests/`.
`ci.py` means `uv run --project code/tools --no-sync python code/tools/scripts/ci.py`
([quickstart](quickstart.md)). N1 to N7 are the rows of
[What must never happen](plan.md#what-must-never-happen).

Keep edits to existing Test Lab files small, and don't change `lab_voice.py` or
`lab_session.py`. Test what can break, not each field, label or size. Browser tests wait
for what the page shows, never for a time. Keep v2 off everywhere.

## Phase 1: US1 and US2 - Replay and compare

**Independent test**: hold a text test on the live revision, compare it with another one,
then replay an ended voice test as text. Every caller turn appears once with both answers.

- [X] T001 [US1] [US2] Pair the turns, and replay them beside the session (FR-002,
  FR-004, FR-005, FR-008 to FR-010, FR-012, FR-013; data-model.md, all sections).
  Tests first in `tests/browser/test_test_lab_replay.py`, driving the page's code without
  a page as `test_test_lab.py` does:
  - The pairing function alone: another set of agents or tools, the same set in another
    order, missing or shortened steps (N6), voice without an agent, a failed turn between
    two others (N3), a caller turn with several spoken parts, and more than 20 turns.
  - The replay: stopping in the middle of an answer and leaving the page send nothing
    more and end the text test (N1). A failed turn, a full runtime at the start and in the
    middle, and a turn above 4 KiB keep every row. The session behind it stays unchanged,
    can be written in after **Back to session**, and is kept with its reason if it ends
    meanwhile (N2).

  In `tests/unit/test_test_replay_state.py`: the offered versions, a version that wasn't
  offered, a changed and a discarded draft at the opening and at the confirmation, live
  named by its id while another revision is published (N4), and no conversation text in
  the state (N7). The replay's request for a draft names nothing but "my draft" (N5). That
  the server refuses a request with an owner is already tested by
  `test_a_malformed_choice_is_refused_without_a_record`.
  Then add `mgmt/components/lab_replay_js.py` and `mgmt/state/test_replay.py`, and change
  `mgmt/components/lab_turns_js.py` and `mgmt/components/lab_audio_js.py`.
  Check: `ci.py check` and `ci.py test` pass.
- [ ] T002 [US1] [US2] Show the buttons, the confirmation and the comparison (FR-001 to
  FR-003, FR-006 to FR-011, FR-014, FR-015; plan.md, *Layout*, *Reading order* and
  *Accessible use*). Tests first in `tests/browser/test_test_lab_replay.py`, on the real
  page:
  - One journey with the keyboard only, in both themes and once at 320 px: a text test,
    **Compare with…**, cancel, confirm, progress, a marked turn, **Back to session**, and
    one more message. It checks the focus after each step and the announced end.
  - A voice session: both buttons are off while it is open, then **Replay as text** sends
    the understood words and the confirmation says that they are stored. With a changed
    draft, the button is off and says so.
  - During a comparison, the space bar and the header start nothing. After a reload, the
    comparison is gone.

  Then add `mgmt/components/lab_replay.py` and change `mgmt/components/lab_trace.py` and
  `mgmt/pages/test_lab.py`. Save one screenshot per theme for the pull request.
  Check: `ci.py check` and `ci.py test` pass, and today's test page is unchanged.
- [ ] T003 [US1] [US2] Describe replay and comparison (FR-011; constitution III): how to
  use them, their limits and what is stored in `docs/configuration-guide.md`, the design
  with its flow in `docs/management-frontend.md`, and the new tests in `docs/testing.md`.
  Then follow [quickstart.md](quickstart.md) once from start to end.
  Check: `ci.py check` passes.
