# Tasks: Console v2 Overview - Live now

After approval, merge `main`, then run T001 → T002 → T003. Each is one commit that
leaves every check green. Paths are under `code/management/` unless they start with
`docs/`; write each task's tests first. Names, limits and states are defined in
[data-model.md](data-model.md). For every task,
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes
too.

## Phase 1: US1 and US2 — See what is running (P1, P2)

- [X] T001 [US1] Add the service to `management_app/state/live_now.py`: role check,
  names, order, one shared read and its age (FR-001, FR-002, FR-004, FR-005, FR-007).
  Build the result per [data-model.md](data-model.md): `LiveNow.rows`,
  `LiveNow.updated_at`, `LiveNow.age`, `LiveRow.channel`, `LiveRow.agent` and
  `LiveRow.community`. Reuse the check in `management_app/state/overview.py`, create the
  service in `management_app/composition.py` for v2 only, and allow `live.read` in
  `management_app/observability.py`, logged when the outcome changes (FR-008). Cover in
  `tests/unit/test_live_now.py`: zero, two and five conversations; no community; a
  removed agent and community; a failed read and failed names before and after 30
  seconds; no client; 50 callers and a cancelled one with one read; an editor, a tester
  and no role; no service in the legacy shell; and a result that holds only the listed
  fields and no ID. Describe the access rule in `docs/security.md` and the event in
  `docs/runbooks/monitoring.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
  passes; the new cases fail before the change.
- [X] T002 [US1] Add the state to `management_app/state/live_now.py`, and the card and
  the timer to `management_app/components/live_now.py`. Place the card first in
  `management_app/pages/overview.py` and start the timer for v2 in
  `management_app/components/frame.py` (FR-001 to FR-005, FR-009). Extend
  `tests/editor_app.py` with a live read that tests can change and fail. Cover in
  `tests/browser/test_live_now.py`: five conversations with a running clock and no extra
  read, nothing running, failure and expiry, a hidden tab, no ID in what the browser
  receives, no card or timer in the legacy shell, and one keyboard journey through
  **Retry** in both themes, also at 320 px and with reduced motion. Describe the card
  and its states in `docs/management-frontend.md` and the tests in `docs/testing.md`.
  Compare it with the issue's images per [quickstart](quickstart.md); screenshots go to
  the pull request.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes with the new file, and the legacy page tests and
  `tests/integration/test_live_tester_access.py` pass unchanged.
- [ ] T003 [US2] Pass the live count to the Overview link in
  `management_app/components/frame.py` like the draft revision, with the 40-second limit
  (FR-004, FR-006, FR-009). `Registry.badges()` stays unchanged. Cover in
  `tests/browser/test_live_now.py` on another page: "Overview, 3 live", the 30-second
  refresh, and no badge at zero, after a failure and in the legacy shell. Describe the
  badge in `docs/management-frontend.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  passes, including the unchanged badge tests in `tests/unit/test_frame_components.py`.
