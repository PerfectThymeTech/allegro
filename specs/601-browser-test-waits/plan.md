# Implementation Plan: Browser tests wait for conditions, not for fixed times

**Branch**: `copilot/fix-browser-tests-fixed-time-wait` | **Date**: 2026-12-30 | **Spec**: [#601](spec.md)

## Summary

Each of the 21 fixed waits becomes a condition with an upper limit, a later event, or a step
of a clock that the test controls. One small test keeps new fixed waits out. See
[decisions](research.md), [data](data-model.md) and [how to verify](quickstart.md).

Rationale: Playwright already has everything needed: conditions with a limit, records of messages and requests, and a clock for the page. So the tests get no new dependency, no retry and no longer limit. The only shared code is the existing helper `wait_until`.

Checks: The new test in `code/tools/tests/test_static_checks.py` fails on the 21 places first and passes at the end. Each changed test that proves that nothing happens is seen failing once. The changed tests pass three times in a row under load. `ci.py check` runs the linters, type checks and repository checks, and Project checks run the complete suite in CI.

Evidence: {"track":"standard","reason":"No proven internal repair","required":["spec","ledger","scope","expected outcome","plan","rationale","checks","research","data model","quickstart","tasks","current scope"]}

## Technical Context

Python, pytest and Playwright in `code/management/tests`, and pytest in `code/tools/tests`.
The application, hosting and storage don't change. No new language, framework or dependency.

## Design

The test files are in `code/management/tests/browser/`. The numbers are the lines of today.

1. **Check (FR-007)**, `code/tools/tests/test_static_checks.py`: one test reads the browser
   test files and lists every call of `wait_for_timeout` or `sleep` that has no comment
   starting with `# Fixed time:` directly above it. Two of today's places have a comment that
   gives no reason for the time, so any comment isn't enough.
2. **One helper (FR-001, FR-003)**: `wait_until` in `test_command_palette.py` takes the
   number of attempts and the pause, with today's values as defaults, and has the one
   sentence. `expect_asked` (`test_live_now.py` 74) and the loop in `test_theme.py` 376 use it
   and keep their 5 seconds. `expect_asked` still compares the exact number afterwards.
3. **Something happens (FR-001)**, `test_channels_page.py` 681: wait until no animation that
   ends is running, then measure the contrast. This wait and those of step 4 have the limit of
   the browser assertions: 5 seconds, and 15 seconds in CI.
4. **Nothing happens (FR-002)**: the later event comes by the same way as the unwanted one,
   or after it in the same task of the page.

   | Place | What must not happen | What the test waits for instead |
   | --- | --- | --- |
   | `test_channels_page.py` 242 | The stopped sample plays | The held sound has been released and a later sound plays; the record of all sounds has no second start |
   | `test_command_palette.py` 271 | Retry shows while results load | "No results", which ends the loading; a recorder has watched until then |
   | `test_command_palette.py` 324 | The failed first load shows Retry or ends the loading | The answer of the second load, on the same connection; a recorder has watched until then |
   | `test_command_palette.py` 367 | The old answer changes the address | The effect of the second held answer; the record of address changes has only that one |
   | `test_command_palette.py` 460, 568 | Ctrl K opens the dialog | A later key that the page has handled |
   | `test_live_now.py` 184, 236 | The page asks while hidden, or too early | The next request that is due; the record of requests, with the time of the page's clock, has none in between |
   | `test_live_now.py` 323 | The old frame asks at all | A later message of the page on the same connection, after the clock has moved |
   | `test_overview.py` 160 | A person without access causes reads | A later answer of the server to the same session |
   | `test_studio.py` 305 | A blocked menu item sends something | The message of the next dialog that the test opens, on the same connection |
   | `test_studio_inspector.py` 646 | The slow history replaces the later one | The stand-in server reports that it has sent the slow answer, then a later answer to the same session arrives |
   | `test_test_lab.py` 1222 | A new session starts before the old one has ended | The held receipt, which the test releases; the numbers are read in the same task, just before that |
   | `test_test_lab.py` 1250 | A second new session starts | A later message of the page has been answered |
   | `test_theme.py` 398, 504, 541 | The theme is written, requested or sent again | The page's clock has passed the 500 ms, then a request that the test itself makes has been answered |

   If one of these events turns out not to prove it, the test takes another one that meets
   FR-002. A fixed time with its sentence stays only if there is none (FR-003).
5. **Stand-in server**, `code/management/tests/editor_app.py`: it reports when a delayed
   answer has been sent. This is test support, not the application.
6. **Guide (FR-006)**, `docs/testing.md`: how a browser test waits, and when a fixed time is
   allowed.
7. **Proof (SC-002, SC-003)**: for each place in step 4, make the unwanted thing happen with a
   temporary change that isn't committed, and see the test fail. Then run the tests whose own
   code or helper changed three times in a row with all CPUs busy, in parts. Tests that only use
   `wait_until` with its defaults behave as before and aren't part of the three rounds.

If a changed test shows a fault of the application, the fault gets its own issue.

## Constitution Check

Before design: no violation. After design: no violation.

- The guide changes with the tests (III), and the new check fails first (IX).
- No existing check gets weaker, and each new one is seen failing once (IX).
- A person approves before code (XI).
- Shared assets and other features' directories stay unedited (XIII).
- One helper, no new dependency and no setting (XVI).

## Project Structure

Changed: the eight test files, `code/management/tests/editor_app.py`,
`code/tools/tests/test_static_checks.py` and `docs/testing.md`. New: nothing outside this
directory.
