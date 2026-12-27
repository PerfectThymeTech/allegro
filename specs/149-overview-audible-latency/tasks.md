# Tasks: Console v2 Overview: audible latency

After approval, wait until #417 is in `main`, merge `main`, and run T001 → T002 → T003. Each
is one commit that leaves every check green. Paths are under `code/management/` unless they
start with `docs/`; write each task's tests first. For every task,
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes too.
Merge `main` again before the last push.

## Phase 1: US1 and US2 — The card (P2)

Independent test: the Overview with known waiting times shows the right p95, change and marks.

- [X] T001 [US1] Let `percentile_meters` in `management_app/components/charts.py` accept rows
  from page state, say "above target" instead of "over target", and put its note about the
  marker after the rows (FR-002, FR-009). Extend `tests/unit/test_charts.py` with rows from page
  state, one of them without a value; adapt the wording and the order there and in
  `tests/browser/test_display.py`, and the component table in `docs/management-frontend.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes, because `quick` leaves out browser tests; the new cases fail before the change.
- [ ] T002 [US1] [US2] Add the card. `management_app/services/audible_latency.py` calculates it
  per [data-model.md](data-model.md#card), with the target from `management_app/targets.py`
  (FR-001 to FR-006); `management_app/services/overview_kpis.py` adds it to `Figures`;
  `management_app/state/overview_kpis.py` shows it per
  [data-model.md](data-model.md#page-state); `management_app/components/audible_latency.py`
  draws it; `management_app/pages/overview.py` places it after the cards of #161 (FR-008 to
  FR-010). Cover in `tests/unit/test_audible_latency.py`: 0, 19, 20, 99 and 100 turns, voice
  calls without a timed turn, only text conversations, no earlier data and 19 earlier turns,
  faster, slower and a change that rounds to zero, exactly the target and 1 ms above it. Extend
  `tests/unit/test_overview_kpis.py` for a missing `latency` in either answer, which leaves the
  other figures, and for a role lost during the read; and
  `tests/unit/test_overview_kpis_state.py` for a failed read, a missing latency alone and its
  recovery with the focus, a refused user, a late result of another range, and no number of
  turns in the page state. Give `tests/editor_app.py` latency per range and a fault that leaves
  it out. Extend the journey in `tests/browser/test_overview_kpis.py` in both themes: the card
  in each range, a mark in words, p99 without a value, failure and **Retry** with its focus, 320
  px, and an unchanged number of runtime reads; wait only for what the page shows. Describe in
  `docs/management-frontend.md` the card, which turns a range covers, the target, the minimum
  numbers of turns and the accuracy of at most 10 percent from 0.1 to 60 seconds, and the tests
  in `docs/testing.md`. In `docs/security.md`, correct the row "A user learns how much the
  service is used": it names the waiting times and says that numbers for each channel and the
  shares of communities are shown, while the counts for each community and outcome stay on the
  server (FR-011). Compare with the issue's image and put one screenshot per theme in the pull
  request.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes; the new cases fail before the change.

## Phase 2: US3 — The column (P2)

Independent test: Conversations with voice and text conversations marks only the slow ones.

- [ ] T003 [US3] Add the column **Audible p95** after Length: the text and mark of one record in
  `management_app/services/audible_latency.py`, `audible` and `slow` in `Row` of
  `management_app/state/conversations.py` per [data-model.md](data-model.md#column), the heading
  and cell in `management_app/components/audible_column.py`, and only the lines that place them
  in `management_app/pages/conversations.py` (FR-002, FR-003, FR-007 to FR-010).
  `ConversationsService.page` checks the role again after its read (FR-008). Give
  `tests/conversation_records.py` latency below and above the target. Extend
  `tests/unit/test_conversations_state.py` for a value below, at and above the target, a running
  conversation, a text conversation and a record without `latency`, and adapt its test of a
  role lost during the read of the rows, which now shows no row. Extend the keyboard journey in
  `tests/browser/test_conversations.py` for a marked value, "—" and 320 px. Describe the column
  in `docs/management-frontend.md` and `docs/testing.md`, and name the waiting time of each
  conversation in the row "A tester learns more than intended from past conversations" of
  `docs/security.md` (FR-008, FR-011). Compare with the issue's image and put one screenshot
  per theme in the pull request.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes; the new cases fail before the change.

## Order

T001 → T002 → T003, one after the other. T002 needs the component of T001, and T003 the module
of T002. T001 and T002 alone are a usable increment.
