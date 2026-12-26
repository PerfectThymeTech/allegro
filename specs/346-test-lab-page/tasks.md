# Tasks: Console v2 Test Lab page

After approval, run T001 → T002 → T003 → T004. Each is one commit that leaves
every check green: besides its own check, `ci.py check` passes after each task.
It runs the types, the lint and the tests in `code/tools/tests`. Paths are under `code/management/` unless they start with
`docs/` or `code/`. Change each task's tests first. `ci.py` means
`uv run --project code/tools --no-sync python code/tools/scripts/ci.py`
([quickstart](quickstart.md)).

## Phase 1: US1 — Test the agents in Console v2 (P1)

**Independent test**: open Test Lab in Console v2 as a tester, hold one text and
one voice test, end each and start a new one.

- [X] T001 [US1] Move `tests/lab_page.py` to `management_app/pages/test_lab.py` and
  `tests/lab_audio_js.py` to `management_app/components/lab_audio_js.py`, delete the
  originals, drop `lab_registry` and `_bind_lab`, and return `lab_content` from
  `_test` in `management_app/page_registry.py` when `registry.v2`, keeping
  `TestConsoleState.enter_view` (FR-001, FR-002, FR-004, FR-005). Change only
  imports, module descriptions and types in the moved files. Remove the `test_lab`
  switch and its recording check from `tests/editor_app.py`,
  `code/tools/scripts/smoke.py` and `code/tools/tests/test_smoke.py`. Point
  `tests/browser/test_test_lab.py`, `tests/browser/test_test_console_formatting.py`,
  `tests/unit/test_frame_components.py` and `tests/unit/test_test_console.py` at the
  product files, and let `tests/browser/test_frame.py` and
  `tests/contract/test_entrypoint.py` expect the new page in v2 and the old one in
  today's console. Correct the recording assertion in
  `test_lab_denies_tester_only_including_availability` to the product's answer; keep
  its page checks.
  Check: `ci.py test` passes; the changed v2 expectations fail before the move, and
  `tests/browser/test_test_page.py` passes unchanged.

## Phase 2: US2 — Keep today's console and its access rules (P1)

**Independent test**: open the test page in both consoles with each role
combination and compare the result with today's.

- [X] T002 [US2] Add only the missing cases for who gets which page (FR-001,
  FR-003, FR-006). In `tests/contract/test_browser_tests.py`: extend the existing
  role case, so that for every combination of editor, tester and the tester-only
  policy the page rule of both consoles matches the server's permit decision. In
  `tests/contract/test_entrypoint.py`: no
  selection gives today's page, and each invalid selection stops the start before
  anything is exported or served.
  Check: `ci.py quick` passes with the new cases; each fails when its rule is
  broken on purpose in a scratch copy.

## Phase 3: Documentation and proof

- [X] T003 Correct the text that calls the page a fixture in
  `docs/management-frontend.md` (page table and Test Lab section; the diagram
  stays), `docs/configuration-guide.md` and `docs/testing.md`, with their links
  (FR-001, FR-006). Say that v2 is off everywhere, that names show as "Agent" until
  #142, and that #299 comes before v2 is switched on.
  Check: `ci.py check` passes, and searching `docs/` finds no text that limits the
  page to a fixture.
- [X] T004 Follow steps 3 and 4 of `specs/346-test-lab-page/quickstart.md`: compare
  the page with the images in #346 in both themes, and prove that no environment
  shows it (FR-005, FR-006, SC-003, SC-004). Put the screenshots in the pull request
  and the result in ledger history (`gates.py log`).
  Check: every comparison matches, apart from the differences step 3 lists; any
  other mismatch blocks the merge.

## Dependencies

T002 needs the page from T001. T003 and T004 describe and prove the result of
both. No task runs in parallel. T001 is the smallest useful delivery.

## Phase 4: Convergence

- [X] T005 Keep the page, its thread and a running test when the window regains
  focus and the sign-in and roles are unchanged, per FR-002 (partial). In
  `management_app/components/lab_audio_js.py` compare with the user the page was
  opened for, not with the script's own empty copy of `callerSessionStore`. First add
  the failing case to `tests/browser/test_test_lab.py`: focus returns while idle,
  and during a text and a voice test operated with the keyboard only.
  Check: the new case fails before the fix and passes after it; the existing cases
  for a changed role still close the page, and a changed user does too; `ci.py check`
  and `ci.py test` pass. Record the results in ledger history (`gates.py log`).
