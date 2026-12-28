# Implementation Plan: A call stopped after a cancelled greeting ends cleanly

**Branch**: `copilot/fix-cleanup-status-reporting` | **Date**: 2026-12-28 | **Spec**: [#505](spec.md)

## Summary

Before a model or tool request is sent, admission notes an attempt in the shared
record. If the request is then cancelled, the attempt has to be settled as
unsent. Two gaps leave it open: the request's own time ends before the note is
confirmed (gap A), or the stop cancels the settlement itself (gap B). The fix
runs these settlements in tasks that nobody cancels. They hold the session's
lock, and the stop waits for that lock within its ten seconds.

Rationale: The session's lock already orders every change of a slot, so the stop needs no new waiting mechanism, only a second try to mark the end of the session after the first one gave up on the lock.

Checks: The two regressions in quickstart.md fail before the fix and pass after it, the held-up load test passes, the existing admission, voice and greeting load tests pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the manual source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend`; pytest. Cosmos DB holds the shared
record. No new dependency, setting, stored field, message or log event.

## Design

**Gap A, `services/admission.py` (FR-001, FR-002).** When the note was being
written and its confirmation fails with an `AdmissionError`, `_withdraw` starts a
late settlement as its own task and returns at once. The task takes the
session's lock, reads the slot again with admission's usual deadline (at most ten
seconds) and settles the attempt only if the slot still belongs to this owner and
holds this attempt. A request that was refused before the write, such as
`work_busy`, starts no task. Voice connections keep their own branch.

**Gap B, `adapters/foundry_text.py` (FR-005).** `_settle_unsent` runs the
settlement in its own task and waits for it through `asyncio.shield`, so a cancel
ends only the wait. The adapter counts the request as finished when the task ends.
Admission keeps a reference to the tasks of both gaps.

**Stop, `services/conversation.py` (FR-003, FR-005).** The close marks the end of
the session first and gives the lock one second. If that failed, it tries again
after GPT-Live and the model requests were closed, and before it reads the slot.
Both tries stay within the close's existing ten seconds. If the first one
succeeded, nothing changes.

**Load test (FR-004, SC-002).** Before the stops, the test reads the five model
resources from the slots. Every attempt must be settled. A greeting counts as
withdrawn if its settlement reference starts with `model-unsent-`, or if it was
never noted and its slot has only the two attempts of the start-up check. Sent
and withdrawn greetings together are five. This replaces the check for five sent
requests.

The [research](research.md) has the measurements, the limits and the rejected
alternatives. The [data model](data-model.md) lists the states of an attempt.

## Constitution Check

Checked before and after the design; no violations.

- **II, IV, VI**: the late settlement checks owner and attempt again, and every
  wait stays bounded.
- **III**: the maintained documentation already says that a request that was never
  sent "settles at once" ([scaling](../../docs/runbooks/scaling.md)) and that
  a normal end is `complete`. The fix makes that true in two more cases, so
  neither text nor diagrams change.
- **IX**: both regressions are committed and seen to fail before the fix. Neither
  test is repeated or accepts `pending`.
- **X, XI, XIII, XIV**: approval comes before any test or code. The change stays
  in this feature and the backend. Separate agents review it, and a person
  merges it.
- **XVI**: the existing lock does the waiting. A separate wait was tried and
  dropped.
- Not affected: I, V, VII, VIII, XV, XVII, XVIII.

## Project Structure

```text
code/backend/src/caller_runtime/services/admission.py      # late settlement, task references
code/backend/src/caller_runtime/adapters/foundry_text.py   # settlement in its own task
code/backend/src/caller_runtime/services/conversation.py   # second try to mark the end
code/backend/tests/unit/test_admission.py                  # regression for gap A
code/backend/tests/contract/test_voice_endpoint.py         # regression for gap B
code/backend/tests/load/test_greeting_capacity.py          # sent or withdrawn, five in total
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; both gaps
return.
