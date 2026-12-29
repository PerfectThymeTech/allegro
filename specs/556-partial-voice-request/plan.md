# Implementation Plan: A voice request with missing words is always marked as partial

**Branch**: `copilot/bug-fix-partial-marking` | **Date**: 2026-12-29 | **Spec**: [#556](spec.md)

## Summary

The runtime remembers which entries of the caller no handled request has taken yet. If the transcript hasn't caught up when the wait ends, it marks the last of them
as partial, wherever it was recorded.

Rationale: Whether words are missing is only known when the wait ends, so the mark has to be set then, also on an entry that is already in the history.

Checks: The regression in quickstart.md fails before the fix for both orders of the voice model's words and passes after it, the edge cases in the delegation tests pass, the existing voice tests pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend`; pytest. No new dependency, setting, stored
field, message or log event.

## Design

**`domain/shared_history.py` (FR-001).** `SharedHistory` gets `mark_partial(entry)`. It
replaces exactly this entry with a copy whose `delivery` is `partial`, at the same
position. If the entry is no longer there, because the history was condensed, it does
nothing.

**`services/conversation.py`.**

- `_request_speech` lists the recorded caller entries that no handled request has taken yet.
  `flush_speech` adds each caller entry it records, and `_purge` empties the list.
- `_await_transcript` first records the open speech up to the request, as today. Then it
  takes the listed entries that begin no later than the request. If the transcript hasn't
  caught up, the last of them gets the mark (FR-001). The entries it took leave the list,
  so a later request can't mark them (FR-002). Later entries stay for the next request.
- `flush_speech` loses its `delivery` parameter. One place sets the mark, for open and
  for recorded words.

**What stays (FR-003, FR-004).** The wait, the collection of the request's words, the
recording of late words and `test.delegation` aren't touched.

**Tests (SC-001, SC-002).** One regression runs through the voice WebSocket with both
orders: the voice model speaks before the request, and during the wait. The edge cases
run in `test_voice_delegation_context.py`, next to the existing test of the mark.

The [research](research.md) has the trial of this design and the rejected alternatives.
The [data model](data-model.md) lists which entry gets the mark.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the mark is existing fixed text. No further words are kept, sent or logged.
- **III**: `docs/conversation-endpoints.md` already says that the caller's turn is marked.
- **VI**: the list only refers to entries that the history has recorded anyway. Each
  handled request takes its entries out, and the end of the call empties it.
- **IX**: the regression is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any test or code in this branch. Separate
  agents review the change, and a person merges it.
- The other principles aren't affected. Prompts and instructions stay as they are.

## Project Structure

```text
code/backend/src/caller_runtime/domain/shared_history.py              # mark_partial
code/backend/src/caller_runtime/services/conversation.py              # the fix
code/backend/tests/integration/test_conversation.py                   # regression
code/backend/tests/integration/test_voice_delegation_context.py       # edge cases
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
