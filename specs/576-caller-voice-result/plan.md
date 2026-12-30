# Implementation Plan: The log keeps the result of a simulated caller's side

**Branch**: `copilot/fix-caller-voice-logging` | **Date**: 2026-12-30 | **Spec**: [#576](spec.md)

## Summary

The goodbye gets its own guard. If it fails, the call is over anyway, and the result that is
already known stays.

Rationale: The result is known before the goodbye starts, so nothing that happens to the goodbye may change it.

Checks: The regression in quickstart.md fails before the fix for `stop` and for the time limit and passes after it, the edge cases and the existing tests of the caller's side pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest. No new dependency, setting,
message, log event or stored field.

## Design

All changes are in `code/backend/src/caller_runtime/api/caller_voice.py`.

- **Goodbye (FR-001, FR-003).** Sending `ended` and waiting until it is written, together at most one
  second, run in a block that ignores errors. Closing the connection with code 1000 follows in a second such block, so
  a goodbye that is too slow still ends with a normal close.
- **Shutdown (FR-001).** If the handler is cancelled, the result becomes `disconnected`
  only if the call hasn't ended regularly yet. The cancellation still goes on.
- **One set of regular endings.** `stopped` and `time_limit` get a constant that this check
  and the event share.

**What stays (FR-002).** Everything before the goodbye, including closing the voice
session, keeps its error handling. So a broken connection, a failed voice model and an
error while the voice session is closed are still failures.

**Tests (SC-001, SC-002).** All are in `test_caller_voice_endpoint.py`. The test client
accepts messages after a disconnect, so the regression lets sending fail once the other
side is gone, as the test of the answering side from #550 does. `test_every_failure_frees_the_place`
also checks the event and gets a case for the voice model.

The [research](research.md) has the trial and the rejected alternatives. The
[data model](data-model.md) lists the result of each ending.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the event keeps its codes, counts and durations.
- **III**: `docs/conversation-endpoints.md` stays correct.
- **IX**: the regression is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any test or code in this branch. Separate
  agents review the change, and a person merges it.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/api/caller_voice.py           # the fix
code/backend/tests/contract/test_caller_voice_endpoint.py     # regression and edge cases
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
