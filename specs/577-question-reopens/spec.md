# Feature Specification: The question before a run is closed on the next visit

**Issue**: [#577](https://github.com/PerfectThymeTech/allegro/issues/577)

**Observed behavior**: On Quality, somebody opens the question before a run and
leaves or reloads the page without an answer. On the next visit the question is
open again, with the numbers and the choice to record of before.

**Expected behavior**: On the next visit the question is closed. When somebody
asks for a run again, it opens with the numbers of now, and **Record the calls**
is off.

```sdd-scope
{
  "repair": true,
  "expected": "After somebody leaves or reloads Quality while the question before a run is open, the next visit shows no question, and the next one asked for has the numbers of now and Record the calls off.",
  "source": {
    "kind": "spec",
    "revision": "commit:24ceb155b57c0f5beb5ccc2cdf86ef84c2eb4510",
    "reference": "specs/549-record-simulated-calls/spec.md#FR-001",
    "authority": "Approved and merged spec of issue 549: the choice to record is off each time. FR-003 of spec 169 asks that the question before a run says how many conversations run."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only whether an existing question is still open on a new visit differs."},
    "intentChanged": {"value": "no", "fact": "Specs 169 and 549 already require right numbers and a choice that is off each time."},
    "interaction": {"value": "no", "fact": "No question, text, control or look is added; a question that nobody asked for goes away."},
    "interface": {"value": "no", "fact": "No API, server event or contract changes."},
    "data": {"value": "no", "fact": "Nothing is stored in another way."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The server still compares the numbers before a run starts."},
    "privacy": {"value": "no", "fact": "Recording stays a choice for each run and is off more reliably."},
    "breaking": {"value": "no", "fact": "Asking, confirming and cancelling work as specified before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted, and no run is started or cancelled."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bugfix-question-reopens-on-visit`
**Created**: 2026-12-30
**Status**: Draft
**Input**: "[Bug]: The question before a run on Quality opens again on the next visit, with old numbers"
**Restores**: FR-001 of [`specs/549-record-simulated-calls`](../549-record-simulated-calls/spec.md)
and FR-003 of [`specs/169-quality-page`](../169-quality-page/spec.md).

## What was observed

Each question was opened in the browser and left without an answer, once with a
reload and once by opening another page and coming back:

| Question | After a reload | After another page |
| --- | --- | --- |
| Before a run, on Quality | open again | open again |
| Before a cancel, on Quality | open again | open again |
| Before a cancel, on Simulated callers | open again | open again |

- **The question before a run** kept its old numbers when the callers changed in
  between, and **Record the calls** stayed on.
- **The question before a cancel** has the same gap, which the issue asked to
  check. It stays open even if the run has ended meanwhile. It can't cancel
  another run, because it only applies to the run it was asked for.
- **Datasets** has no gap: it already closes its question before a cancel.

## Clarifications

Q1, whether this repair also covers the question before a cancel, is open: see
[questions.md](questions.md).

## User Scenarios & Testing

### User Story 1 - No question that nobody asked for (Priority: P3)

As an editor, when I come back to Quality, I want to see the page without a
question from my last visit, so that I never decide on old numbers.

**Independent Test**: Open the question, leave without an answer, change the
number of callers, come back, and ask for a run again.

**Acceptance Scenarios**:

1. **Given** the question before a run is open, **When** the user reloads the
   page, **Then** the question is closed.
2. **Given** the same, **When** the user opens another page and comes back,
   **Then** the question is closed.
3. **Given** the number of conversations changed since and **Record the calls**
   was on, **When** the user asks for a run again, **Then** the question shows the
   numbers of now, and **Record the calls** is off.

### Edge Cases

- The user leaves while the question names problems that prevent a run: on the
  next visit the question and these problems are gone.
- A run that was already confirmed goes on when the user leaves, as today.

## Requirements

### Functional Requirements

- **FR-001**: A new visit to Quality, also by a reload, MUST show no question
  before a run that was opened on an earlier visit.
- **FR-002**: When the user asks for a run after that, the question MUST show the
  numbers of now, and **Record the calls** MUST be off.
- **FR-003**: Closing the question this way MUST NOT start or cancel a run. While
  the user stays on the page, the question MUST work as before.
- **FR-004**: [NEEDS CLARIFICATION: Q1, does the same apply to the question before
  a cancel, on Quality and on Simulated callers?]

## Success Criteria

- **SC-001**: After a reload and after another page, the question is closed in
  every try.
- **SC-002**: The next question shows the same number of conversations and calls
  as the page behind it, with **Record the calls** off.

## Assumptions

- Open questions of other pages, for example Datasets, aren't part of this repair.
- The texts and the look of the questions stay as they are.

Visual decision: nothing visible is added; the existing question and pages are reused
Diagram decision: not required
