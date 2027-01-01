# Research: An old ticket never blocks the next start of a test

## The fault in CI

In [this run](https://github.com/PerfectThymeTech/allegro/actions/runs/53131861148), the log of
trial 4 shows the same order as the issue: the ticket was issued, the second connection
opened and closed 20 milliseconds later, before it could sign in, and the page said "The
replay didn't start. Unavailable".

## Trial of the design

The results come from a scratch copy outside the repository, with one second for clock
differences as in `int`. Nothing was measured in `int`.

| Case | Before | With the planned fix |
| --- | --- | --- |
| Old ticket 8.9 seconds, next start signs in after 0.3 seconds | closed with `test_authentication_deadline` | works |
| Old ticket 9.0, 9.5 or 9.99 seconds, next start | refused before it opens | works |
| Only an old ticket of 9.0, 9.5, 9.99 or 10.5 seconds | refused before it opens | the same |
| The same old ticket presented while a fresh one exists | refused, and at 9.0 to 9.99 seconds the fresh one was refused too | refused, and the fresh one works |
| Only a fresh ticket of the same person in another session | refused before it opens | the same |
| Tickets with 0.1 and 9 seconds left | limit 0.1 seconds | limit 3 seconds |
| Tickets with 0.5 and 1 second left | limit 0.5 seconds | limit 1 second |

With the fix, 141 of the 142 tests in the changed file passed, including the new ones. The
other one failed with and without the fix, because the scratch copy had no prepared
frontend. Without the limit of three seconds, two of the new tests failed, so they guard it. Without the check of the session, the test
with another session failed.

**Not covered**: the repository check, the other management tests and the browser tests. The
tasks and CI run them.

## Decisions

**D1: Take the longest time left.** The issue suggests it. The connection can't know yet which
ticket will be used, and the used ticket is checked against its own time afterwards.

Rejected: always waiting three seconds. A connection whose only ticket is nearly over would
then wait longer than today.

Rejected: only ignoring tickets whose time is over. A ticket with a few milliseconds left
would still cut the next start short, as at 8.9 seconds.

Rejected: removing the old ticket when a new one is issued. Two tests in two tabs of the same
session may both be starting.

**D2: Don't catch the error of `remaining()` for each ticket.** That would also hide an
untrusted clock, which must still refuse the connection. A calculation without an error is
simpler.
