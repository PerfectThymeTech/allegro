# Implementation Plan: A short silence before the handover is no gap

**Branch**: `copilot/bug-fix-order-number-recognition` | **Date**: 2027-01-02 | **Spec**: [#715](spec.md)

## Summary

One rule decides whether words are missing: the last transcribed word ends more than 1.5
seconds before the handover. The wait, the mark and the log all use it. The log event also gets
the gap in seconds.

Rationale: The wait and the mark already ask the same question in the same function. Changing the question there repairs both, and a constant is enough because the log shows whether the limit fits.

Checks: The regression in quickstart.md fails before the fix and passes after it, the tests of 556 pass with gaps above the limit, the log test accepts the new field and refuses unsafe values, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged, interface","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, Ruff and the type checker through
`ci.py check`. No new dependency, setting, message or stored field.

## Design

**The rule (FR-001, FR-002, FR-004).** In `services/conversation.py`, `_await_transcript`
compares the end of the last transcribed word with the handover in two places. Both then ask one
small function instead:

| The request has | Words are missing if |
| --- | --- |
| at least one transcribed word | the last word ends more than 1.5 seconds before the handover |
| no transcribed word | the transcript hasn't reached the handover, as today |

A request has a word if the caller's open speech, or a recorded entry that no handled request has
taken yet, starts by the handover. These are the same words that #556 marks. The limit is a
constant next to the code that uses it.

**The wait (FR-002).** The loop stays. It doesn't start for a request within the limit, and it
ends as soon as new words bring the request within it.

**The mark (FR-003).** Nothing changes: `untranscribed` still decides, and the last entry of the
request gets the mark.

**The log (FR-005).** At the end of the wait, the work item keeps the gap that the decision was
based on. `test.delegation` names it as `transcript_gap_seconds`, and leaves it out for a request
without words. A last word after the handover gives 0. The value is at most 600, because the log
refuses a larger one. The [contract](contracts/delegation-log-event.md) has the details.

**Documents (FR-006).**

- `docs/conversation-endpoints.md`: the paragraph about the transcription wait, the row about
  caller speech and the step in the diagram.
- `docs/runbooks/monitoring.md`: the row of `test.delegation`, and P4. The query also returns the
  median and the 90th percentile of the gap. The text says that shares from before this change
  can't be compared, and how to check the limit.
- `docs/environments.md` and `docs/capacity.md`: when a request waits at all.

**Existing tests.** Fifteen cases expect the mark or a wait with a gap of less than a second. One of
them covers words that arrive during the wait. Their times move so that the gap is above the
limit. What they expect stays the same.

The [research](research.md) has the trial and the rejected alternatives.

## Constitution Check

Checked before and after the design; no violations.

- **II**: no trust boundary, permission or secret changes. The log gets a length of time only.
- **III**: the four documents above change with the code, and the log event has a contract.
- **VI**: complete requests wait less, and no request waits longer than today.
- **VII**: the new field is in the closed list of allowed fields, and a test shows that unsafe
  values are refused.
- **IX**: the regression is committed and seen to fail before the fix. Tests cover the limit
  itself, both sides of it and a request without words.
- **X**: standard track. The change is small and reversible, with no change of trust,
  permissions, sensitive data or cost. Due before approval: these documents, which are complete.
  Due before merge: the failing and the passing regression, and Project checks.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVI**: one rule and one constant, no new setting.
- **XVIII**: no prompt, instruction, tool or routing changes, but agents read the mark less
  often. The check of SC-003 in `int` is therefore the recorded check. Nothing is due before the
  approval or the merge. The result is due before a release beyond `int`, and a maintainer
  records it in the issue.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/conversation.py         # the rule, the wait, the log event
code/backend/src/caller_runtime/services/delegation.py           # the gap of a request
code/backend/src/caller_runtime/observability.py                 # the allowed log field
code/backend/tests/integration/test_voice_transcript_gap.py      # new: the regression
code/backend/tests/integration/test_voice_delegation_context.py  # limits, and gaps above the limit
code/backend/tests/integration/test_conversation.py              # gap above the limit
code/backend/tests/unit/test_observability.py                    # the log field
docs/conversation-endpoints.md, docs/runbooks/monitoring.md, docs/environments.md, docs/capacity.md
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored.
