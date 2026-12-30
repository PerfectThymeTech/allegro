# Tasks: Quality shows the time to the answer and has limits for it

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md),
[event contract](contracts/turn-timing.md), [limits contract](contracts/answer-limits.md), [quickstart.md](quickstart.md)

Each task is one pushed commit. Write its tests first and see them fail for the reason that the task names.
Before each push, `<ci> check` passes (`<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`,
from `.github/copilot-instructions.md`). "Backend" and "management" checks below are
`uv run --directory code/backend --no-sync python -m pytest -q <files>` and the same with `code/management`.
Observed results go to the ledger history, never into this file.

## Phase 1: Setup

- [X] T001 Merge `origin/main` into the branch and run `<ci> prepare`, `<ci> frontend` and `<ci> check`. If #608 is merged, compare its definition of the end of `totalMs` in `code/backend/src/caller_runtime/services/turn_timing.py` with FR-001 before going on, and log the result in the ledger. Check: `<ci> check` passes and the merge leaves no conflict.

## Phase 2: Foundational

**Purpose**: The runtime sends both times, and the console accepts them.

- [X] T002 Accept the optional `firstSoundMs` in `TurnTiming` of `code/management/management_app/models/test_session.py`, following `contracts/turn-timing.md`: speech only, not above `totalMs`, none if `totalMs` is none. Tests in `code/management/tests/unit/test_turn_timing.py`: with and without the field, too large, in text mode, for an interrupted turn. Check: management `tests/unit/test_turn_timing.py` passes; before the change the event with the field is refused.
- [X] T003 Send `firstSoundMs` from `code/backend/src/caller_runtime/services/turn_timing.py` as in plan, *Design* 1, with a bounded list of the moments at which speech started. Tests in `code/backend/tests/unit/test_turn_timing.py` (one table: answer without a remark, one and several remarks, a remark that began before the caller stopped, answer before the caller stopped, interrupted turn, text mode, the 4 KiB bound) and `code/backend/tests/integration/test_turn_timing.py` (a remark after 1.9 s and an answer after 8.4 s through the voice route). Describe the field, its `null` rule and the order of deployment in `docs/conversation-endpoints.md`. Check: both backend files pass; before the change the field is missing.

## Phase 3: User Story 1 - See how long callers wait for the answer (Priority: P1) 🎯 MVP

**Goal**: A conversation shows both times, a run its values for each group.

**Independent Test**: A simulated call with a remark after 1.9 s and an answer after 8.4 s shows both times. A run with known times shows the values calculated by hand. An earlier run says "Not measured".

- [X] T004 [US1] Ask for the timing on the side of the agents in `code/management/management_app/adapters/caller_voice_client.py`, check each event with `valid_turn_timing`, and give it its turn in `code/management/management_app/services/voice_conversation.py`, with the read of at most 1 s after `stop` (plan, *Design* 2). A wrong event is dropped and logged as `test.turn_timing.dropped`, and the call goes on. Tests in `code/management/tests/unit/test_voice_conversation.py`: delegated and undelegated turns, the last answer, no event within 1 s, an event without a fitting turn, a wrong event, a hang-up, and that the caller's side doesn't ask. Update the row of `test.turn_timing.dropped` in `docs/runbooks/monitoring.md`. Check: management `tests/unit/test_voice_conversation.py tests/unit/test_voice_conversation_pauses.py` passes; before the change no time arrives.
- [X] T005 [US1] Store the times with the end of a conversation. Add `AnswerTime` to `code/management/management_app/models/evaluation_runs.py` with `AnswerTime.turn`, `AnswerTime.answer_ms`, `AnswerTime.first_sound_ms`, `AnswerTime.handover` and `AnswerTime.estimated`, and the fields `CallerItem.answers`, `CallerItem.untimed`, `TryItem.answers` and `TryItem.untimed`, all as defined in `data-model.md`. Write them in `code/management/management_app/services/caller_calls.py` and `code/management/management_app/services/caller_tries.py`. Tests in `code/management/tests/unit/test_evaluation_models.py` (each rule, and that a stored older record reads and writes unchanged), `code/management/tests/integration/test_voice_calls.py` and `code/management/tests/integration/test_caller_tries.py` (applied and refused handover, two answers in one turn, turns without a time, a text conversation has none). Say in `docs/runbooks/evaluation.md` what an older image can't read. Check: these three management files pass; before the change the fields are missing.
- [X] T006 [US1] Calculate the values of a run in the new `code/management/management_app/services/answer_times.py` and store them from `code/management/management_app/services/judging.py`. Add `AnswerGroup.count`, `AnswerGroup.half_ms`, `AnswerGroup.most_ms`, `AnswerGroup.slowest` and `AnswerGroup.slowest_ms`, and `RunFigures.answers` to `code/management/management_app/models/evaluation_runs.py`, as defined in `data-model.md`. Only finished conversations of a finished Quality run count. Tests in the new `code/management/tests/unit/test_answer_times.py` (values by hand, 0, 9 and 10 answers, equal times, estimated and missing ones, no voice calls, none for an older run) and `code/management/tests/integration/test_judging.py` (written once with the last score, damaged conversations give no values). Describe the values in `docs/architecture.md`. Check: both management files pass; before the change the figures have no such block.
- [X] T007 [US1] Show both times. In a conversation, **First sound** and **Answer** with the turn of the slowest answer (`code/management/management_app/services/run_reading.py`, `code/management/management_app/state/run_view.py`, `code/management/management_app/components/run_view.py`), and the line of the Turn-taking judge says "Longest wait for a sound". In the result of a run, the block **Time to the answer** with one row for each group, the counts and a link to the slowest conversation (`code/management/management_app/state/quality.py`, `code/management/management_app/components/quality.py`), as in plan, *Design* 7. Tests in `code/management/tests/unit/test_quality_state.py` (values, "Too few answers", "Not measured", text runs without a block), `code/management/tests/unit/test_single_run_state.py` (both times for a call of a single simulated caller) and the new `code/management/tests/browser/test_answer_times.py` (320 px, both themes, keyboard to the slowest conversation and back, axe), and the changed label in `code/management/tests/browser/test_quality.py`. Explain both times in `docs/management-frontend.md` with the Mermaid time line of one turn and its text, link it from `docs/architecture.md` and `docs/conversation-endpoints.md`, change the label in `docs/runbooks/evaluation.md`, and add the new test file to `docs/testing.md`. Check: management `tests/unit/test_quality_state.py tests/unit/test_single_run_state.py`, then `tests/browser/test_answer_times.py tests/browser/test_quality.py` pass; before the change the block is missing.

**Checkpoint**: Both times are visible. The result of no run has changed.

## Phase 4: User Story 2 - Know whether a run is fast enough (Priority: P2)

**Goal**: Editors set limits, and a run says whether it keeps them.

**Independent Test**: One run below and one above the limits, each with the block off and on, say the right sentence and have the right verdict.

- [X] T008 [US2] Read and save the limits as in `contracts/answer-limits.md`: the new `code/management/management_app/models/answer_limits.py` with `AnswerLimits.handover_half_ms`, `AnswerLimits.handover_most_ms`, `AnswerLimits.direct_half_ms`, `AnswerLimits.direct_most_ms`, `AnswerLimits.blocks` and `AnswerLimits.version` as defined in `data-model.md`, the record in `code/management/management_app/adapters/evaluation_store.py`, `limits` and `save_limits` in `code/management/management_app/services/evaluation.py`, and the audit record. Tests in the new `code/management/tests/integration/test_answer_limits.py`: suggested limits, each rule, a tester who saves, a person without a role, two editors, a missing audit record, a damaged record, a store that fails, an audit record with only numbers and references, no storage for evaluation (then there are no limits, as there is no Quality page), and that lists of callers, datasets and judges don't change. Add the threats to `docs/security.md`. Check: management `tests/integration/test_answer_limits.py tests/integration/test_evaluation.py` passes; before the change the operations are missing.
- [X] T009 [US2] Copy the limits to a run at its start as `Run.limits`, defined in `data-model.md`, in `code/management/management_app/models/evaluation_runs.py` and `code/management/management_app/services/evaluation_runs.py`. A Quality run with voice calls doesn't start if they can't be read. Other runs don't read them. Tests in `code/management/tests/integration/test_quality_runs.py` (copied, a later change has no effect, a failing store creates no run) and `code/management/tests/integration/test_evaluation_runs.py` (other runs keep their form). Check: both management files pass; before the change the run has no limits.
- [X] T010 [US2] Judge the limits in `code/management/management_app/services/answer_times.py` (`LimitResult` in `data-model.md`) and use them for the verdict in `code/management/management_app/services/run_summary.py` as in the table of plan, *Design* 5. The sentences for a failed run in `code/management/management_app/state/run_view.py`, `code/management/management_app/state/quality.py` and `code/management/management_app/state/caller_runs.py` name the missed limits. Tests in `code/management/tests/unit/test_answer_times.py` (kept, equal, missed by 1 ms, open), `code/management/tests/unit/test_run_summary.py` (the whole table, an older run, too few answers with the block on, a summary that was read before it was scored), `code/management/tests/unit/test_quality_state.py` (the sentence of a failed run with a judge, a limit or both), `code/management/tests/unit/test_callers_state.py` (the sentence of a failed run on the Simulated callers page) and `code/management/tests/integration/test_quality_gate.py` (block off changes nothing, block on refuses the release, kept limits alone don't pass). Describe the verdict in `docs/architecture.md` and `docs/runbooks/evaluation.md`. Check: these five management files pass; before the change a run with a missed limit passes.
- [X] T011 [US2] Show the sentence and the form. The block starts with the sentence of plan, *Design* 7, with the link to the slowest conversation of a missed limit, and shows which limits applied. Editors open **Set limits** in the new `code/management/management_app/state/answer_limits.py` and `code/management/management_app/components/answer_limits.py`, testers read the limits. Wire both into `code/management/management_app/state/quality.py` and `code/management/management_app/components/quality.py`. Tests in `code/management/tests/unit/test_quality_state.py` (each sentence, two decimals for a value that rounds to its limit, limits that can't be read, nothing where Quality isn't available) and `code/management/tests/browser/test_answer_times.py` (save, an error at its field, a conflict that keeps the entered values, a tester without a button, 320 px, both themes, keyboard and focus, axe). Explain limits and block in `docs/management-frontend.md`. Check: both management files pass; before the change there is no sentence and no form.

**Checkpoint**: A slow run says so, and blocks a release only if an editor wants it.

## Phase 5: User Story 3 - See whether it got slower (Priority: P3)

**Goal**: The difference to the run before stands next to each value.

**Independent Test**: Two finished runs with known times show the difference and the run that it is compared with.

- [X] T012 [US3] Compare the values. Add the query for the previous finished Quality run of the same published version to `code/management/management_app/adapters/evaluation_run_store.py` and its double `code/management/tests/evaluation_double.py`, use it for the live version and the present one for a draft in `code/management/management_app/services/quality_comparison.py`, and show the words in `code/management/management_app/state/quality.py` and `code/management/management_app/components/quality.py`. Tests in `code/management/tests/unit/test_quality_comparison.py` (slower, faster, "No change" for equal shown values, no value in the other run, no other run), `code/management/tests/integration/test_quality_runs.py` (draft, live version, never a run on somebody else's draft) and `code/management/tests/browser/test_answer_times.py` (320 px and axe with differences). Explain the comparison in `docs/management-frontend.md`. Check: these three management files pass; before the change no difference is shown.

## Phase 6: Polish

- [X] T013 Go through the automated part of `specs/602-time-to-answer/quickstart.md`, compare the result with every requirement of `specs/602-time-to-answer/spec.md`, and correct what is wrong in the files of the tasks above. Attach screenshots of the block and the form at 320 px and on a wide screen in both themes to the pull request. Merge `origin/main`. Check: all commands of the quickstart pass, and the CI check `Project checks` is green.

## Dependencies

- T001 comes first. T002 and T003 don't depend on each other. T004 needs T002, and T005 needs T004.
- User story 1: T004 → T005 → T006 → T007.
- User story 2: T008 → T009 → T010 → T011. T010 needs T006, and T011 needs T007.
- User story 3: T012 needs T007. It doesn't need user story 2, but it changes the same page as T011, so one comes after the other.
- T013 comes last.

## Parallel work

T002 and T003 are in different applications and could be done at the same time. T008 could be done next
to T004 to T006, because it shares no file with them. One agent does the tasks in their order, so no task has the
`[P]` mark.

## Strategy

User story 1 is useful alone: it shows the wait and changes no result. User story 2 adds the limits,
first as advice. User story 3 can be left out without harm to the others. If the session budget ends,
the work stops after a pushed task.

## Phase 7: Convergence

- [X] T014 Show the newest limits on Quality in whatever order the answers of a read and a save come, in `code/management/management_app/state/answer_limits.py` per FR-013 (partial). Check: `code/management/tests/unit/test_answer_limits_state.py` has a test for each order that fails first and then passes, and `<ci> check` passes. Record the results with `gates.py log`.
