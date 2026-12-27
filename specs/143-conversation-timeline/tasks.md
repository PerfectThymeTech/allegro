# Tasks: Console v2 Conversations - detail timeline

After approval, run T001 → T002 → T003 → T004. Each is one commit that leaves every check
green, with its tests written first. Paths are under `code/management/` unless they start
with `docs/`. Merge `main` before T001 and before the last push. Commands and expected
results are in [quickstart](quickstart.md).

## Phase 1: Fixes from the review of #366

Independent test: the Conversations page works as before, and each of the three cases
below behaves as described.

- [X] T001 Make the three [fixes](plan.md#fixes-from-the-review-of-366), one test each. In
  `management_app/state/conversations.py`, let readers of one revision wait for the same
  read (FR-016), and resolve a picked suggestion against the ones that were shown, without
  suggesting what only an older revision has (FR-017). In
  `management_app/components/table.py`, give the scroll area a name and a tab stop (FR-015)
  and describe it in `docs/management-frontend.md`. Cover in
  `tests/unit/test_conversations_state.py`: two readers at the same moment, also when the
  first one leaves, and a pick from a list that was refreshed since. Cover in
  `tests/browser/test_conversations.py`: at 320 px the keyboard reaches the last column.
  Adjust the browser tests that find a table's region by a name that is no longer unique,
  and the grid's keyboard journeys in `tests/browser/test_display.py`, which now pass the
  new tab stop in both directions.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_conversations_state.py
  tests/unit/test_display.py tests/browser/test_conversations.py
  tests/browser/test_display.py tests/browser/test_datasets.py` passes; the new cases fail
  before the change.

## Phase 2: US1 — See what happened (P1)

Independent test: conversations with a tool timeout, a refused handover, a failed turn, no
timing, a running one and one that was cut off show the timeline of their record.

- [ ] T002 [US1] Add `management_app/state/conversation_timeline.py`, which turns a record
  and names into `data-model.md` `Panel.Start and length`, `Panel.Channel`, `Panel.p50,
  p95`, `Panel.Interrupts, Tools` and `Panel.Entries`, with `Entry.Time`, `Entry.Title`,
  `Entry.Detail` and `Entry.Tone` for each event (FR-002 to FR-008). Add `detail` to the
  service in `management_app/state/conversations.py`: role check, one record, community,
  agent and tool names of its starting revision, and a result for a record that is gone
  (FR-008, FR-010, FR-012). Add the `conversations.detail` event of `data-model.md` to
  `management_app/observability.py` and to the table in `docs/runbooks/monitoring.md`
  (FR-013). Cover the order, refused and failed events, and running, cut-off and continued
  records in `tests/unit/test_conversation_timeline.py`, as listed in
  [research](research.md#what-the-tests-prove). Cover in
  `tests/unit/test_conversations_state.py`: editor, tester and no role, a record that is
  gone, a failed read, that the result holds only what the panel shows, and no id in the
  logs. Extend the synthetic records in `tests/conversation_records.py` for this.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_conversation_timeline.py
  tests/unit/test_conversations_state.py tests/unit/test_observability.py` passes; the new
  cases fail before the change.
- [ ] T003 [US1] Add the selection and its read in
  `management_app/state/conversation_panel.py` and the drawing in
  `management_app/components/conversation_panel.py`, per [Layout and Accessible
  use](plan.md#technical-context), [Reads](plan.md#reads) and `data-model.md` *Panel state*
  (FR-001, FR-002, FR-010 to FR-012, FR-014). In `management_app/state/conversations.py`
  keep the ids of the shown rows on the server, under row keys that are never used twice,
  and mark the selection again after a load. In `management_app/pages/conversations.py`
  make the rows selectable, place the panel and drop the tab stop of the agents' list. Add
  the two tones to `management_app/components/display.py`. Cover in
  `tests/unit/test_conversations_state.py`: quick selections with a late answer, a
  selection that a filter removes and one that stays, **Retry**, reading a selected row
  again, a key that isn't in the table or belongs to a replaced row, a role lost between
  two selections, which leaves no id in the browser state, and that this state otherwise
  holds only what the panel shows and the selected id. Update
  `tests/browser/test_conversations.py` and the synthetic records in
  `tests/editor_app.py`. Describe the panel in `docs/management-frontend.md`, and what
  testers newly see with its control in `docs/security.md`.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_conversations_state.py
  tests/browser/test_conversations.py tests/browser/test_display.py` and `ci.py quick` and
  `check` pass; the new cases fail before the change.

US3's rules for quick selections and failed reads belong to T003, because a selection
isn't correct without them.

## Phase 3: US2 — Report a conversation (P2)

Independent test: the id is copied and confirmed, or shown if the browser refuses.

- [ ] T004 [US2] Add **Copy id** to `management_app/components/conversation_panel.py` and
  `management_app/state/conversation_panel.py`, offered only when the browser has the id
  (FR-009, FR-010). Extend
  `tests/browser/test_conversations.py` to one keyboard journey in both themes with axe:
  select a row, keep the focus in the table, read the timeline as an ordered list, one
  message from the page for the selection, **Retry** after a failed read with the focus in
  the panel, a record that is gone, and **Copy id** allowed and refused, with the panel
  after the table and no overflow of the page at 320 px (FR-001, FR-010, FR-014). The tests
  wait for what the page shows, never for a time. Complete `docs/management-frontend.md`
  and `docs/testing.md`. Compare the page with the issue's images.
  Check: `uv run --no-sync python -m pytest -q tests/browser/test_conversations.py` and
  `ci.py check` pass, and CI runs `ci.py test`.

## Order

T002 and T003 need T001, because they change the same modules. T003 needs T002, and T004
needs T003. No task runs in parallel. T001 is useful alone, and US1 without **Copy id**.
