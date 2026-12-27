# Implementation Plan: A damaged test run doesn't stop the others

**Branch**: `copilot/fix-damaged-test-run-issue` | **Date**: 2026-12-27 | **Spec**: [#427](spec.md)

## Summary

Three places read stored test data and pass on the error for a damaged document,
so one document stops everything behind it. Each now handles that one error where
it reads the document, as the scoring of runs already does since #418.

Rationale: The error belongs to one document, so it is handled where that document is read; every other store error still stops the pass, because then nothing can be trusted.

Checks: The three regression tests fail before the fix and pass after it, both changed test files and `ci.py check` pass, and Project checks run the complete suite.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

The gates select the lightweight track, so there is no research or data model. The
three places are one fault with one outcome, `FR-007` of spec 126 is the
requirement that the tasks restore, and nothing else is affected. No environment
has the evaluation setting yet.

## Technical Context

Python 3.15 in `code/management`, tested with pytest and store doubles. No new
dependency, setting, stored field or log event.

The fix and its tests are already on the branch: they were written while the pull
request was exempt from a spec. This plan describes that code, and it stays as it
is. To record the failure, T001 takes the fix out for one commit and T002 puts it
back unchanged. Both are pushed together.

## Design

- **Waiting runs** (`services/evaluation_runs.py`; FR-001, FR-004, FR-005): `_recover`
  and `_work` skip a run on `EvaluationDamaged` only. The logging helper of #418
  moves here as `EvaluationRuns.logged(event, kind)`, so scoring and runs share it.
- **Try it** (`services/judging.py`, `adapters/evaluation_run_store.py`; FR-002,
  FR-004, FR-005): `conversations()` skips a run that is damaged in the list or in
  its full document. `store.runs()` takes an optional context manager for each
  row. Without it, the list stays strict.
- **Answers** (`services/judging.py`; FR-003, FR-005): `conversation()` returns `None`
  for a damaged answer, as for a damaged dataset, which gives **Error**.

| Alternative | Why not |
| --- | --- |
| Skip on every store error | An outage would look like damage, and runs would be passed over |
| Let the store always leave out damaged runs | Other callers of the list would no longer notice the damage |
| Mark or delete damaged runs | Changes stored data, needs a new state and can lose evidence |

## Constitution Check

Checked before and after the design.

- **II, VII**: only the type of an error is logged, never content.
- **III**: `docs/architecture.md` describes both behaviors.
- **IX**: one test per place; T001 records that they fail without the fix.
- **X, XI**: the code came before this spec. The maintainer withdrew the exemption
  and asked for the spec; nothing merges before a person approves it.
- **XIII, XIV**: the change stays in this feature. Separate agents review it, and
  a person merges it.
- **XVI**: one shared helper and one optional argument, no new abstraction.
- Not affected: I, IV, V, VI, VIII, XV, XVII, XVIII.

## Rollback

Revert the pull request. No data or configuration needs to be restored; a damaged
run then stops the others again.
