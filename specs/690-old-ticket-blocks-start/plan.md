# Implementation Plan: An old ticket never blocks the next start of a test

**Branch**: `copilot/fix-next-start-failure` | **Date**: 2027-01-01 | **Spec**: [#690](spec.md)

## Summary

When a connection opens, management ignores the tickets whose time is over and takes the
longest time that is left instead of the shortest. Everything after that stays as it is.

Rationale: When the connection opens, nobody knows yet which ticket it will use. So the limit at this point must fit every usable ticket, and the check after signing in, which exists already, holds the ticket that is used to its own time.

Checks: The regression in quickstart.md fails at all four ages before the fix and passes after it, the other new tests and the existing tests in the same file pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/management`; pytest. No new dependency, setting,
message, close code, log event or stored field.

## Design

All changes are in `code/management/management_app/api/test_sessions.py`.

- **One calculation (FR-002).** The time that a ticket has left is calculated in a small
  function that takes the current clock reading and raises no error. `remaining()` uses it
  and still raises an error when nothing is left.
- **Limit for signing in (FR-001, FR-002).** `test_socket` takes the largest result for the
  unused tickets of this person and session. If there is no such ticket, or nothing is left,
  it raises the same `PermissionError` as today for a missing ticket. Otherwise the limit is
  this time, at most three seconds.
- **What stays (FR-003).** The filter for person, session and unused tickets, the signature
  check, and the check of the used ticket's own time right before it is marked as used.

**What changes for an old ticket.** If it is presented while a fresh one exists, it is now
refused after the connection opened instead of before. The close code and the reason are the
same as today.

**Tests (SC-001, SC-002).** All are in `test_browser_tests.py`. The fixture `ticket_api` has
no allowance for clock differences, so the fault can't show there. It gets an optional
parameter for it, and the new tests set it to one second, as `int` does. In the regression,
the second start waits 0.3 seconds before it signs in. Without this wait, the test at 8.9
seconds could pass without the fix, because 0.1 seconds are left there.

The [research](research.md) has the trial and the rejected alternatives. The
[data model](data-model.md) lists the limit for each combination of tickets.

## Constitution Check

Checked before and after the design; no violations.

- **II**: sign-in, the binding of a ticket and its single use don't change. A connection never
  waits longer than three seconds for its first message, and the limits on open connections
  stay.
- **III**: `docs/architecture.md` and the contract of feature 002 stay correct, because each
  start keeps its own ten seconds. No documentation changes.
- **VI**: no new waiting, queue or call to another service on the realtime path.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: standard track. The change is small and reversible, with no change of trust,
  permissions, sensitive data or cost.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- The other principles aren't affected.

## Project Structure

```text
code/management/management_app/api/test_sessions.py     # the fix
code/management/tests/contract/test_browser_tests.py    # regression and edge cases
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
