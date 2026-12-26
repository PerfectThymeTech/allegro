# Research: A stopped voice call always ends as stopped

## Cause

- The reader handles `stop` by calling `terminate_local()`, which fences the
  session, and then returns.
- The endpoint waits with `asyncio.wait(..., FIRST_COMPLETED)` and resumes one
  event-loop pass after the first task finishes. A task that fails because of
  the fence can finish within that pass.
- The endpoint then calls `result()` on every finished task. The voice task's
  `PermissionError("live_unavailable")` is raised, although the reader finished
  cleanly. The caller gets the error, and the slot records `live_connection`.

A throwaway test that releases a voice service event exactly at the fence
produced the full CI signature on unmodified code: the error message, the
`test.session.failure` event, usage closed as `stopped` and the slot failure
`live_connection`. It used the real `next_event` path. This proves that the race
exists and matches the report. The CI log can't prove which task finished first
in that run.

The issue suspected that `next_event` reports a retired session as a failure.
That is correct, but it isn't the fault: the call really is unavailable by then.
The fault is that the endpoint prefers this side effect to its cause.

## Decision

Check the reader first; a clean finish means a handled stop. In a scratch copy
outside the repository, the planned regression failed on the current code (an
error in one case, `time_limit` in the other) and passed with this change.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Retry or wait longer in the test | Hides the fault; callers would still see it. The issue rules it out. |
| Make `next_event` quiet once the session is fenced | Other tasks can fail in the same way, and a real loss could be hidden. |
| Ignore every `live_unavailable` after the fence | A real failure also fences the session, so the two can't be told apart there. |
| Cancel the other tasks before the reader returns | Cancellation is asynchronous, so a task that has already failed still counts. |
| Record the stop in a new flag | Repeats what the reader's clean finish already says. |

## Stop and goodbye at the same moment

Today the goodbye's code wins this tie. The issue asks for `stopped` "always",
so the stop wins after the fix. If the goodbye finishes first and ends the call
before the stop is handled, its code is still reported.
