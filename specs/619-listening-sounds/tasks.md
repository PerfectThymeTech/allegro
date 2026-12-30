# Tasks: A listening sound counts the same for Allegro and the caller

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Each check comes from [quickstart.md](quickstart.md).

## Phase 1: User Stories 1 and 2 - One rule for both sides (P2)

**Goal**: A listening sound of either side counts neither as an answer nor as a turn, in
the judge, the slowest answer and the response time.

**Independent test**: Calls with fixed times in the tables of both test files.

- [X] T001 [US1] [US2] Reproduce `specs/581-caller-talks-over/spec.md#FR-007` with `code/management/tests/unit/test_run_figures.py::test_listening_sounds_are_neither_answers_nor_turns`; expected failure: the caller's sound over the answer adds a wait of 7.4 seconds; fix task T002
  A new table of calls with words and stretches, one row per case, each with the waits of `turn_waits`: the caller's "Mm-hmm." over an answer after 0.5 seconds gives only 500 (FR-004, SC-001); Allegro's "Mm-hmm." within the caller's sentence gives 1000; Allegro's "Mm-hmm." across the end of the turn gives 5000; "Mm-hmm. Friday." in one part gives 500 (FR-003, SC-002). As today: "Okay." after the end of an answer is a turn, Allegro's "Mm-hmm." after the caller has stopped is an answer, only "Okay." across the end gives no wait, and the caller's sound counts in a call without stretches (SC-003). The rows of today stay unchanged.
  In `code/management/tests/unit/test_turn_taking.py`, add rows to the table of `test_a_call_passes_or_names_its_first_broken_limit`, each with verdict and slowest answer: Allegro's "Mm-hmm." within the caller's sentence passes with 1000; the same from 3.4 to 4.4 seconds, while the caller speaks from 2 to 3.6 and again from 3.8 to 6 seconds, passes with 1000 instead of a late stop of 0.6 seconds; "Mm-hmm. Friday." in one part passes with 500; "Mm-hmm." across the end fails because the answer came after 5.0 seconds; only "Okay." across the end fails because the caller spoke again after 5.0 seconds without an answer (FR-002, FR-003, SC-002). When Allegro's "Mm-hmm." begins during an "Okay." of the caller, only Allegro's sound is left out, and the call passes. As today: "Yes." and a sound of more than one second over the caller fail.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_run_figures.py tests/unit/test_turn_taking.py` fails exactly in the new rows that don't say "as today"; all other rows pass.
- [X] T002 [US1] [US2] Fix `specs/581-caller-talks-over/spec.md#FR-007` in `code/management/management_app/services/turn_taking.py` and `code/management/management_app/services/turn_waits.py`; rerun `code/management/tests/unit/test_run_figures.py::test_listening_sounds_are_neither_answers_nor_turns`
  Give the existing rule the side as a parameter and use it for both sides in the judge, the slowest answer and `turn_waits`, as the plan describes (FR-001 to FR-004). Don't copy the rule, change its list or limits, or touch the runtime. Stored results aren't changed (FR-005). In the same commit, describe the rule for both sides and for the response time in `docs/management-frontend.md` and `docs/architecture.md`, with the sound across the end of a turn (FR-006). Don't change the tests of T001.
  Check: the T001 command passes. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be green
before merge.
