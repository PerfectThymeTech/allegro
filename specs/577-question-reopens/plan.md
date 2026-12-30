# Implementation Plan: Questions about a run are closed on the next visit

**Branch**: `copilot/bugfix-question-reopens-on-visit` | **Date**: 2026-12-30 | **Spec**: [#577](spec.md)

## Summary

Each new visit closes the questions about a run. Both pages already have a load
event for a new visit, and both questions already have an event that closes them,
so the repair only connects the two: three lines on Quality and one on Simulated
callers. Each of the three questions gets one test.

A trial of this design was run in the browser and discarded:

| Question | Without the repair | With the repair |
| --- | --- | --- |
| Before a run, on Quality | open again | closed in 6 of 6 visits |
| Before a cancel, on Quality | open again | closed in 6 of 6 visits |
| Before a cancel, on Simulated callers | open again | closed in 6 of 6 visits |

The visits were reloads, addresses opened anew, and back and forward within the
app. On Simulated callers, the reloads and new addresses ran with the two load
events in the other order than planned below. Back and forward, and the browser
tests with a reload, ran in the planned order. T002 tries the pages again by hand.
The old question could be seen for 0.13 to 0.20 seconds. The focus was then on the
button that opens it, as after any other closing of the question.

Rationale: The page keeps the open question on the server between visits, and the load event is the one place that starts every visit, so closing it there removes the cause.

Checks: One test for each of the three questions fails before the fix because the question is still open and passes after it, the browser tests of both pages pass, and `ci.py check` and Project checks pass.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`; pytest with Playwright. No new
dependency, setting, text, event or stored value.

## Design

- **Quality** (`QualityState.load` in `state/quality.py`): it calls the existing
  `keep_waiting` and `keep_run`, and clears `problems` (FR-001, FR-004). Without
  the last one, the problems of a refused start would move from the closed
  question to the page. The next question already takes the numbers of now and
  sets **Record the calls** to off, once it isn't open any more (FR-002).
- **Simulated callers** (`_callers` in `page_registry.py`): the question belongs to
  `CallerRunsState`, while the page loads `CallersState`. So the page gets two load
  events, as Datasets has: first `CallerRunsState.keep_run`, then
  `CallersState.load`. In this order the question doesn't wait for the storage.
- Both events only close a question. They start and cancel nothing (FR-003).
- **Tests**, one for each question:

  | Question | Test |
  | --- | --- |
  | Before a run, on Quality | the existing `test_the_choice_to_record_is_off_each_time_the_question_opens`, with one more visit |
  | Before a cancel, on Quality | a new short test in the same file |
  | Before a cancel, on Simulated callers | the existing browser test of a run, with a reload; only a browser shows that the page has the event |

| Alternative | Why not |
| --- | --- |
| Close the question when the user leaves | A reload or a closed tab doesn't tell the server in time |
| Close it when the runs are read | They are also read every few seconds during a visit, so it would close while the user decides |
| Show the questions only after the page has loaded | Avoids the short moment, but changes how all these questions open, also on Datasets |

## Constitution Check

Checked before and after the design; no violations.

- **II**: nothing new is stored, sent or logged. The server still compares the
  numbers before a run starts.
- **III**: `docs/management-frontend.md` and `docs/testing.md` change with the fix.
- **V**: the change stays in the Reflex application.
- **IX**: the tests are committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any committed test or code. The
  change stays in this feature. Separate agents review it, and a person merges it.
- **XVI**: existing events are reused; nothing new is added.
- **XVII**: texts, keys and look stay the same. After the question closes, the
  focus is on its button.
- Not affected: I, IV, VI, VII, VIII, XV, XVIII.

## Project Structure

```text
code/management/management_app/state/quality.py      # Quality
code/management/management_app/page_registry.py      # Simulated callers
code/management/tests/unit/test_quality_state.py     # both questions on Quality
code/management/tests/browser/test_callers.py        # the question on Simulated callers
docs/management-frontend.md, docs/testing.md
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; the
questions then come back on the next visit.
