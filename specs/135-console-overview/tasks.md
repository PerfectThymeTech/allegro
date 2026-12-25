# Tasks: Console v2 Overview

After approval, run T001 → T002 → T003. Each is one commit that leaves every
check green. Paths are under `code/management/`; write each task's tests first.

## Phase 1: US1 — See what is live and what answers (P1)

- [X] T001 [US1] Add `health_rows` to `management_app/state/status.py` and keep its
  result and check time in `StatusState` per [the states](data-model.md) (FR-003),
  with cases in `tests/unit/test_status_state.py` for all five states, their
  precedence, the 72-hour boundary, no recorded call and no secret or full URL.
  The Status page output stays the same.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
  passes; the new cases fail before the change.
- [X] T002 [US1] Give four-column grids one column at 768 px and below in
  `management_app/components/display.py`, and add the "time today, otherwise date"
  mode to `management_app/components/time_display.py` (FR-003, FR-005), extending
  `tests/browser/test_display.py`. Update the `card_grid` text in
  `docs/management-frontend.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes with the grid and time cases.
- [X] T003 [US1] Add `management_app/components/service_health.py`,
  `management_app/state/overview.py` and `management_app/pages/overview.py`, and
  bind them for v2 in `management_app/page_registry.py` (FR-001 to FR-005). The
  live revision comes from a role-checked reader wired in
  `management_app/composition.py` and `tests/editor_app.py`; prove in
  `tests/unit/test_overview_state.py` that an editor and a tester get exactly its two
  values and that a session with neither role is refused. Cover
  the five [scenarios](spec.md#user-story-1---see-what-is-live-and-what-answers-priority-p1),
  nothing live, a slow revision and one keyboard journey (Refresh, failure,
  Retry) in both themes in `tests/browser/test_overview.py`; replace the v2
  welcome-card checks in `tests/browser/test_frame.py`. Describe the page in
  `docs/management-frontend.md` and `docs/testing.md`, and the access rule in
  `docs/security.md`. Compare it with the
  issue's images in both themes per [quickstart](quickstart.md).
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes with `tests/browser/test_overview.py`, and the legacy page tests and
  `tests/integration/test_live_tester_access.py` pass unchanged.
