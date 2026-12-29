# Tasks: Console v2 · Judges: turn-taking check

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/stored-form.md](contracts/stored-form.md), [quickstart.md](quickstart.md)

Each task is one pushed commit. Write its tests first and see them fail. Paths are below
`code/management`. Results go to the ledger's history, not here. T003 waits for #530 and T004 for #529
on `main`. Until T003, every call is "Not applicable", so each push works by itself.

## Phase 1: The rules (US1)

- [X] T001 [US1] Add the judge type in `management_app/models/evaluation.py`, the optional stretches of a message in `models/evaluation_runs.py`, the cause `no_times` in `models/judging.py` with its words in `state/judge_try.py`, the rules in the new `services/turn_taking.py`, and decide the type in `services/judging.py` without the runtime. `services/run_reading.py` accepts it and `services/turn_judging.py` leaves it out. (FR-001, FR-003, FR-005 to FR-010, FR-012, FR-013, FR-014)
  - Tests first in `tests/unit/test_turn_taking.py`: one table of calls with fixed times, as listed in the quickstart. In `tests/unit/test_evaluation_models.py`: limits and fixed values, invalid stretches, and the unchanged form of older records. In `tests/integration/test_judging.py`: a call gets its result and asks nobody, and an older call and a text conversation are "Not applicable". In `tests/integration/test_turn_judging.py`: Test Lab doesn't ask this judge.
  - Check: these four files and `tests/unit/test_run_summary.py` pass.

## Phase 2: The Judges page (US2)

- [X] T002 [US2] Offer "Turn-taking" in **New judge** and show its limits, switch and two sentences in `management_app/state/judges.py` and `pages/judges.py`, for editors and testers, with a note in place of **Try it**. (FR-001, FR-002, FR-003, FR-004, FR-016, FR-017)
  - Tests first in `tests/unit/test_judges_state.py`: the first values, a changed limit as a new version, a refused limit that keeps the typed text, and the words a tester reads. In `tests/browser/test_judges.py`: the editor by keyboard at 320 px in both themes, and a tester without controls.
  - Check: these two files pass.

## Phase 3: The times of a call (US1)

- [ ] T003 [US1] After merging #530: measure the stretches in `management_app/services/voice_conversation.py` and store them through `services/caller_calls.py`, `services/caller_tries.py` and `services/evaluation_runs.py`. (FR-005, FR-009, FR-012, FR-014, FR-015)
  - Tests first in `tests/unit/test_voice_conversation.py`: generated audio with known pauses, an interruption, and a sentence that starts again. In `tests/integration/test_voice_calls.py`: a call of a quality run is stored with its stretches and judged, and its known words and instructions are in no log, trace or audit record.
  - Check: these two files, `tests/integration/test_caller_tries.py` and `tests/unit/test_evaluation_models.py` pass.

## Phase 4: The result and the documents (US1)

- [ ] T004 [US1] After merging #529: show the slowest answer in the dialog through `management_app/services/run_reading.py`, `state/run_view.py` and `components/run_view.py`, and describe the check in `docs/architecture.md` with its judging diagram, `docs/management-frontend.md` and the runbook `docs/runbooks/evaluation.md`. (FR-011, FR-017, FR-018)
  - Tests first in `tests/integration/test_judging.py`: the slowest answer of a call that passed and one that failed, and none for other judges. In `tests/browser/test_quality.py`: the line in the dialog.
  - Check: these two files and `ci.py check` pass.

## Requirements and tasks

| Requirement | Task |
| --- | --- |
| FR-001, FR-003 | T001, T002 |
| FR-002, FR-004, FR-016 | T002 |
| FR-005, FR-009, FR-012, FR-014 | T001, T003 |
| FR-006, FR-007, FR-008, FR-010, FR-013 | T001 |
| FR-011, FR-018 | T004 |
| FR-015 | T003 |
| FR-017 | T002, T004 |
