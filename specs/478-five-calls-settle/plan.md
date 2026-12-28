# Implementation Plan: Five calls can store their changes at the same moment

**Branch**: `copilot/bug-fix-fifth-call-slot-issue` | **Date**: 2026-12-28 | **Spec**: [#478](spec.md)

## Summary

Every change to the shared record is a read followed by a write that needs the
newest version. A call that loses against another one reads and tries again, at
most four times. Five calls in step need more. The fix replaces the five
literals with one constant of ten. Separately, the load test that failed in the
merge queue waits for its requests instead of for a fixed time.

Rationale: A call that frees its slot writes twice, so the other four can win up to eight times before it, and only the number of tries has to change for each of the five to succeed.

Checks: The regression in quickstart.md fails before the fix and passes after it, the admission tests and the greeting load tests pass, the corrected load test fails if a request is never settled, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend`; pytest. Cosmos DB holds the shared
record and rejects a write with an old ETag. No new dependency, setting, stored
field, message or log event.

## Design

**Number of tries (FR-001 to FR-003).** One constant, `AUTHORITY_ATTEMPTS = 10`,
stands next to the other constants of `services/admission.py`. Its comment says
why: five calls at a time, and a call that ends writes twice. The loops in
`reserve`, `_change`, `fence_for_cleanup`, `release` and `heartbeat` use it.
Nothing else in them changes: no waiting, and each operation still ends at its
deadline of at most ten seconds.

**Regression test (SC-001).** One test in `tests/unit/test_admission.py` lets
five calls settle their model request in step and then free their slot in step.
It holds every write on an event until each unfinished call waits with one, so
exactly one wins per round. It uses no timing.

**Existing test.** The test that expects exactly four writes expects ten, and
its name no longer says four.

**Load test (FR-004, SC-002).** The test in
`tests/load/test_greeting_capacity.py` reuses two helpers of the voice contract
tests. `hold_greeting` keeps each request running for 0.3 seconds after its
release, so a test that doesn't wait fails every time. `finish_greeting` waits
until a call has no running request, and fails after five seconds. The check that
nothing is spoken late stays where it is.

The [research](research.md) has the measurements and the rejected alternatives.
The [data model](data-model.md) lists what each kind of change writes.

## Constitution Check

Checked before and after the design; no violations.

- **II, IV, VI**: every try still checks ownership, limits and the newest
  version. The number of tries and the time stay bounded.
- **III**: the maintained documentation doesn't name the number of tries, and no
  flow or boundary changes, so neither text nor diagrams change.
- **IX**: the regression is committed and seen to fail before the fix. The load
  test waits for a condition, not longer, and gets no retry.
- **X, XI, XIII, XIV**: approval comes before any test or code. The change stays
  in this feature and the backend. Separate agents review it, and a person
  merges it.
- **XVI**: one constant replaces five literals, and the load test reuses
  existing helpers.
- Not affected: I, V, VII, VIII, XV, XVII, XVIII.

## Project Structure

```text
code/backend/src/caller_runtime/services/admission.py   # one constant, five loops
code/backend/tests/unit/test_admission.py               # regression, adapted test
code/backend/tests/load/test_greeting_capacity.py       # waits for the requests
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; the limit
of four tries returns.
