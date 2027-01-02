# Tasks: Find out how many calls one copy of the runtime can carry

**Input**: [spec](spec.md), [plan](plan.md), [contract](contracts/command.md) and [data model](data-model.md)

Run the commands from the repository root. Record observed results in the ledger, not here. "Quick
check" means `uv run --project code/tools --locked python code/tools/scripts/ci.py check`. "Test" means
`uv run --directory code/backend --no-sync python -m pytest -q` with the named files. Write the tests of
a task before its code.

At most 30 new lines of product code, all in T001, and about 600 lines for the command. If it needs
more, leave out the parts that the plan names, in its order, and say so in the pull request.

## Phase 1: The limit as a parameter

- [X] T001 Pass `max_calls` (FR-005, SC-005) from `code/backend/src/caller_runtime/composition.py` to `code/backend/src/caller_runtime/services/admission.py` and `code/backend/src/caller_runtime/services/cleanup.py`, with tests in `code/backend/tests/unit/test_admission.py`
  Tests: admission and the watch over ending calls refuse at a lower `max_calls`; a runtime made with the settings of an environment refuses the sixth call; no field of the runtime's settings reaches the parameter.
  Check: the test file, `tests/contract/test_voice_endpoint.py` and the quick check pass, and `git diff --stat` shows at most 30 new lines in `src`.

## Phase 2: User Story 1 - See how many calls one copy carries (P1)

**Goal**: One command gives the table for 5, 20, 50 and 100 calls.

**Independent test**: Run the command without Azure credentials and read the table.

- [X] T002 [US1] Write the figures, the verdict and the table (FR-004, FR-008, FR-010, SC-003) in `code/backend/tests/load/capacity/report.py`, with tests in `code/backend/tests/unit/test_capacity_report.py`
  Write `Result.format`, `Result.time`, `Result.commit`, `Result.computer`, `Result.limits`, `Result.stand_ins`, `Result.seconds` and `Result.steps` as data-model.md defines them.
  Write `Step.calls`, `Step.held`, `Step.processors`, `Step.memory_mb`, `Step.sound_in_ms`, `Step.sound_out_ms`, `Step.added_ms`, `Step.answers`, `Step.unanswered`, `Step.reads`, `Step.writes`, `Step.repeated_writes`, `Step.lost`, `Step.reliable` and `Step.broken` as data-model.md defines them.
  Tests: percentiles, also without a value; added time with overlapping model times, and unchanged when only the model gets slower; each limit at its value and just above it; a step without any answer, or with more than one unanswered request in ten, breaks the limit of the added time; sound that still waits at the end counts as late; a step with lost calls is marked; a lost call; a step that isn't reliable; the highest step counts only if all smaller ones are carried; the closing sentence names what broke first; the time of a read is marked as a note.
  Check: the test file and the quick check pass.
- [X] T003 [US1] Build the stand-ins and the runtime as programs (FR-001, FR-003, FR-006) in `code/backend/tests/load/capacity/peers.py` and `code/backend/tests/load/capacity/runtime.py`, with tests in `code/backend/tests/load/test_call_capacity.py`
  Follow *Design* in the plan, points 1, 2 and the command's part of 6, and *Times of the stand-ins* in research.md. Tests, with the real database client against the stand-in: a missing document, a write with an old version is refused and counted, an unknown request gets an error, and the times of reads and of slow writes have the right share with the fixed start value. In a program of its own, the raised record accepts 100 calls and refuses 101, and the record of the product still refuses six. The runtime starts against the stand-ins and reports that it's alive.
  Check: the test file and the quick check pass.
- [X] T004 [US1] Write the command with the callers (FR-001 to FR-004, FR-007, FR-010, FR-012, FR-013) in `code/backend/tests/load/capacity/__main__.py`, and the short version in `code/backend/tests/load/test_call_capacity.py`
  Follow points 3 and 5 of the plan's *Design* and the contract, without `--compare`. The short version runs the command with `--calls 5 --seconds 15`. Expect five calls held, one handover for each, every field of `Step` in the file, no identity and no words of a call in it, and the end of both programs. If the limits of the processor aren't available, the result says so. Also test the exit codes: 0 when a step isn't carried, 1 when a program doesn't start, 2 for 0 or 101 calls. Each call has a person of its own.
  Check: the test file passes in less than a minute, and the quick check passes.

## Phase 3: User Story 2 - Notice that it got worse (P2)

**Goal**: The command shows old values next to new ones.

**Independent test**: The comparison with a slower database in quickstart.md.

- [X] T005 [US2] Add `--compare` (FR-009) to `code/backend/tests/load/capacity/__main__.py` and `code/backend/tests/load/capacity/report.py`, with tests in `code/backend/tests/unit/test_capacity_report.py`
  Tests: old and new value of each column, a step that only one file has, the warning for another computer or other limits, no failure when a value got worse, exit code 2 for a missing file, broken JSON or another `format`.
  Check: the test file and the quick check pass, and step 3 of quickstart.md shows a longer added time.

## Phase 4: User Story 3 - Keep the measurement working (P3)

**Goal**: CI notices when the command or a call breaks.

**Independent test**: The time of the short version in the job `runtime`.

- [X] T006 [US3] Prove the failures (FR-012 and the edge cases) in `code/backend/tests/load/test_call_capacity.py` and describe the command in `docs/testing.md`
  Tests: a refused call and a call that ends too early each appear in the result with the reason, and the assertion of the short version names it; a runtime that stops answering ends the step after its time limit. They use a small local server instead of the runtime and short limits, so they take seconds and the five calls stay the only real run. One more test stops the command while it starts, and neither program is left.
  Check: the test file passes in less than a minute. The quick check and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass; the docs check needs Chromium from `ci.py frontend`, otherwise Project checks runs it.

## Phase 5: The first results

- [X] T007 Measure and describe the result (FR-002, FR-011, SC-001, SC-002) in `docs/capacity.md`
  Run step 2 of quickstart.md on a computer that does nothing else. Add the table, the computer, the limits, how to run the command, what it can't show, why 99 % of the added time includes the pause after a handover, why a step with lost calls can look faster than a smaller one, one sentence on what breaks first, and a short list of what to change first. Each entry of that list names the numbers that support it.
  Check: the run took at most 15 minutes, the table has the four steps and matches the saved file, and `verify_docs.py` passes as in T006.
- [X] T008 Add a step with 10 calls and a second table with two processors (FR-011) to `docs/capacity.md`
  Both come from @marvinbuss in the approval. Measure with `--calls 5 10 20 50 100`, once as in T007 and once with two processors for the runtime. That number is a constant of `code/backend/tests/load/capacity/__main__.py`, not an option; the memory stays at 1 GB, so that only one thing differs. The documentation says how to change it for a run, and one sentence says whether a larger copy carries more calls or only one core is used.
  Check: both tables have five steps, match their saved files and name their limits, and `verify_docs.py` passes as in T006.

## Dependencies and execution order

T001 to T007 in this order: T004 needs the three tasks before it, and T004 to T006 share files. T007 is
last, because every change of the command can change its numbers. User Story 1 alone (T001 to T004 and
T007) already answers the question of the issue. Project checks must be green before merge.

## Phase 6: Convergence

Tests only: the command and the product code stay as they are, so the measured results stay valid.

- [X] T009 Prove in `code/backend/tests/load/test_call_capacity.py` that the stand-ins for the models are as slow as in `int` and that the slower options reach them per FR-006 (partial)
  Check: the tests pass, and fail in a copy where the stand-ins answer at once or ignore the options. Record the result in the ledger.
- [X] T010 Prove in `code/backend/tests/load/test_call_capacity.py` that the runtime gets half a processor and 1 GB where the computer can limit it per FR-007 (partial)
  Check: the tests pass, and fail in a copy without the limits. Record the result in the ledger.
- [X] T011 Prove in `code/backend/tests/load/test_call_capacity.py` that sound which still waits at the end counts with its delay so far per FR-004 (partial)
  Check: the test passes, and fails in a copy that leaves this sound out. The whole file still takes less than a minute, and the quick check passes. Record the result in the ledger.

## Phase 7: Convergence

Tests only, like phase 6.

- [X] T012 Prove in `code/backend/tests/load/test_call_capacity.py` that the command without options runs 5, 20, 50 and 100 calls for two minutes each, also after a step that isn't carried, per FR-002 and US1/AC6 (partial)
  Check: the test passes, and fails in a copy with other steps, another time or a command that stops after such a step. Record the result in the ledger.
- [X] T013 Prove in `code/backend/tests/load/test_call_capacity.py` that the runtime of the command accepts the number of calls of its step, in its argument and in the stored record, per FR-005 (partial)
  Check: the test passes, and fails in a copy where one of the two stays at five. Record the result in the ledger.
- [ ] T014 Prove in `code/backend/tests/load/test_call_capacity.py` that a saved result names the version of the code, the computer and the times of the stand-ins, also one made slower on purpose, per FR-010 (partial)
  Check: the test passes, and fails in a copy where one of the four is missing. Record the result in the ledger.
- [ ] T015 Prove in `code/backend/tests/load/test_call_capacity.py` that only sound of the measured time counts, that a request without an answer counts, and that late callers or stand-ins make a step unreliable, per FR-004 and plan: figures (partial)
  Check: the tests pass, and each fails in a copy where its value is left out or not limited. Record the result in the ledger.
