# Tasks: Console v2 · Simulated callers: runs and results

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/caller-runs.md)

Each task is one pushed commit with its tests first. `main` is merged before T001 and before the last
push. Models and runtime are stand-ins in all tests, and browser tests wait for what the page shows,
never for a time. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Stories 1 to 3 — Run all callers, read the result, cancel (P1, P2)

The three stories share one engine, one counting and one module of cards, so they are built together.

- [ ] T001 [US1] Run callers as items of the existing run: the formats in `code/management/management_app/models/evaluation_runs.py` and `code/management/management_app/models/judging.py`, storage and audit records in `code/management/management_app/adapters/evaluation_run_store.py`, start, estimate and conversation in `code/management/management_app/services/evaluation_runs.py`, the shared parts moved from `code/management/management_app/services/caller_tries.py` to `code/management/management_app/services/caller_conversation.py`, what a judge reads in `code/management/management_app/services/judging.py`, and the wiring in `code/management/management_app/composition.py`. The rules of `Run.callers`, `Run.datasets`, `Run.judges`, `Run.items`, `Item.simulatedCaller`, `Item.ending`, `Item.messages`, `Item.reason`, `Message.item`, `Result.case` and `Result.simulatedCaller` are in `data-model.md` (FR-001 to FR-005, FR-007, FR-008, FR-015, FR-018 to FR-021)
  - Tests first in `code/management/tests/integration/test_evaluation_runs.py`: a run with callers, and one with cases and callers; voice and archived callers are left out; 200 conversations start and 201 don't; a second open run with callers is refused, also when two start at once; cancelling with a finished, a running and a waiting conversation, also while the running one waits for the runtime; a new live version; a restart; a caller or judge changed during the run; a message whose stored reply was lost; the limit of minutes and an unusable message; a try and a run never use more than three places; roles; no text in logs or audit records; stored dataset runs keep their exact form.
  - Tests first in `code/management/tests/integration/test_judging.py`: each caller is scored by its own judges with its summary and success criteria; a last message without an answer isn't in the request, whether it was never sent or the time was over; Correct handover doesn't apply; **Try it** neither lists nor takes a conversation of a caller; a cancelled run is scored for what has finished. The tests in `code/management/tests/integration/test_caller_tries.py` pass without a change of what they expect.
  - Check: `uv run --locked pytest tests/integration/test_evaluation_runs.py tests/integration/test_judging.py tests/integration/test_caller_tries.py tests/integration/test_live_composition.py` ([quickstart.md](quickstart.md)) passes in `code/management`.
- [ ] T002 [US2] Count what passed with one pure function in `code/management/management_app/services/run_summary.py`, and add what the page asks for in `code/management/management_app/services/caller_runs.py`, with one query for the newest runs and one for all results in `code/management/management_app/adapters/evaluation_run_store.py` and the wiring in `code/management/management_app/composition.py` (FR-002, FR-004, FR-006, FR-009 to FR-016, FR-018, FR-021). How `Judge.percentage` is rounded is in `data-model.md`
  - Tests first in `code/management/tests/unit/test_run_summary.py`, as one table of cases: passed, failed, a score of 3 and of 4, unsure, a broken conversation, a judge with an error, also while another score is missing, a missing score during and after scoring, a judge that doesn't apply, no judge that can block, exactly at and just below the threshold, cancelled and stopped runs, also with a conversation that broke before, and a run with cases and callers in which a judge that is only for cases can block.
  - Tests first in `code/management/tests/integration/test_caller_runs.py`: the latest run stays while a new one goes on; a changed total is refused, also when it is then over 200; a dataset run is neither shown nor cancelled here; an unreadable judge version gives an error and no verdict; roles. In `code/management/tests/integration/test_live_composition.py`: without the setting there is no service.
  - Check: `uv run --locked pytest tests/unit/test_run_summary.py tests/integration/test_caller_runs.py tests/integration/test_live_composition.py` ([quickstart.md](quickstart.md)) passes in `code/management`.
- [ ] T003 [US1] Add both cards and the dialog in `code/management/management_app/components/caller_runs.py` with their state in `code/management/management_app/state/caller_runs.py`, show messages with the parts of `code/management/management_app/components/caller_try.py`, place the cards and the result of each caller with a small edit in `code/management/management_app/pages/callers.py`, and describe them in `docs/management-frontend.md` (FR-001, FR-002, FR-004, FR-006, FR-007, FR-012 to FR-018, FR-021 to FR-023)
  - Tests first in `code/management/tests/unit/test_callers_state.py`: an answer that is older than the last one shown is dropped; more than 200 and no text caller give their reason; each refusal and a failed read give a message with the next step; failed conversations of different callers come first; without the setting there are no cards.
  - Tests first in `code/management/tests/browser/test_callers.py`: one journey with the keyboard in both themes, in which an editor starts a run, sees the progress change, cancels it after the question, starts another, reads its result, opens a failed conversation, closes it and has the focus back, and a tester reads all of it without controls; axe finds nothing, and nothing overlaps at 1440 and 320 px.
  - Check: `uv run --locked pytest tests/unit/test_callers_state.py tests/browser/test_callers.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 2: Documentation and proof

- [ ] T004 Describe a run with callers, its limits, model calls, storage and what counts as passed, with its diagram, under "Evaluation Module" in `docs/architecture.md`, link it from `docs/management-frontend.md`, add the new tests to `docs/testing.md`, merge `main` and run all checks (FR-003, FR-019, FR-021, FR-023)
  - Search `code/infra` and `.github` for `CALLER_EVALUATION_STORAGE`. Expected: no environment sets it.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (`docs/testing.md`) passes from the repository root, and so do the tests in [quickstart.md](quickstart.md).

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-007, SC-004 | T001, T003 |
| FR-002, FR-004, SC-005 | T001, T002, T003 |
| FR-003, FR-019 | T001, T004 |
| FR-005, FR-008, FR-020, SC-007 | T001 |
| FR-006, FR-012, FR-013, FR-014, FR-016 | T002, T003 |
| FR-009, FR-010, FR-011, SC-002 | T002 |
| FR-015, FR-018, SC-006 | T001, T002, T003 |
| FR-017, FR-022, SC-001, SC-003 | T003 |
| FR-021 | T001, T002, T003, T004 |
| FR-023 | T003, T004 |

Tasks run in order. None can run in parallel, because T002 needs the formats of T001 and T003 needs both.
