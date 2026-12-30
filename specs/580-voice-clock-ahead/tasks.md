# Tasks: In a long voice call, the caller's words keep counting

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - A long call goes on (P1)

**Goal**: The caller's words count however far the voice service's clock is ahead.

**Independent test**: The regression test of T001.

- [ ] T001 [US1] Reproduce `FR-001` with `code/backend/tests/integration/test_voice_records.py::test_the_callers_words_count_when_the_voice_clock_is_far_ahead`; expected failure: the caller is asked to clarify the request instead of getting the agent's answer; fix task T002
  Add one test with the voice service's clock 60 seconds ahead and caller audio just forwarded (FR-001 to FR-004; SC-001). A request is answered by the agent and the idle limit is renewed. While Allegro speaks, later words interrupt. At the end, words without recently forwarded audio don't count. The log has exactly two `test.speech.unobserved` entries, one for each case. Change no existing test in this task.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_voice_records.py -k clock_is_far_ahead` must fail for the stated reason, not in setup. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.
- [ ] T002 [US1] Fix `FR-001` in `code/backend/src/caller_runtime/api/voice.py`; rerun `code/backend/tests/integration/test_voice_records.py::test_the_callers_words_count_when_the_voice_clock_is_far_ahead`
  Take the clock out of `observed_speech` and keep the checks of forwarded audio and of a newer transcript (FR-001 to FR-003). Use the old comparison only for the log, once per call for each of the two cases (FR-004). Correct the code comment and the `test.speech.unobserved` row in `docs/runbooks/monitoring.md`, including how the times tell the cases apart (FR-005). In `code/backend/tests/unit/test_conversation.py` extend the table test of `observed_speech` with the clock comparison and the times of the reported call (SC-002). In `code/backend/tests/integration/test_turn_timing.py` let the words that must not count in `test_a_delegated_voice_turn_runs_from_caller_stops_to_the_first_audio_of_the_answer` fail the check of forwarded audio instead of the clock.
  Check: the T001 command passes. `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_conversation.py tests/integration/test_turn_timing.py` and the `ci.py check` command of T001 pass.

## Phase 2: Verification

- [ ] T003 Verify the voice calls (FR-001 to FR-005; SC-001, SC-002): run `uv run --directory code/backend --no-sync python -m pytest -q` with the `test_voice*.py`, `test_conversation.py` and `test_answer_delivery.py` files of `code/backend/tests/integration`, `code/backend/tests/unit/test_observability.py` and `code/backend/tests/contract/test_voice_endpoint.py`. With the check of forwarded audio removed, the timing test of T002 must fail; undo that afterwards. In the pull request, name SC-003 as the check in `int` after the next deployment.
  Check: all tests pass, and Project checks are green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts, and T003 comes last. No
task runs in parallel.
