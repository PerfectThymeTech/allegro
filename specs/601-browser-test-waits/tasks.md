# Tasks: Browser tests wait for conditions, not for fixed times

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
The test files without a path are in `code/management/tests/browser/`. `<pytest>` is
`uv run --directory code/management --no-sync python -m pytest -q tests/browser/`, followed by
the file. `<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`; run
`<ci> prepare` and `<ci> frontend` once first.

`<ci> check` contains the test of T001. From T001 until T007 this test fails, and it is the only
failure allowed. Every task that changes a place of step 4 also makes the unwanted thing happen
once with a temporary change that isn't committed, and sees the test fail (SC-003).

## Phase 1: User Story 1 - A busy runner doesn't fail a test (Priority: P1)

**Goal**: Tests that wait for something go on as soon as it is there.

**Independent test**: Run the changed tests with all CPUs busy.

- [X] T001 [US1] Reproduce `FR-007` with `code/tools/tests/test_static_checks.py::test_browser_tests_explain_every_fixed_time`; expected failure: it lists the 21 fixed waits that have no sentence; fix task T007
  Step 1 of the plan. The message names the file and line of each place.
  Check: `uv run --directory code/tools --no-sync python -m pytest -q tests/test_static_checks.py -k fixed_time` fails and lists exactly the 21 places of the spec.
- [ ] T002 [US1] Use one helper for the three loops and wait for the end of the animations in `test_command_palette.py`, `test_live_now.py`, `test_theme.py` and `test_channels_page.py`, steps 2 and 3 of the plan (FR-001, FR-003, FR-004)
  `wait_until` keeps its defaults, because other files import it. Each loop keeps its limit, and `expect_asked` still compares the exact number.
  Check: `<pytest>` passes for the four files, and the test of T001 lists 17 places.

## Phase 2: User Story 2 - A test still notices what must not happen (Priority: P1)

**Goal**: A test that proves that nothing happens can't miss an unwanted event that comes late.

**Independent test**: Let the unwanted thing happen once and see the test fail.

- [ ] T003 [US2] Replace the five waits in `test_command_palette.py`, step 4 of the plan (FR-002, FR-004)
  Check: `<pytest>test_command_palette.py` passes, and the test of T001 lists 12 places.
- [ ] T004 [US2] Replace the waits in `test_live_now.py` and `test_overview.py`, step 4 of the plan (FR-002, FR-004)
  Compare the time of each request, not only their number, so that a request that comes too early is noticed.
  Check: `<pytest>` passes for both files, and the test of T001 lists 8 places.
- [ ] T005 [US2] Replace the three waits in `test_theme.py`, step 4 of the plan (FR-002, FR-004)
  The tests of this file that prove that its own checks notice a fault stay as strict as they are.
  Check: `<pytest>test_theme.py` passes, and the test of T001 lists 5 places.
- [ ] T006 [US2] Replace the waits in `test_channels_page.py`, `test_studio.py` and `test_test_lab.py`, step 4 of the plan (FR-002, FR-004)
  Check: `<pytest>` passes for the three files, and the test of T001 lists 1 place.
- [ ] T007 [US2] Fix `FR-007`: replace the last wait in `test_studio_inspector.py`, with the report of a sent answer in `code/management/tests/editor_app.py`, and add the rule to `docs/testing.md`, steps 4 to 6 of the plan (FR-002, FR-004, FR-006); rerun `code/tools/tests/test_static_checks.py::test_browser_tests_explain_every_fixed_time`
  Check: `<pytest>test_studio_inspector.py`, the command of T001, `<ci> check` and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass.

## Phase 3: User Story 1 - The proof (Priority: P1)

**Goal**: The changed tests pass however busy the machine is.

**Independent test**: Three rounds in a row with all CPUs busy.

- [ ] T008 [US1] Run the changed tests three times in a row with all CPUs busy, file by file, step 7 of the plan (FR-001, FR-002, FR-005, SC-002)
  Log the result of each file in the ledger, so that a later session continues with the next file. If a test fails, repair its wait and repeat the three rounds of this file.
  Check: the commands under "With all CPUs busy" in [quickstart](quickstart.md) pass three times for each of the eight files, and `git diff --stat origin/main...HEAD` lists no file of `code/management/management_app`.

## Dependencies and execution order

T001 to T008, one after the other: several of them change the same files, and each one checks
how many places are left. T008 needs about 50 minutes and may take more than one session.
