# Tasks: The state of the draft no longer shows above the page title

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root, one at a time. The browser tests need
`uv run --project code/tools --locked python code/tools/scripts/ci.py frontend` once
first. Record observed results in the ledger, not here.

## Phase 1: User Story 1 - No stray text on the page (P2)

**Goal**: The state of the draft shows only in the header, and "Loading" isn't seen.

**Independent test**: The two tests of T001.

- [X] T001 [US1] Reproduce `FR-006` with `code/management/tests/browser/test_drafts.py::test_the_draft_state_shows_only_in_the_header`; expected failure: the state of the draft above the title is larger than 1 by 1 pixel; fix task T002
  FR-006 is the requirement of spec 129 that this repair restores. Write one test for each text (FR-001 to FR-003; SC-001 to SC-003). The named test measures the distance from the header to the title on Channels in windows 1440, 950 and 320 pixels wide, saves a change, and checks in both themes and all three widths: the text takes at most 1 by 1 pixel, the distance is as before, and there is exactly one status with the text. It uses its own user, so that its draft doesn't affect the other tests. In `code/management/tests/browser/test_frame.py`, add `test_loading_is_only_announced` for five pages of the old console, including Dashboard and Test, and three of the new one, in both themes and in windows 1440 and 320 pixels wide: with the session answer held, there is exactly one status named "Loading", and its text takes at most 1 by 1 pixel.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_drafts.py tests/browser/test_frame.py -k "only_in_the_header or only_announced"` must fail in every case, each because the text is larger than 1 by 1 pixel. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.
- [ ] T002 [US1] Fix `FR-006` in `code/management/management_app/components/draft_review.py`; rerun `code/management/tests/browser/test_drafts.py::test_the_draft_state_shows_only_in_the_header`
  Give both texts the class `allegro-sr-only`, here and in `code/management/management_app/components/frame.py`. Move its rule unchanged into `SR_ONLY_CSS` in `code/management/management_app/components/control_styles.py`, let `CONTROL_CSS` include it, and let the old pages without the shared styles load only this rule (FR-001 to FR-005). Change nothing else. Say in `docs/management-frontend.md`, under *Actions and form controls*, which old pages load only this rule and why. In `docs/testing.md`, add "Loading" to the row of `test_frame.py` and a row for `test_drafts.py`.
  Check: the test command of T001 passes, `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_drafts.py tests/browser/test_frame.py tests/unit/test_controls.py` passes, and the `ci.py check` command of T001 and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass. A search of `code` and `docs` for `rx-sr-only` finds nothing (SC-004). By hand, with an open draft, Channels, Agent Studio and Overview show nothing between the header and the title, in both themes and in windows 1440, 950 and 320 pixels wide. Project checks are green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts. No task runs in parallel.
