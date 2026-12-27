# Tasks: Console v2 Overview: Release and Needs attention

After approval, merge `main` and run T001 → T002 → T003. Each is one commit that leaves every check
green. Paths are under `code/management/` unless they start with `docs/`; write each task's tests
first. For every task, `uv run --project code/tools --locked python code/tools/scripts/ci.py check`
passes too. Merge `main` again before the last push.

## Phase 1: US1 — The Release card (P2)

Independent test: the Overview as an editor with and without a draft, with a colleague's draft, and
as a tester.

- [X] T001 [US1] Add the Release card per [data-model.md](data-model.md#release-card).
  `management_app/state/overview.py` reads the live revision once for the header and the card, with
  the unreachable names for editors only. At the same time it reads the drafts and then the own
  review. It shows each result as soon as it arrives, checks the role before and after each read,
  and lets only the newest load write (FR-001 to FR-005, FR-007, FR-009).
  `management_app/state/release_card.py` gives its check result to both pages (FR-002).
  `management_app/components/release_attention.py` draws the card and its 60-second timer;
  `management_app/pages/overview.py` places it after Service health (FR-009, FR-010). Extend
  `tests/unit/test_overview_state.py` for: an editor with a draft that passes, has problems, has
  warnings or must be updated; no draft and a draft without changes; only a colleague's draft, whose
  name and content never reach the page state; drafts switched off, without a read of drafts; a
  tester, without a button or a read of drafts; nothing published and nothing enabled; a failed live
  read and a failed draft read, each alone; a role removed during a read; an older load that ends
  last; a silent refresh that keeps the values and reads no status; and logs that contain no name or
  content of the configuration, also after a failure. The existing tests of `ReleaseCardState` stay
  unchanged. Describe the card and what each role sees in `docs/management-frontend.md`, and correct
  the row "A tester's browser learns more than the live revision" in `docs/security.md` (FR-004,
  FR-011, FR-013).
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes; the new cases fail before the change.

## Phase 2: US2 and US3 — Needs attention (P2)

Independent test: the Overview with unreachable communities, an old voice call, and a slow or failing
check.

- [X] T002 [US2] [US3] Add Needs attention per [data-model.md](data-model.md#items) and its
  [checks](data-model.md#checks). `management_app/services/attention.py` holds the two item
  functions in order, chooses them by the pages the person may open, and applies the two-second
  limit (FR-006 to FR-008, FR-012). `management_app/state/status.py` reads in the background, lets
  only the newest read write, and hands over the last voice call (FR-009).
  `management_app/state/overview.py` keeps the answers, and
  `management_app/components/release_attention.py` draws the card (FR-010). Cover in the new
  `tests/unit/test_attention.py`: none, one, three and five unreachable communities and one without
  a name; a call 1 second under 72 hours, exactly 72 hours, none, a failed call, and an invalid
  time; and the items for an editor, a tester and a person with both roles. Extend
  `tests/unit/test_overview_state.py` for the draft before the live revision, a failing check, a
  check that answers after the limit, on a load and on a silent refresh, a list of drafts and a
  review that exceed the limit only together, every check failing, and **Retry**, which forces a new
  status check only when the voice check has failed; use a controlled clock or event for the limit,
  not a real wait. Adapt `tests/unit/test_status_state.py` to the background read and add an older
  read that ends last. Describe the card, its order and how to add an item in
  `docs/management-frontend.md` (FR-013).
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes; the new cases fail before the change.

## Phase 3: US1, US2 and US3 — The journey (P2)

Independent test: the whole Overview by keyboard in both themes.

- [ ] T003 [US1] [US2] [US3] Extend the keyboard journey in `tests/browser/test_overview.py` in both
  themes: both cards for an editor with a draft; **Review release** opens Releases with this draft,
  **Fix** opens Agent Studio and **Test** opens the Test Lab; a slow status leaves the other results
  on the page and its late answer removes the note; failure and **Retry** with its focus; a refresh
  by the timer, with the clock of the page and no further status read, none while the page is
  hidden, and one at once when it is visible again; the tester's view without a button; and 320 px
  without sideways scrolling (FR-005 to FR-010). Wait only for what the page shows. Give
  `tests/editor_app.py` the draft reads and the last voice call that this needs. Update the row of
  `test_overview.py` in `docs/testing.md`. Compare with the issue's images and put one screenshot
  per theme in the pull request. If #435 is in `main` by then, add its line as one more item
  function with its test; otherwise say in the pull request that #355 adds it.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes; the new steps fail without T001 and T002.

## Order

T001 → T002 → T003, one after the other. T002 uses the reads of T001, and T003 checks both cards. T001
alone is a usable increment.
