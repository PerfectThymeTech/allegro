# Implementation Plan: Calls and their sound stay on time when the database is slower

**Branch**: `copilot/fix-sound-piling-issue` | **Date**: 2027-01-02 | **Spec**: [#762](spec.md)

## Summary

The admission service keeps the newest state that the store confirmed and lets sound use it at once. A
read next to the sound keeps it fresh. The silence clock is written next to the conversation, and the
changes of one copy wait for each other instead of colliding.

Rationale: This follows the three causes of the issue and [the notes of @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8308307179). It stays small because #767 gives each call a record of its own later.

Checks: The regression in quickstart.md fails before the fix and passes after it, the other new tests and the tests of feature 709 pass, and the repository check, the docs check and Project checks pass.

Impact: Five calls hold with a slower database, and their sound is on time. In exchange, a check may act on a confirmed state of up to 5 seconds without asking first, and one hanging write can hold up the other changes of its copy. Messages, settings and the form of the stored record stay as they are.

Rollout: With the next normal deployment of the runtime, first to `int`. There is no setting and no migration, and old and new versions can run side by side, because every write still fails if the record has changed since it was read.

Success and failure checks: After the deployment, hold five calls in `int`. It succeeds if none ends with `authority_unavailable` or `playback_credit_exhausted` while the store answers. It fails if a call ends as silent although the caller spoke, or goes on more than about 6 seconds after a withdrawal.

Recovery: Revert the change or deploy the version before it. Nothing stored has to be restored.

Evidence: {"track":"high-risk","reason":"intentChanged, security","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","impact","rollout","success and failure checks","recovery","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, ruff and mypy through `ci.py`. No new
dependency, setting, stored field or message. All product code is in
`code/backend/src/caller_runtime/services/admission.py`.

## Design

1. **The newest state wins (FR-002, FR-003).** Every read and every confirmed write offers its state. It
   replaces the known one if its `utcHighWater` is later. If both are equal, a write counts from its end
   and a read from its start, and the later one wins. With an equal time, a written state also only
   replaces the state that it started from (same ETag); any other one is a later state of another copy (Q4). The age of a state counts from when the store was
   asked. The counter `_writes` is dropped, so a write that is going on no longer makes the state unusable.
2. **Sound doesn't wait (FR-001, FR-008).** `check_media` and `check_output` use the known state at once
   while it is younger than 5 seconds. If it is older than 0.5 seconds, one read with a limit of 1 second
   starts next to them, and a failed one is tried again after 0.5 seconds. Only without a known state do
   they wait for that read. Text and the checks around a tool call use the same two functions.
3. **One change at a time (FR-007, FR-009).** All changes of a copy take turns through one lock. Waiting
   counts toward the time limit of the change. The first attempt starts from the known state. After a
   confirmed write, the written state counts and isn't read again. After a conflict, the next attempt
   reads the store, as today. If the answer of a write is missing, the store is still asked what happened.
   The sweep keeps its turn for 10 seconds at most, with one limit for all its steps (Q5). What is left
   over is released by the next sweep.
4. **The silence clock (FR-004 to FR-006).** `user_activity` and `renew_idle` check the call with the
   known state, remember the time of the activity and return. Next to them, one write with a limit of
   1 second stores it, at most every 2 seconds for each call. After a failed write, the next activity
   tries again at once. Every check and the end for silence use the later of the stored and the
   remembered time; words at the very moment the call starts count too. In `closing` and after a fence, the
   clock stays frozen, as today. A refusal that the
   write finds ends the call with the next check.

**One difference from the issue**: the start of a call (`reserve`) takes its turn too, but still reads
first. A known state can be 5 seconds old and still show calls that another copy has ended since. A new
call would then be refused although there is room.

**Size**: the trial adds 120 lines and removes 121, with the corrections of Q4 and Q5. Comments and blank lines
count too, by `git diff --numstat`. The limit is 140, which leaves room for findings of the reviews.

## Risks

| Risk | Answer |
| --- | --- |
| A call goes on although its right was withdrawn elsewhere | The check once per second of voice calls and simulated callers stays and reads the store. Without an answer it ends the call after 5 seconds, as since feature 709. |
| A quiet text conversation notices a withdrawal later | Its first check after a pause may use a state of up to 5 seconds (Q1). The read next to it brings the refusal to the next check. Before a model or tool request, the attempt is still stored, and a write fails if the record has changed. |
| One hanging write holds up the other calls of its copy | It gives the turn back at its own limit, 10 seconds at most, and so does the whole sweep (Q5). A change that can't wait that long fails as `authority_unavailable`; the start of the closing has only 2 seconds. Today such writes run side by side and collide. |
| The remembered activity is lost when a copy stops | The call ends with its copy anyway. No other copy ends a running call because of its silence clock. |
| An older answer hides a refusal | Point 1, with a test. |

**Cost**: with five calls and the slower database, the trial reads 6.7 instead of 15.3 times and writes
2.7 instead of 4.2 times per second.

## Tests

New tests are in `code/backend/tests/integration/test_slower_database.py` and
`code/backend/tests/unit/test_admission.py`. If #753 is merged when implementation starts, the five calls
use its capacity test. Otherwise they use a smaller test with a store that is 0.1 seconds slower. CI
checks the limits of Q3 either way.

These existing tests describe what changes here. Their rules stay. Only their setup, or the waiting that
the issue removes, changes. All but the last two are in `tests/unit/test_admission.py`:

- **Three tests of feature 709**:
  - `test_the_last_confirmed_state_counts_for_less_than_five_seconds` also expects that sound waits
    0.25 seconds. That part turns into "doesn't wait". The 5 seconds stay.
  - `test_a_late_answer_of_an_older_own_write_does_not_replace_a_newer_state` overlaps two writes of one
    copy, which can't happen any more. A late read takes the place of the older write.
  - `test_a_late_answer_of_an_older_read_does_not_bring_back_a_released_slot` expects the refusal from the
    check that starts the read. It now comes with the next check.
- **Sound that waited for its read**:
  `test_media_checks_see_an_outside_authority_change_within_half_a_second`,
  `test_frame_rate_media_checks_share_one_authority_read_for_at_most_half_a_second`,
  `test_output_authority_check_is_bounded_and_terminal_generation_is_denied`.
- **The read after a write, which is gone**:
  `test_an_attempt_whose_own_time_ends_while_it_is_recorded_is_settled`,
  `test_an_attempt_cancelled_while_it_is_recorded_is_settled`,
  `test_stop_during_intent_confirmation_prevents_dispatch_without_clearing_slot`,
  `test_caller_activity_written_during_intent_confirmation_keeps_the_attempt`.
- **Changes that collide**: `test_five_calls_in_step_each_settle_and_release` needs several copies now.
- **An outage of reads only**: in `tests/integration/test_slot_release_failures.py`,
  `test_a_store_outage_ends_the_test_and_the_sweep_releases_its_slot_afterwards` lets writes through. The
  end of a call now starts from the known state, so its slot is free before the sweep runs. The outage
  must cover writes too.
- **Words stored 1 second after the last write**: in `tests/integration/test_voice_session_end.py`,
  `test_a_question_is_withheld_when_the_caller_speaks_before_it_is_sent` moves its clock by 2 seconds.

`test_slow_state_read.py` and `test_slow_state_read_limits.py` of feature 709 stay as they are.

## Constitution Check

Checked before and after the design; no violations.

- **II**: a confirmed refusal still ends the call at once, and every write still fails if the record has
  changed. New is that a check may use a state of up to 5 seconds while the store answers (Q1).
- **III**: the architecture page, the page on conversations and the scaling runbook change with the code.
  No boundary or flow between services changes, so there is no new diagram.
- **VI, VII**: all waiting is bounded, one read at a time serves the sound of all calls of a copy, and the
  log entries stay.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: Enhanced, because checks act on a remembered right. Threats, failures, cost and recovery are
  above. The owner of the runtime and its security has to review the design before the approval, so the
  approval question asks for both.
- **XI, XIII, XIV**: a person approves before any test or code in this branch. Separate agents review the
  change, and a person merges it.
- **XVI**: no new module, setting or dependency, and no more lines than before.
- **XVIII**: no prompt, instruction, tool or routing changes, so no evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/admission.py    # the four points
code/backend/tests/
├── integration/test_slower_database.py                  # new: the regression and five calls
├── integration/test_slot_release_failures.py            # the setup of one test
├── integration/test_voice_session_end.py                # the setup of one test
└── unit/test_admission.py                               # new cases, and the setup named above
docs/architecture.md, docs/conversation-endpoints.md, docs/runbooks/scaling.md
```
