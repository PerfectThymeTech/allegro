# Implementation Plan: In a long voice call, the caller's words keep counting

**Branch**: `copilot/fix-voice-call-request-drop` | **Date**: 2026-12-30 | **Spec**: [#580](spec.md)

## Summary

The runtime no longer compares the voice service's clock with the elapsed time to
decide whether the caller's words count. The two other checks stay: caller audio
was forwarded in the last 10 seconds, and the transcript is newer than the last one
that counted. The comparison only decides whether the log names the clock.

A trial of this design was run in a copy of the code and discarded:

| Trial | Without the repair | With the repair |
| --- | --- | --- |
| New regression test, clock 60 s ahead | fails: the caller is asked to clarify | passes, 6 of 6 runs |
| Backend tests of voice, conversation, timing and logging | not run | 701 pass, 11 fail |

All 11 failures come from two existing tests that expect the fault: nine rows of the
unit test of `observed_speech`, which the trial hadn't adapted yet, and two rows of a
timing test. With both tests adapted as described below, they pass.

Rationale: The clock moves with every text that the runtime sends, so it can't tell whether the caller spoke; the check of forwarded audio can, and it stays.

Checks: The regression test fails before the fix and passes after it, the adapted timing test fails if the 10-second check is removed, the backend tests of voice, conversation, timing and logging pass, and `ci.py check` and Project checks pass.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and FastAPI in `code/backend`; pytest with a simulated voice service. No
new dependency, setting, message, log entry or stored value.

## Design

- **The decision** (`observed_speech` in `api/voice.py`): it checks only that caller
  audio was forwarded in the last 10 seconds. `end_ms` is no longer a parameter
  (FR-001, FR-002). Its caller still compares `end_ms` with the last transcript that
  counted. Everything that follows from words that count stays as it is (FR-003).
- **The log** (`clock_far_ahead`, new, same file): the old comparison with 2 % plus
  10 seconds, under names that say what it now does. `test.speech.unobserved` keeps its
  name and three times. It's logged once per call when words didn't count, and once per
  call when they counted but the clock was far ahead (FR-004). `since_last_frame_ms`
  tells the cases apart: missing or over 10000 means that the words didn't count.
- **Regression test** (`test_voice_records.py`): one call with the clock 60 seconds
  ahead. The request is answered, the idle limit is renewed, later words interrupt.
  At the end, words without recent audio don't count. The log has one entry for each
  case, so the first doesn't hide the second.
- **Unit test** (`test_conversation.py`): the existing table gets a column for the
  clock and the times of the reported call. Its two rows with the clock far ahead now
  count. A row with old audio and the clock far ahead still doesn't.
- **Timing test** (`test_turn_timing.py`): it sends words 60 seconds ahead and expects
  them to be ignored, which is the fault. What it protects is that ignored words don't
  change the measured times. So its words now fail the check of forwarded audio instead.
- **Measured times** need no change: the start of the voice service's timeline is the
  smallest value so far, so it follows a clock that runs ahead.

| Alternative | Why not |
| --- | --- |
| Raise the limit | The gap grows with every text sent, so a longer call reaches any limit |
| Count the sent texts and correct the clock | How far each text moves it isn't known, and the clock still couldn't tell whether the caller spoke |
| Remove the comparison and its log entry | The issue asks for the log to keep saying it |
| A new log entry for the clock | One more name for operators to learn; the three times already tell the cases apart |
| One log entry for both cases | An early entry about the clock would hide words that are really ignored later |

## Constitution Check

Checked before and after the design; no violations.

- **II**: the log entry holds times only, never words. Words still count only from the
  signed-in voice service.
- **III**: the row in `docs/runbooks/monitoring.md` changes together with the fix.
- **VII**: the entry stays in the structured log and still names both cases.
- **IX**: the regression test is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any committed test or code. The change
  stays in this feature. Separate agents review it, and a person merges it.
- **XVI**: one check less in the decision, one small function for the log.
- Not affected: I, IV, V, VI, VIII, XV, XVII, XVIII.

## Project Structure

```text
code/backend/src/caller_runtime/api/voice.py          # the repair
code/backend/tests/integration/test_voice_records.py  # regression test
code/backend/tests/integration/test_turn_timing.py    # adapted
code/backend/tests/unit/test_conversation.py          # extended
docs/runbooks/monitoring.md                           # the row of the log entry
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; long calls then
break again.
