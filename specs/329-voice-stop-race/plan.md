# Implementation Plan: A stopped voice call always ends as stopped

**Branch**: `copilot/fix-voice-call-error` | **Date**: 2026-12-26 | **Spec**: [#329](spec.md)

## Summary

When a voice call ends, the voice endpoint looks at every task that has
finished and lets any failure win. Handling the caller's stop fences the call,
which can make other tasks fail in the same moment, so the stop is reported as
a lost connection. The fix asks one question first: did the reader finish
without an error? It does so only when it has handled a stop. If so, the call
ended as `stopped`, and the results of the other tasks don't matter. Every other
case keeps today's order.

Rationale: The stop is the cause and the other failures are its side effects, so the place that chooses the result must check the cause first; no detection, message or timing has to change.

Checks: The regression in quickstart.md fails before the fix and passes after it, the voice integration, contract and task-order tests pass unchanged, the test from the issue passes 50 times under load, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest. No new dependency,
setting, stored field, message or log event. The change is confined to the
block after `asyncio.wait` in `code/backend/src/caller_runtime/api/voice.py`.

## Design

The result is chosen in this order. Only the first row is new.

| Order | What has finished | Result |
| --- | --- | --- |
| 1 | The reader, without an error (a handled stop) | `ended` / `stopped` |
| 2 | The goodbye, without an error | `ended` with the goodbye's code |
| 3 | The watcher, but not the reader | The watcher's error, or `terminal` |
| 4 | Anything else | The first error, the reader's before the others |

Row 1 covers FR-001 and, because the failure branch is no longer entered,
FR-002. Rows 2 to 4 are today's behavior and cover FR-003. A reader that ended
with an error (a lost browser or an invalid message) doesn't match row 1.

Failures while closing the session or sending `ended` happen after this choice
and are still reported as today. The [research](research.md) has the evidence
and the rejected alternatives. The [data model](data-model.md) lists the states.

## Constitution Check

Checked before and after the design; no violations.

- **II, VI, VII**: the stop still fences all output first. Session release,
  limits and log fields are unchanged; a false failure record disappears.
- **III**: one sentence in `docs/conversation-endpoints.md` states that the stop
  decides. No flow or boundary changes, so no new diagram.
- **IX**: the regression is committed and seen to fail before the fix. Neither
  it nor the existing test gets a retry or a longer wait.
- **X, XI, XIII, XIV**: human approval comes before any test or code. The change
  stays in this feature and the backend. Separate agents review it, and a person
  merges it.
- **XVI**: one condition is added, with no new abstraction.
- Not affected: I, IV, V, VIII, XV, XVII, XVIII.

## Project Structure

```text
code/backend/src/caller_runtime/api/voice.py               # result order
code/backend/tests/integration/test_voice_session_end.py   # regression
docs/conversation-endpoints.md                             # one sentence
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; the race
returns.
