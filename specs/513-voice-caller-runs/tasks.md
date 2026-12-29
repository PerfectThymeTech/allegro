# Tasks: Console v2 · Quality: calls of voice callers in a run

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

Merge `main` before the first task and before the last push, because #492 changes neighboring
files. Each task is one pushed commit. Write its tests first and see them fail. Results go to the
ledger's history, not here.

The Quality page starts to make calls with T003 only. Until then its runs leave voice callers out, so
each push works by itself.

## Phase 1: Calls in the queue of a run (US1, US3)

**Goal**: A run can hold calls and makes them after its text conversations, one at a time.
**Independent test**: a run that is started in the service with two text and two voice callers.

- [X] T001 [US1] Move the opening and holding of a call from `code/management/management_app/services/caller_tries.py` to the new `services/caller_calls.py`, and use it in the task of `services/evaluation_runs.py` too: calls behind all text items when the start asks for them, at most 20, the order and places of the plan, and every ending of its table. Keep the call that is going on in the shared `EvaluationRuns`, so that a cancel in the same instance ends it before the storage is read, and the one lock that a cancel holds until it is stored or has failed, so that no call begins after a cancel (*Endings of a call* in the plan). Add the field in `models/evaluation_runs.py` (`data-model.md`, `CallerItem.channel`), store the times of a call (`data-model.md`, `Message.startedAt` and `Message.stoppedAt`), and give the task its voice connections in `composition.py`. `services/voice_conversation.py` and `adapters/caller_voice_client.py` stay as they are. (FR-001, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008, FR-009, FR-012, FR-013, FR-014, FR-015)
  - Tests first in `code/management/tests/integration/test_voice_calls.py` with the stand-in for the runtime: text conversations start first, also one that was put back; calls don't overlap, also when the whole task of a second instance starts during a call, which fails that call and ends it in the first instance; a call gets its two places when three text conversations end at different times, and waits for a try; at most three places are ever taken, and all are free after each ending; a full or absent runtime makes the call wait, and nothing is repeated after a word was spoken; one table for **Cancel run** with the same setup, for a cancel while the call connects, in the middle of a sentence, between two calls, with a storage whose reads and changes are slow, and from another instance with a storage that answers: the call ends within two seconds as cancelled, and no further call begins; a second table for a cancel that fails and one that is given up after 10 seconds: the call ends as an error only then, the run goes on with the next call, and it can be cancelled again; a text conversation still ends after its turn; a person who may not read the run, or who is no editor, doesn't end its call; another version that goes live ends the call as cancelled; a caller that is changed or switched off during the run is called with its version from the start; nothing is stored once an ending was seen; a refused start, a lost connection, an unexpected error and a restart fail only that call, and the next one is made; a run with only voice callers; a call on a draft names the copy in both permits and gets the same actions as a text conversation; 20 calls start and 21 are refused; only the transcript with its times is stored; known words are in no log, trace or audit record. In `tests/unit/test_evaluation_models.py`: a run stored before keeps its exact form. `tests/integration/test_caller_tries.py` and `tests/unit/test_voice_conversation.py` pass unchanged.
  - Check: `uv run --locked pytest tests/integration/test_voice_calls.py tests/integration/test_evaluation_runs.py tests/integration/test_caller_tries.py tests/integration/test_caller_runs.py tests/integration/test_live_composition.py tests/unit/test_evaluation_models.py tests/unit/test_voice_conversation.py` passes in `code/management`.

## Phase 2: Judged and readable calls (US2)

**Goal**: The result of a call counts like the one of a text caller, and its transcript can be read.
**Independent test**: a stored run with a finished call, its judges and its summary.

- [X] T002 [US2] Judge the transcript of a call and count it: `misfit` in `code/management/management_app/models/judging.py` with the new cause (`data-model.md`, `Finding.cause`), used alike in `services/judging.py` and `services/run_summary.py`, and the parts by turn and start time in `services/judging.py` and `services/run_reading.py`, which also says that the conversation was spoken. Name the new cause in words in `state/run_view.py`. The same functions also say before a run, from the stored summary of the judges, whether the call of a caller gets no verdict because of the trace. (FR-002, FR-010, FR-011, FR-012)
  - Tests first in `code/management/tests/integration/test_judging.py` and `tests/unit/test_run_summary.py`: a judge for voice and one for both channels read a call, one for text doesn't, and text conversations are judged as before; the parts are sorted by turn and by when they began, several parts of a caller in one turn all reach the judge, a turn without an answer in the middle stays, and only the caller's last words without an answer are left out; a judge that reads the trace is "Not applicable" for a call, asks no model and doesn't count, but does count for text; judging and the summary agree for every kind of judge; a caller gets no verdict because of the trace with only trace judges, also with other judges that only advise, but not with one more blocking judge that reads the transcript, and not without any trace judge. In `tests/integration/test_quality_gate.py`: only a call misses a threshold, and the run fails; a call that ended as an error counts as today; a run stored before has the same verdict.
  - Check: `uv run --locked pytest tests/integration/test_judging.py tests/integration/test_quality_gate.py tests/unit/test_run_summary.py` passes in `code/management`.

## Phase 3: Calls on the Quality page (US1, US2, US3)

**Goal**: An editor starts a run with calls, sees which results are calls, and reads them.
**Independent test**: the browser journey of the Quality page.

- [X] T003 [US1] Make the calls in runs of the Quality page through `code/management/management_app/services/quality_runs.py`, with the calls, their minutes and the limit, which is checked before a copy of the draft is made. Its cancel uses the direct way of T001. Show them in `state/quality.py`, `state/run_view.py`, `components/quality.py` and `components/run_view.py` as described under *Page* in the plan: the question before the start, the voice callers without a verdict, the number of callers to switch off, "Voice", the times and the question about cancelling. Update `docs/architecture.md` with the Mermaid flow of a run, `docs/management-frontend.md` with a link to it, and `docs/testing.md`. (FR-001, FR-002, FR-003, FR-004, FR-008, FR-011, FR-015, FR-016, FR-017)
  - Tests first in `code/management/tests/integration/test_quality_runs.py`: the numbers and minutes match what the start makes; with 21 voice callers nothing starts and no copy is made; only voice callers can start; callers with both channels are left out and named; the callers without a verdict are those whose calls get none in the finished run because of the trace; **Cancel run** ends a call within two seconds while the storage is slow; without the setting nothing starts. In `tests/integration/test_caller_runs.py`: **Run all callers** makes no call and names the voice callers that it leaves out. In `tests/unit/test_quality_state.py`: the texts of the question, of the callers without a verdict, of the limit and of "nothing to run". Extend the one journey in `tests/browser/test_quality.py` with the keyboard, both themes with axe, and 320 px: the question with a caller without a verdict, a failed call with "Voice", its transcript with times, and the question about cancelling. Correct what `tests/browser/test_callers.py` expects only where a text changed.
  - Check: `uv run --locked pytest tests/integration/test_quality_runs.py tests/integration/test_caller_runs.py tests/unit/test_quality_state.py tests/browser/test_quality.py tests/browser/test_callers.py` passes in `code/management`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Order and coverage

Tasks run in order, because each uses the one before. None can run in parallel. The first usable result is
there after T003.

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-003, FR-004, FR-015 | T001, T003 |
| FR-002 | T002, T003 |
| FR-005, FR-006, FR-007, FR-009 | T001 |
| FR-008 | T001, T003 |
| FR-010 | T002 |
| FR-011 | T002, T003 |
| FR-012 | T001, T002 |
| FR-013, FR-014 | T001 |
| FR-016, FR-017 | T003 |

## Phase 4: Gaps of the independent code review

The maintainer named these four gaps after the independent review of the code and put them inside the
approved scope, without a new approval
([comment 8170420556](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8170420556)).

- [X] T004 [US1] Name every voice caller in the question before the start that has no judge which can block a release and score a call, also one without judges or with judges only for text: `unjudged_call` in `code/management/management_app/models/judging.py`, its sentence in `state/quality.py`, and `docs/management-frontend.md`. The verdict of a run stays as it is. (FR-002)
  - Tests first: extend the table in `code/management/tests/unit/test_run_summary.py`, the texts in `tests/unit/test_quality_state.py`, and the callers whose calls end without a verdict in `tests/integration/test_quality_runs.py`.
  - Check: `uv run --locked pytest tests/unit/test_run_summary.py tests/unit/test_quality_state.py tests/integration/test_quality_runs.py tests/browser/test_quality.py` passes in `code/management`.
- [X] T005 [US1] Prove in `code/management/tests/integration/test_quality_runs.py` that the call of a run on a draft uses the draft: both permits carry the ID and the fingerprint of the frozen copy, also after the draft has changed. Correct the ledger, which says that a test proved this already. (FR-001)
  - Check: `uv run --locked pytest tests/integration/test_quality_runs.py` passes in `code/management`.
- [ ] T006 [US1] Say in `docs/management-frontend.md` that a result gets out of date only when the content of the draft changes, and when to run everything again. Say under *Roll back* in `docs/runbooks/image-publishing.md` that a run with calls has to end or be cancelled before an image without this change is deployed. (FR-012)
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.
