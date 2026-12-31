# Implementation Plan: The keyboard test of the comparison waits for the confirmed end

**Date**: 2026-12-31 | **Spec**: [#670](spec.md)

## Summary

The keyboard test and the voice test hold back the confirmed end of the replay, let it through
and go back only after the page has closed the connection. A new test goes back while the
confirmation is held back. See [decisions](research.md), [data](data-model.md) and
[how to verify](quickstart.md).

Rationale: The page closes the connection of the replay in the same task in which it handles the confirmed end. The stand-in between page and service sees that, so the tests get an exact signal without a change of the page, a fixed time, a retry or a new dependency.

Checks: The two tests of today fail first with the confirmation held back, and pass at the end. The new test is seen failing once. The corrected tests pass in a row with all CPUs busy, as often as SC-002 says. `ci.py check` runs the linters, type checks and repository checks, and Project checks run the complete suite in CI.

Evidence: {"track":"standard","reason":"No proven internal repair","required":["spec","ledger","scope","expected outcome","plan","rationale","checks","research","data model","quickstart","tasks","current scope"]}

## Technical Context

Python, pytest and Playwright in `code/management/tests`. The application, hosting and storage
don't change. No new language, framework or dependency.

## Design

Everything except the guide is in `code/management/tests/browser/test_test_lab_replay.py`.

1. **One helper, `HeldEnd` (FR-001, FR-002)**, for the stand-ins of the three tests:
   - It keeps the `ended` message of the second session, which is the replay, until the test lets
     it through. Each of the three tests has exactly one session before the replay.
   - It notes when the page closes a connection, and closes the side of the service then.
   - A close by the service isn't passed on, so that it can't overtake the held message.
     `test_test_lab.py` does the same already.
   - `release` waits until the message is there, checks that the page hasn't closed the
     connection yet, sends the message and waits until the page has closed it. It uses the
     existing `wait_until` with its limit of about 10 seconds.
2. **Keyboard test (FR-001, FR-003)**: its stand-in uses the helper. The test calls `release`
   right after "Replay finished.", so its checks of the comparison and "Back to session" come
   after the confirmed end.
3. **Voice test (FR-001, FR-003)**: the same, right after "Replay finished.".
4. **New test (FR-002)**: `test_going_back_before_the_replay_has_ended_focuses_the_conversation`,
   in one variant, because neither width nor theme matters. It goes back while the message is
   held, and checks the focus on the conversation and the disabled "Compare with…" with its
   reason. Then it calls `release` and checks that the button is enabled and the focus stays.
5. **Guide (FR-005)**, `docs/testing.md`: the sentence about the real page also names both
   orders.
6. **Proof (SC-001 to SC-003)**:
   - The two tests of today with the confirmation held back fail on the focus check.
   - With a temporary change of the helper that isn't committed, which drops the message, the
     keyboard test fails in `release` after its limit.
   - With a temporary change of the page that isn't committed, which leaves out the move of the
     focus to the conversation, the new test fails.
   - The rounds of SC-002 with one endless loop per CPU. The keyboard test and the new test run
     together, the voice test on its own.

The page gives up and closes the connection itself 10 seconds after it asked for the end if the
confirmation doesn't come. So the tests hold the confirmation only for a moment, and `release`
checks that the page hasn't given up yet.

If a changed test shows a fault of the application, the fault gets its own issue.

## Constitution Check

Before design: no violation. After design: no violation.

- The guide changes with the tests (III), and the failure is reproduced first (IX).
- No existing check gets weaker, and the new one is seen failing once (IX).
- A person approves before code (XI).
- Shared assets and other features' directories stay unedited (XIII).
- One helper for three tests, no new dependency and no setting (XVI).
- The early return is a keyboard path, and it's tested now (XVII).

## Project Structure

Changed: `code/management/tests/browser/test_test_lab_replay.py` and `docs/testing.md`. New:
nothing outside this directory.
