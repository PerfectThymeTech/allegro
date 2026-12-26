# Tasks: Console v2 Conversations - list

After approval, run T001 → T002 → T003 → T004 → T005. Each is one commit that leaves
every check green, with its tests written first. Paths are under `code/management/`
unless they start with `docs/`. Merge `main` before T001 and before the last push.
Commands and expected results are in [quickstart](quickstart.md).

## Phase 1: US1 — Look back at conversations (P1)

Independent test: the page lists the last 24 hours with 0, 3 and 1,050 conversations and
recovers from a failed read.

- [X] T001 [US1] Add the service and page state in `management_app/state/conversations.py`:
  role check, rows and number for one fixed period, names per starting revision, paging to
  1,000 rows, one load at a time, **Retry**, and **Clear filters** to the last 30 days, per
  [Reads](plan.md#reads) and `data-model.md` `Row.Start`, `Row.Channel`, `Row.Length`,
  `Row.Agents`, `Row.Agents incomplete` and `Row.Outcome` (FR-002 to FR-005, FR-008, FR-010,
  FR-012). Reuse the role check from `management_app/state/overview.py`, connect the service
  in `management_app/composition.py` for v2 only, and add the `conversations.read` event of
  `data-model.md` to `management_app/observability.py` (FR-013). Cover in
  `tests/unit/test_conversations_state.py`: 1,050 conversations without repeats or gaps
  while new ones start, the same period for rows and number, a failed read of each, a failed
  **Show 50 more**, an older revision read only once, an unknown agent, a refused handover,
  a renamed Welcome agent, a reopened conversation, an incomplete record that returned to an
  earlier agent, running and incomplete results, both empty states, a missing record client,
  editor, tester, no role and a role lost between two reads, no service in the legacy
  composition, and no id or content in the browser state or the logs.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_conversations_state.py
  tests/unit/test_overview_state.py tests/unit/test_observability.py` passes; the new cases
  fail before the change.
- [X] T002 [US1] Add `management_app/pages/conversations.py` with the privacy line, table,
  number, **Show 50 more**, **Clear filters**, **Retry**, the limit text and the states of
  `data-model.md` *Page state*, and bind it for editors and testers before Releases in
  `management_app/page_registry.py` (FR-001 to FR-004, FR-008, FR-010, FR-011, FR-014).
  Connect synthetic records in `tests/editor_app.py`, start
  `tests/browser/test_conversations.py` with rows, the agents' tooltip and names for a
  screen reader, **Show 50 more** and **Retry**, and update the tests that pin the v2 page
  list. Describe the page in `docs/management-frontend.md` and `docs/testing.md`, and the
  testers' access and its control in `docs/security.md`.
  Check: `uv run --no-sync python -m pytest -q tests/browser/test_conversations.py
  tests/browser/test_frame.py` and `ci.py quick` and `check` pass; legacy page tests pass
  unchanged, and `tests/integration/test_live_tester_access.py` passes with only the new page
  added to the testers' navigation.

## Phase 2: US2 — Find certain conversations (P1)

Independent test: combined filters and each kind of search give the expected rows and
number.

- [X] T003 [US2] Add filters, search and their options to
  `management_app/state/conversations.py` per `data-model.md` `Filter.Channel`,
  `Filter.Outcome`, `Filter.Community`, `Filter.Revision`, `Filter.Time` and `Filter.Search`
  (FR-006 to FR-010, FR-012, FR-013). Extend `tests/unit/test_conversations_state.py` with
  combined filters, the same filters for rows and number, a filter change during a read, an
  id beside other filters and after its removal, an id that isn't found, text that matches
  nothing, a refused option position, a chosen option that a newer revision lacks, **Clear
  filters** for every choice, and no search text, id or filter value in the logs.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_conversations_state.py`
  passes; the new cases fail before the change.
- [X] T004 [US2] Add the row with the search field and filters, and the note that filters aren't
  applied while an id is searched, to `management_app/pages/conversations.py` (FR-006,
  FR-007, FR-009, FR-010, FR-014). Extend `tests/browser/test_conversations.py` to one
  keyboard journey in both themes with axe: search, filters, another page and back, **Show
  50 more**, an empty result, **Clear filters** and **Retry**, with no overflow of the page
  at 320 px. Complete the page's section in `docs/management-frontend.md`. Compare the page
  with the issue's images.
  Check: `uv run --no-sync python -m pytest -q tests/browser/test_conversations.py` and
  `ci.py check` pass, and CI runs `ci.py test`.

## Phase 3: US3 — Come from the Overview (P3)

Independent test: **Open conversations** on the Live now card opens the page.

- [X] T005 [US3] Merge `main`. If it has the Live now card (#147), add **Open
  conversations** to it in `management_app/pages/overview.py` or the card's own module, with
  a case in `tests/browser/test_overview.py` and a line in `docs/management-frontend.md`
  (FR-015). If not, change no code and record in the ledger history and the pull request
  that the button stays out.
  Check: `uv run --no-sync python -m pytest -q tests/browser/test_overview.py` passes; with
  the card, its new case opens the page.

## Order

T002 needs T001, T003 needs T001, and T004 needs T002 and T003. T005 comes last because the
card may arrive on `main` in the meantime. No task runs in parallel: they share the state
and page modules. US1 alone is already useful.

## Phase 4: Convergence

- [X] T006 Add the `conversations.read` event with its fields to the table of *Frontend and
  Status Events* in `docs/runbooks/monitoring.md` and say when to read it, per Constitution
  VII (missing). Check: `ci.py check` passes and the fields match
  `management_app/observability.py`. Record the result in the ledger history.
