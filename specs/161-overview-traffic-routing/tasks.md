# Tasks: Console v2 Overview traffic and routing

After approval, merge `main` and run T001 → T002 → T003. Each is one commit that
leaves every check green. Paths are under `code/management/` unless they start with
`docs/`; write each task's tests first. For every task,
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes too.
Merge `main` again before the last push.

## Phase 1: US1 to US3 — Both cards (P2)

- [ ] T001 [US1] Move the scale, points, ticks and peak of `stacked_area` from
  `management_app/components/charts.py` to `management_app/services/area_points.py`, add
  `area_plot`, which draws the same chart and table from page state, and let
  `percentage_bars` accept rows from page state (FR-002, FR-003, FR-006, FR-012). Extend
  `tests/unit/test_charts.py` for both with values from page state, for a series at zero
  throughout and for a peak in the first and last point; the existing cases pass unchanged.
  Update the component text in `docs/management-frontend.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
  passes; the new cases fail before the change.
- [ ] T002 [US2] Add `management_app/services/overview_traffic.py` with the chart, the
  shares, the names and the role check per [data-model.md](data-model.md) (FR-002 to
  FR-007, FR-009, FR-011), and compose it for v2 in `management_app/composition.py`. Let
  `read` in `management_app/services/overview_kpis.py` also return the accepted answer of
  the current period, and adapt its caller and the reader in
  `tests/unit/test_overview_kpis_state.py`. Add the event `overview.traffic` with the
  fields in [data-model.md](data-model.md) to `management_app/observability.py` and
  `docs/runbooks/monitoring.md`. Cover in `tests/unit/test_overview_traffic.py`: the points,
  subtitles and peaks of the three ranges, with empty intervals, one channel only and
  equal peaks; one point and no conversation; channels that contradict the total; shares
  that add up to 100 with equal remainders, one row and a row at 0 %; more than four
  communities and equal counts; a deleted and a renamed community; only conversations
  that ended at routing, and one that counts in both rows; no routed conversation; a
  failed lookup and no published revision; a user without a role, and one who loses it
  during the lookup. Extend `tests/unit/test_overview_kpis.py` for the returned answer, also
  from a kept result, with an unchanged number of runtime reads. Prove in
  `tests/integration/test_live_composition.py` that only the v2 shell composes the
  service, and add the event to `tests/unit/test_observability.py`. Update the entry about
  service use in `docs/security.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
  passes; the new cases fail before the change.
- [ ] T003 [US3] Add `management_app/state/overview_traffic.py` and
  `management_app/components/overview_traffic.py` with the page state and card states in
  [data-model.md](data-model.md), let `management_app/state/overview_kpis.py` hand over each
  result and failure, and place both cards after the cards of #148 in
  `management_app/pages/overview.py` (FR-001, FR-007 to FR-013). Give
  `tests/editor_app.py` channels, communities and a fault for the names. Cover in
  `tests/unit/test_overview_traffic_state.py` a late result and a late failure of the
  earlier range, also when the range changes during the lookup or there and back, overlapping
  loads of one range where the older one succeeds or fails last, a refused user, a role lost
  during a lookup that succeeds and one that fails, with Reflex's own background state so that
  its lock counts, a failed lookup that leaves the chart, a silent refresh, and that no identifier enters the page
  state. Extend the journey in `tests/browser/test_overview_kpis.py`, in both themes: both cards
  in each range, "Show data" by keyboard and still open after a refresh, no value of the
  earlier range while loading, failure and **Retry** with its focus, a screen reader's
  names for the chart and rows, 320 px, and an unchanged number of runtime reads. The whole
  journey waits for what the page shows, never for a number of milliseconds, so replace its
  two existing waits: compare the reads after the refreshed values show, or wait for the
  count itself where a failed refresh changes nothing on the page. For the hidden page, let
  the refresh fall due, choose another range while still hidden, and count only that
  range's reads once its values show: ranges are read in turn, so an unwanted refresh would
  be counted by then. Check the refresh on return separately. Describe the cards in
  `docs/management-frontend.md`, with one sentence that a conversation handed back and ended
  at routing counts in both rows, and the tests in `docs/testing.md`. Compare the page with
  the issue's images in both themes per [quickstart](quickstart.md).
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes with the extended browser journey, and `tests/browser/test_overview.py` passes.
