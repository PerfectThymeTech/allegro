# Implementation Plan: A cancelled voice start frees its test slot at once

**Branch**: `copilot/bug-fix-voice-start-cancellation` | **Date**: 2027-01-01 | **Spec**: [#702](spec.md)

## Summary

The first voice attempt loses its own branch in `begin_attempt`. It then takes the same path
as every other attempt, which takes an interrupted attempt back.

Rationale: The shared path already covers voice attempts, because #696 uses it for the second one. Removing the exception repairs the fault with less code and no new rule.

Checks: The regression in quickstart.md fails in both cases before the fix and passes after it, the tests of an unknown write do the same, the existing tests of attempts, voice starts and slot releases pass unchanged, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No independent binding proof for the manual source; only an approved spec selects lightweight","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, Ruff and the type checker through
`ci.py check`. No new dependency, setting, message, log event or stored field.

## Design

The only production change is in `code/backend/src/caller_runtime/services/admission.py`.

- **One path (FR-001, FR-002).** `begin_attempt` drops the branch for
  `kind == "live" and replaces is None`. The write runs in its own task for every attempt. If
  the start is cancelled or the call has ended, `_withdraw` settles the stored attempt before
  the cancellation or the refusal goes on. The close then finds nothing open and frees the slot.
- **Nothing is sent (FR-003).** `begin_attempt` still raises, so the adapter never opens a
  connection.
- **What stays (FR-004).** `_withdraw`, `_withdraw_late`, `_settle_recorded`, the adapter and the
  close don't change. A start that nobody interrupts makes the same reads and writes.
- **Docstring.** It names "a model, capability or second voice attempt" today and then covers
  every attempt.

**An unknown write.** If the store doesn't answer, the error still reaches the caller at once.
New for the first attempt: the runtime then tries in the background to take it back, until one
time limit ends. In the trial, the slot was free 0.25 seconds after the store was back. Before, it
waited for the sweep.

**Tests (SC-001, SC-002).** They are in the new file
`code/backend/tests/integration/test_live_first_attempt.py`, so that the regression stays as it
was when it failed. It uses the existing helpers for slots and voice starts.

The [research](research.md) has the trial and the rejected alternatives. The
[data model](data-model.md) lists what happens to the stored attempt.

## Constitution Check

Checked before and after the design; no violations.

- **II**: only the owner that stored the attempt can take it back, as today. No trust boundary,
  permission or sensitive data changes.
- **III**: the runbook already promises this release, so it becomes correct without a change.
- **VI**: taking back is bounded by the existing time limit of the store. No new waiting for
  starts that work.
- **VII**: log events and their fields stay the same.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: standard track. The change is small and reversible, with no change of trust,
  permissions, sensitive data or cost. Due before approval: these documents, which are complete.
  Due before merge: the failing and the passing regression, and Project checks.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVI**: the fix removes a special case and adds nothing.
- **XVIII**: no prompt, instruction, tool or routing changes, so no evaluation is due.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/admission.py       # the fix
code/backend/tests/integration/test_live_first_attempt.py   # regression and unknown write
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
