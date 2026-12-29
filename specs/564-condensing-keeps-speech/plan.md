# Implementation Plan: Words spoken while a long call is condensed stay in the history

**Branch**: `copilot/fix-condensed-call-history-loss` | **Date**: 2026-12-29 | **Spec**: [#564](spec.md)

## Summary

After the model has written the account, the runtime builds the new history from the
current history instead of the choice it made before the model call. It leaves out only the
entries that the account replaces.

Rationale: The current history is the only place that has the words recorded in the meantime, so building from it needs no second list and no new lock.

Checks: The regression in quickstart.md fails before the fix and passes after it, the mark for missing words and the edge cases pass, the existing voice and history tests pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the contract source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend`; pytest. No new dependency, setting, stored
field, message or log event.

**Prerequisite**: [#558](https://github.com/PerfectThymeTech/allegro/pull/558) adds the mark
for missing words and is still open. It must be in `main`, and `main` must be merged into
this branch, before the first task.

## Design

**`services/condensing.py` (FR-001, FR-002).** `condensed` records the account and then
every entry of `history` that isn't in `chosen.condensed`. Today it records `chosen.kept`
and `chosen.rest`.

- **Which entries are replaced**: they are compared by identity, not by content. The caller
  can say the same words twice, and the second time must stay.
- **Order**: `SharedHistory.record` already places voice entries by their start time.
- **Limits (FR-004)**: the check of the 256 KiB at the end of `condensed` stays and now
  counts the new words too.
- **Nothing recorded (FR-004)**: the current history is then exactly the choice, so the
  result is the same.

**`services/conversation.py` stays as it is (FR-003).** Nothing is awaited between building
the new history and using it, so no words can get lost there. The entries keep their
identity, and #558 finds the words of an open request by it. #558 sets the mark by replacing
an entry, but never during the model call: both run in the same request, one after the other.

**Tests.** One regression in `test_voice_delegation_context.py` holds the model call open,
records words of both speakers and reads what the agent gets (SC-001). The mark is tested
next to it. The order, the limits and the case with nothing recorded are unit tests in
`test_condensing.py` (SC-002).

**Documentation.** One sentence in the paragraph *Condensing* of
`docs/conversation-endpoints.md`.

The [research](research.md) has the trial of this design and the rejected alternatives.
The [data model](data-model.md) lists what happens to each entry.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the words stay untrusted content like every other entry. Nothing more is logged.
- **III**: the documentation changes in the same commit as the fix.
- **VI**: no new lock, wait or model call. The history keeps its limits.
- **IX**: the regression is committed and seen to fail before the fix.
- **X, XI, XIII, XIV**: approval comes before any test or code in this branch. Separate
  agents review the change, and a person merges it.
- The other principles aren't affected. Prompts and instructions stay as they are.

## Project Structure

```text
code/backend/src/caller_runtime/services/condensing.py             # the fix
code/backend/tests/integration/test_voice_delegation_context.py    # regression and mark
code/backend/tests/unit/test_condensing.py                         # edge cases
docs/conversation-endpoints.md                                     # one sentence
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
