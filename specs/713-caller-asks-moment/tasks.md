# Tasks: A caller who asks for a moment gets it, also when the voice stays quiet

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Stories 1 and 2 - The caller's last turn counts (P1)

**Goal**: A caller whose last turn asks for a moment has at least 60 seconds, whatever the voice says, and a new turn ends it.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce the lost moment of `FR-004` in feature 584 (here FR-001) with `code/backend/tests/integration/test_caller_asks_moment.py::test_a_caller_who_asks_for_a_moment_gets_60_seconds`; expected failure: the question comes at the idle limit of 30 seconds (`condition_not_reached`) in all three cases; fix task T002
  The new file uses the running call of `test_voice_session_end.py`, with an idle limit of 30 seconds. The cases are "One moment, I have to look for it." and "Einen Moment, ich muss nachsehen." without an answer, and "One moment." with the answer "Of course.". Each expects no question for 60 seconds, then the question with `moment` true in its log event, then the goodbye (SC-001).
  In the same commit, add `test_a_new_turn_gets_the_normal_limit` (FR-003, SC-002): "One moment.", "Of course.", "It's order twelve." and silence. The question comes at the idle limit with `moment` false. It passes before the fix and guards against a moment that never ends.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_caller_asks_moment.py`. The three cases of the first test fail because the question comes too early, and the second test passes.
- [X] T002 [US1] [US2] Fix the lost moment of `FR-004` in feature 584 (here FR-001, FR-002, FR-003, FR-004, FR-005, FR-006) in `code/backend/src/caller_runtime/services/idle_question.py` and `code/backend/src/caller_runtime/services/conversation.py`; rerun `code/backend/tests/integration/test_caller_asks_moment.py::test_a_caller_who_asks_for_a_moment_gets_60_seconds`
  Keep the caller's last turn and when Allegro spoke, add the caller's list with every phrase of the plan, and decide in `look`, as the plan describes. Update the docstrings of the module, of `caller` and of `clear`. Don't change the tests of T001.
  In `code/backend/tests/unit/test_idle_question.py`, cover with tables: every listed phrase; words that don't count, such as "Momentaufnahme", "at the moment", "im Moment" and "Können Sie nachschauen?"; and these turns: a request in the same turn, a pause without an answer, a new turn and a second request for a moment, an answer that overlaps the caller's words, words that the caller begins after Allegro interrupted them, several answers, late words, pieces "One mo" and "ment", pieces without a space between sentences, a new connection, a moment as the answer to the question, an idle limit longer than 60 seconds, a handover, and Allegro's own "One moment please, I'm checking.". The existing cases keep their expected results (SC-003).
  In `code/backend/tests/integration/test_content_privacy.py`, expect that the caller's words are forgotten at the end of the call, like Allegro's.
  Check: the command of T001 passes completely, and `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_idle_question.py tests/integration/test_voice_session_end.py tests/integration/test_content_privacy.py` passes. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Phase 2: Documentation

- [ ] T003 [US1] [US2] Describe the rule in `docs/conversation-endpoints.md` (FR-007)
  The section on the silent caller names the caller's last turn, what ends it, both lists with their names, and that a request in the same turn also gets the 60 seconds. Allegro's own words stay described as today.
  Check: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes, and the text agrees with FR-001 to FR-004.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 follows T002. Nothing runs in
parallel. Project checks must be green before merge.
