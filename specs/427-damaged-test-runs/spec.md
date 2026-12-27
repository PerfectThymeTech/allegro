# Feature Specification: A damaged test run doesn't stop the others

**Issue**: [#427](https://github.com/PerfectThymeTech/allegro/issues/427)

**Observed behavior**: One damaged stored test run stops all others after a
restart and makes the whole list of **Try it** unavailable. One damaged answer
stops the scoring of its whole run.

**Expected behavior**: Only the damaged run or conversation is affected.

```sdd-scope
{
  "repair": true,
  "expected": "Damaged stored data of a test run affects only that run or conversation: after a restart the other runs continue, their conversations can be tried, and the other conversations of a run are scored.",
  "source": {
    "kind": "spec",
    "revision": "203686a8f20944370aa9f7c726cc39c852b25c92",
    "reference": "specs/126-evaluation-runs/spec.md#FR-007",
    "authority": "Approved and merged spec of issue 126: after a restart, items that never started continue. Issue 427 says what that means when a stored document is damaged."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the handling of stored documents that can't be read changes, inside the management app."},
    "intentChanged": {"value": "no", "fact": "Specs 126 and 139 already require runs to continue, conversations to be offered and every finished conversation to get a result."},
    "interaction": {"value": "no", "fact": "Controls, texts and layout stay the same; the list and the results that were missing appear as approved."},
    "interface": {"value": "no", "fact": "No API, event or contract changes."},
    "data": {"value": "no", "fact": "No stored field or format changes, and a damaged document stays as it is."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No trust boundary or validation changes; damaged data is still refused."},
    "privacy": {"value": "no", "fact": "Only the type of an error is logged, under the existing events."},
    "breaking": {"value": "no", "fact": "Undamaged runs behave as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-damaged-test-run-issue` | **Created**: 2026-12-27 | **Status**: Draft

**Input**: "[Bug]: A damaged test run stops other test runs"

**Restores**: FR-007 of [`specs/126-evaluation-runs`](../126-evaluation-runs/spec.md),
and FR-013 and SC-001 of [`specs/139-judge-scoring`](../139-judge-scoring/spec.md).

## User Scenarios & Testing

### User Story 1 - The other runs go on (Priority: P1)

As an editor, I want one damaged test run to leave my other runs alone.

**Independent Test**: Damage one stored document and use the others.

**Acceptance Scenarios**:

1. **Given** three waiting runs, the oldest damaged, **When** the app restarts,
   **Then** the other two run to their end.
2. **Given** three finished runs, one damaged, **When** an editor opens
   **Try it**, **Then** the conversations of the other two are offered.
3. **Given** a finished run with two conversations, one with a damaged answer,
   **When** it is scored, **Then** that conversation gets **Error**, the other
   gets its result, and the run counts as scored.

## Requirements

### Functional Requirements

- **FR-001**: After a restart, a damaged run MUST be skipped and the others MUST continue.
- **FR-002**: **Try it** MUST offer the conversations of all listed runs that can be read.
- **FR-003**: A conversation with a damaged answer MUST get the result **Error**,
  and the other conversations of its run MUST be scored.
- **FR-004**: A skipped run MUST be logged with the type of the error only, and
  damaged documents MUST stay as they are.
- **FR-005**: If the store can't be reached, everything MUST behave as before.

## Success Criteria

### Measurable Outcomes

- **SC-001**: One test per scenario fails without the correction and passes with it.

## Assumptions

- **Try it** also shows **Error** for a conversation with a damaged answer, as
  it does for a damaged dataset.
- Out of scope: a run that is damaged while it is worked on, a run whose number
  can't be read, and repeated log lines for a damaged run that hasn't ended.
