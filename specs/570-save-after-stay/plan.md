# Implementation Plan: "Stay" in the question about unsaved changes keeps the page usable

**Branch**: `copilot/bugsave-after-stay-failure` | **Date**: 2026-12-29 | **Spec**: [#570](spec.md)

## Summary

The question remembers which attempt to leave it has already handled, and handles
each attempt once. That changes about four lines in one component, which Judges
and Simulated callers share. A regression test forces both cases. The existing
test tells the page and the state of the save button when it can't click it.

The timeout of the merge queue run wasn't reproduced and isn't explained by this
repair.

A trial of this design was run on both pages and discarded. The answer always
arrived while the question was open:

| Choice and case | Without the repair | With the repair |
| --- | --- | --- |
| Stay, typed change | second question in 10 of 10 | one question, saved, in 20 of 20 |
| Stay, save | error page in 10 of 10 | one question, saved, in 20 of 20 |
| Leave, typed change or save | error page in 13 of 13 | the other page in 20 of 20 |

In all 40 tries with "stay" and the repair, a second link asked again, once. The
13 tries don't include leaving Simulated callers during a save.

Rationale: The fault is that one finished question is handled twice, so remembering the handled one removes the cause; each new attempt to leave has its own object, so a new link still asks.

Checks: The regression test fails for a typed change and for a save before the fix and passes after it, the browser tests of both pages pass with no time limit or try added, the existing test still fails without the fix of #477, and `ci.py check` and Project checks pass.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`, with browser code in JavaScript
strings on React and React Router; pytest with Playwright. No new dependency,
setting, text, server event or stored value.

## Design

- **The repair** (`AllegroEvaluationLeave` in `components/evaluation_page.py`): a
  `useRef` keeps the last blocked attempt that was handled. The effect does
  nothing when it runs again with the same one. So an answer that arrives
  meanwhile can't ask again, and can't leave twice (FR-001 to FR-003). When to
  ask, the texts and both pages' code stay as they are (FR-004, FR-005).
- **Regression test** (`test_judges.py`): one test on Judges with two rows, a
  typed change and a save. It holds back the server's messages as the existing
  test does, waits until the answer is held, follows a link, releases the answer
  while the question is open, and stays. It waits for conditions, never for a
  fixed time. Simulated callers uses the same component and is tried by hand.
- **The failure of the existing test** (FR-006): CI doesn't show the text of a
  failure, only the kind of error and the line, so that nothing private gets into
  its log (`docs/testing.md`). A message alone would not reach the log. So when
  the click on the save button runs into its unchanged time limit, the test fails
  on a line of its own for each page and state of the button. The line number
  names both, and the text on that line says it in words. This was tried with the
  summary code of CI: six cases, six different lines.

| Alternative | Why not |
| --- | --- |
| Run the effect only when the attempt changes | It would leave out values that the effect uses, against React's rule for effects |
| Ignore answers while the question is open | They carry the user's text and the saved version |
| Catch the error of the router | The second question would stay |
| Let the log of CI show the text of failures | Weakens a rule that keeps private text out of the log, for one test |
| Wait for the button before the click | Has another time limit, which would change the test |

## Constitution Check

Checked before and after the design; no violations.

- **II**: nothing new is stored, sent or logged; the log of CI still shows no text.
- **III**: `docs/management-frontend.md` and `docs/testing.md` change together
  with the fix.
- **V**: the change stays in the Reflex application.
- **IX**: the regression test is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any committed test or code. The
  change stays in this feature. Separate agents review it, and a person merges it.
- **XVI**: one reference in the existing component, no second way to ask.
- **XVII**: the question, focus, keys and look stay the same.
- Not affected: I, IV, VI, VII, VIII, XV, XVIII.

## Project Structure

```text
code/management/management_app/components/evaluation_page.py  # the repair
code/management/tests/browser/test_judges.py   # regression; the failure of the existing test
docs/management-frontend.md, docs/testing.md
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; the second
question and the error page can then come back.
