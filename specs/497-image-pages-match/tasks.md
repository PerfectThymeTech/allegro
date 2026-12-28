# Tasks: The pages in the image match the running console

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. Merge `main` before T001 and before the last push. The issue
asks for one or two tasks, so T002 covers both stories.

## Phase 1: User Story 1 - The notice only after a real update (P1)

**Goal**: The live console recognizes the pages of its own image.

**Independent test**: The regression of T001 for each selection.

- [X] T001 [US1] Reproduce FR-001 with `code/tools/tests/test_management_image.py::test_the_pages_of_the_image_connect_as_the_same_version`; expected failure: the server reports `state_mismatch` for the image's own page in the legacy look and in v2; fix task T002
  Add only this test and what it needs in the existing probe, for `legacy` and `v2`. After the sign-in, the probe reads `stateSchema` from the served files, connects once with it and once with zeros, and compares it with `_to_frontend_schema()` of the live app (FR-005, SC-001). Check the connection first, so v2 fails for the reported reason. The probe does this only for the new test, so the existing tests don't fail with it.
  Check: `CALLER_IMAGE_TESTS=1 uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_management_image.py -k connect_as_the_same_version` (from `code/tools/scripts/test_images.py`) fails for both selections with `state_mismatch`. The other tests of the file still pass.

## Phase 2: User Stories 1 and 2 - Matching pages, also with drafts (P1)

**Goal**: No false notice, and the pages with drafts are served when drafts are on.

**Independent test**: The regression passes for `legacy`, `v2` and `v2-drafts`.

- [X] T002 [US2] Fix FR-001 in `code/management/management_app/reflex_security.py` and `code/management/management_app/management_app.py`, and add the pages with drafts; rerun `code/tools/tests/test_management_image.py::test_the_pages_of_the_image_connect_as_the_same_version`
  First part: `ProtectedReflexBoundary` sets the app's registration context for each call, `editor_asgi` passes it, and `export_app` imports `management_app.live` (FR-001, FR-002). Adapt the one test in `code/management/tests/unit/test_security.py` that builds the boundary itself.
  Second part, needs #483 on `main`: the `v2-drafts` export in `management_app.py`, `code/management/management_app/frontend_export.py` and `code/management/Dockerfile`; one helper for the name of the selection in `code/management/management_app/start.py`, used by the preparation and by both checks (FR-003, FR-004). First add the failing tests in their own commit, and record a new failing run of the regression, because the evidence compares the whole test file: the third selection in the image test, with **Save draft** in the script of its Studio page and not in that of `v2`, a start with drafts on for only one step, a start with a damaged file in the third set, and in `code/management/tests/unit/test_start.py` the choice for v2 and for the legacy look with drafts on. Update `docs/containers.md` and `docs/runbooks/application-live-mode.md` (FR-007).
  If #483 isn't on `main` yet, push the first part alone and leave this task open until the second part is done.
  Check: the T001 command passes for all three selections, and so does the whole file. From `code/management`, `uv run --locked python -m pytest -q tests/unit/test_start.py tests/unit/test_security.py tests/contract/test_entrypoint.py tests/integration/test_management_composition.py tests/integration/test_console_protections.py` passes. The diff changes no page, state or setting (FR-006). `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Order

T001, then T002. Nothing runs in parallel.
