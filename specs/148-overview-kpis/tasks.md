# Tasks: Console v2 Overview KPIs and time range

After approval, merge `main` and run T001 → T002 → T003. Each is one commit that
leaves every check green. Paths are under `code/management/` unless they start with
`docs/`; write each task's tests first. For every task,
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes too.

## Phase 1: US1 and US2 — Conversations, resolved share and time range (P2)

- [X] T001 [US1] Add `management_app/services/overview_kpis.py` with the periods, the
  accepted answers, the figures and the shared reader per [data-model.md](data-model.md)
  (FR-002 to FR-006, FR-008 to FR-010, FR-012), and compose the reader for v2 in
  `management_app/composition.py`. Make the role check in
  `management_app/state/overview.py` callable for it, and add the event
  `overview.kpis` with the fields in [data-model.md](data-model.md) to
  `management_app/observability.py` and `docs/runbooks/monitoring.md`. Cover in
  `tests/unit/test_overview_kpis.py`: the three periods and their comparison just
  before, at and after midnight UTC; no conversations, none ended, no earlier data and
  rounding to zero; the line's text for a rising, a falling and a flat line and for one
  point; incomplete, missing and contradicting intervals; one read for many
  callers at once and within 60 seconds, never more than two requests when all three
  ranges are asked at once, a new read after a failure, one that goes on when a caller
  leaves, and the time a kept result stays valid; a user without a role, also with a
  kept result, and an unknown range, both without a read; and a missing record client.
  Prove in `tests/integration/test_live_composition.py` that only the v2 shell composes
  the reader. Add the event to the samples in `tests/unit/test_observability.py`.
  Describe the access rule in `docs/security.md`, and in
  `docs/runbooks/conversation-records.md` that both record lifetimes must be at least 14
  days for the 7-day comparison.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
  passes; the new cases fail before the change.
- [ ] T002 [US1] Extend `kpi_card` and `KpiDelta` in
  `management_app/components/display.py` with a neutral change, "no change" and a
  full-width line, and `sparkline` in `management_app/components/charts.py` with a line
  and its text calculated on the server (FR-003 to FR-006, FR-011). Extend
  `tests/unit/test_display.py` and `tests/unit/test_charts.py` for the neutral change, a
  line with one point and the given text; the existing cases pass unchanged. Update the
  component text in `docs/management-frontend.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
  passes; the new cases fail before the change.
- [ ] T003 [US2] Add `management_app/state/overview_kpis.py` with
  `OverviewKpiState.range` and the page state in [data-model.md](data-model.md), and
  `management_app/components/overview_kpis.py`. Let `Interval` in
  `management_app/components/configuration_graph.py` tick only while the page is
  visible, and at once when an overdue page becomes visible. Place the range and both
  cards in `management_app/pages/overview.py` (FR-001 to FR-012). Give
  `tests/editor_app.py` the reader over controlled aggregate answers for each range, and a
  fault for them that delays or fails a read. Cover in
  `tests/unit/test_overview_kpis_state.py` a late result and a late failure of the
  earlier range, a refused user, a refused range and an unavailable reader. Add
  `tests/browser/test_overview_kpis.py` with one keyboard journey in both themes: open, change the range, visit another page and return, failure, **Retry**;
  it also checks the announcements, the refresh of a visible page, none while hidden, one
  when it is visible again, and 320 px. In `tests/browser/test_overview.py` look for the
  **Retry** of Service health inside that section, because the cards have their own. Describe
  the cards, the three ranges, the 14 days and what "Resolved" means in
  `docs/management-frontend.md`, and the tests in `docs/testing.md`. Compare the page with
  the issue's images in both themes per [quickstart](quickstart.md).
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes with the new browser journey, and `tests/browser/test_overview.py` passes.
