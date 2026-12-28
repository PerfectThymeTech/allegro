# Implementation Plan: A request during the greeting is answered

**Branch**: `copilot/bug-fix-greeting-failure-line` | **Date**: 2026-12-28 | **Spec**: [#396](spec.md)

## Summary

The caller's voice request waits before its first model request until the
greeting's request no longer holds the session's place. The existing 30-second
budget limits the wait, and the existing remarks fill it.

Rationale: The place is only taken for a moment, so the request that needs it should wait instead of being refused; the rule that protects the place stays untouched.

Checks: The table in quickstart.md fails in scenarios 1 and 2 before the fix and passes after it, all other backend tests pass with unchanged assertions, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest. No new dependency,
setting, stored field, message, log event or code.

## Design

### Wait or cancel: waiting alone

**A greeting's request that was sent isn't cancelled; the caller's request waits
for it.** Cancelling can't give the place back safely: the provider only cancels
requests that were started in background mode, and the greeting's isn't. If the
runtime closes the connection, nothing confirms that the provider has stopped,
so a second request could run beside it.

A greeting that is skipped before its request was sent already gives its place
back at once. This stays. The [research](research.md) has the sources.

### Changes

1. **`adapters/foundry_text.py`** knows whether a greeting's request holds the
   place, with one `asyncio.Event`. It is set at first, cleared when a greeting
   starts, and set again when the greeting's attempt is settled or none was
   recorded. A small method waits for it. The settlement signal that `_attempt`
   already uses internally serves as this event, so there is no second record of
   the state.
2. **`services/conversation.py`**, `_execute`: after the transcript is there and
   before the first model request (the clarity check or the first step), the
   work item waits for that event. Only voice sessions wait: `_execute` also
   serves text conversations, which are out of scope.
   - The limit is the rest of the item's budget. When it runs out, the item
     fails with the existing `work_deadline_exceeded`, which gives the failure
     line and keeps the call.
   - After the wait the usual gate runs again. An item that was dropped in the
     meantime fails there, or when it asks for the place.
   - An item without text needs no model request and doesn't wait.

`services/admission.py`, `api/voice.py`, the greeting and the remarks don't
change. The refusal `work_busy` stays for every other case (FR-005).

| Requirement | How it is met |
| --- | --- |
| FR-001 | The wait before the first model request |
| FR-002 | The limit is the item's remaining budget |
| FR-003 | The remarks already start with the delegation, not with the model request |
| FR-004 | `services/admission.py` still decides; the event is only set after settlement |
| FR-005 | Only the greeting's event is awaited, not other requests, and only in voice sessions |

The [data model](data-model.md) lists the states.

## Constitution Check

Checked before and after the design; no violations.

- **II, VI, VII**: one model request per session, the budgets and the log events
  stay. The wait is always limited.
- **III**: the endpoint guide and the scaling and monitoring runbooks are updated in the same change.
  No service boundary or message order changes, so no new diagram.
- **IX**: the table is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: a person approves before any test or code. The change
  stays in this feature, the backend and its documentation.
- **XVI**: one event and one wait, with no new setting.
- Not affected: I, IV, V, VIII, XV, XVII, XVIII.

## Project Structure

```text
code/backend/src/caller_runtime/adapters/foundry_text.py   # the greeting's event
code/backend/src/caller_runtime/services/conversation.py   # the wait
code/backend/tests/contract/test_voice_endpoint.py         # the table, one docstring
docs/conversation-endpoints.md                             # greeting and waits
docs/runbooks/scaling.md, docs/runbooks/monitoring.md      # when work_busy still occurs
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; the
failure line returns.
