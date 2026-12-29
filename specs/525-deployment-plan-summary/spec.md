# Feature Specification: The approver sees what a deployment changes

**Issue**: [#525](https://github.com/PerfectThymeTech/allegro/issues/525)

**Observed behavior**: Whoever approves a deployment of `int` sees one number, for
example 41. It mixes new objects, updates and outputs, so it can't be compared with
the plan that a pull request announces. About 26 objects are updated on every
deployment, although nobody changed them.

**Expected behavior**: The approver sees how many objects are created, updated,
replaced and deleted, and the addresses of those objects, without any value. A
deployment without a change shows no updates.

```sdd-scope
{
  "repair": true,
  "expected": "The approver of a deployment sees the number and the addresses of the created, updated, replaced and deleted objects without any value, and a deployment with unchanged inputs shows zero planned changes.",
  "source": {
    "kind": "manual",
    "revision": "75a944c342336a734764762a9f4f1026f69ce1e3",
    "reference": "docs/runbooks/environment-bring-up.md#6-repeatability",
    "authority": "Maintained runbook: a repeated deployment must show zero changes. It states FR-026 of spec 004, which predates the gate ledgers. The list for the approver is in neither; issue 525 decides that."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "The person who approves a deployment sees new information."},
    "intentChanged": {"value": "no", "fact": "Issue 525 asks for the list, and FR-026 of spec 004 already asks for zero changes on a repeat."},
    "interaction": {"value": "no", "fact": "No page of the product changes. The approval works as before; the job summary only gains text."},
    "interface": {"value": "no", "fact": "The existing result and its total stay as they are for the workflow that reads them."},
    "data": {"value": "no", "fact": "Nothing stored is read or written differently. The plan stays encrypted in its private place."},
    "access": {"value": "no", "fact": "Who may plan and approve doesn't change."},
    "security": {"value": "yes", "fact": "The public output of a deployment is limited to fixed metadata today. It gains object addresses, and it must never gain a value from the plan."},
    "privacy": {"value": "no", "fact": "Addresses come from the public code and the public variable file and name no person."},
    "breaking": {"value": "no", "fact": "Existing inputs, outputs and failure codes stay valid."},
    "destructive": {"value": "no", "fact": "The rules that block deleting and replacing stay as they are."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous output."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-deployment-approver-view` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "[Bug]: The approver of a deployment sees only one number, and 26 objects are updated every time"

**Restores**: FR-026 of `specs/004-int-environment-setup`, which requires zero planned
changes when a deployment is repeated with unchanged inputs. The list for the approver
is an addition that the issue decides.

## Clarifications

No answers yet. The open questions are in [questions.md](questions.md).

## User Scenarios & Testing

### User Story 1 - See what will change before approving (Priority: P1)

As the person who approves a deployment, I see how many objects it creates, updates,
replaces and deletes, and which ones, so I can compare it with the announced plan.

**Why this priority**: Without it, a surprise among the updates goes unnoticed.

**Independent Test**: Give the plan step a plan with one object per kind of change, an
unchanged object and a changed output that all hold recognizable values, then read the
summary.

**Acceptance Scenarios**:

1. **Given** a plan that creates 9 objects and updates 5, **When** the plan job ends,
   **Then** its summary shows 9 created, 5 updated, 0 replaced and 0 deleted, and lists
   the 14 addresses under their kind of change.
2. **Given** a plan with sensitive and ordinary values, **When** the plan job ends,
   **Then** neither its summary nor its log contains any of them.
3. **Given** a plan that replaces an object for which that is allowed, **When** the plan
   job ends, **Then** the object counts once, as replaced.
4. **Given** a plan that changes only outputs, **When** the plan job ends, **Then** all
   four object counts are 0 and the changed outputs are counted separately.

### User Story 2 - No updates without a change (Priority: P2)

As the person who approves a deployment, I see no updates when nothing changed, so
every listed object deserves a look.

**Why this priority**: The list of User Story 1 is needed to find the cause.

**Independent Test**: Deploy `int` twice with unchanged inputs. The second plan shows zero
changes.

**Acceptance Scenarios**:

1. **Given** a deployed `int` with unchanged inputs, **When** it is planned again,
   **Then** the plan shows zero changes.

### Edge Cases

- A plan without changes: the summary says so instead of showing empty lists.
- An address with characters that have a meaning in the summary's formatting is shown
  literally and can't change the layout.
- A plan with more addresses than a summary can hold: the counts stay complete, and the
  summary says how many addresses it leaves out.
- The summary can't be written, for example on a workstation: the plan works as before.
- Objects that are only read aren't changes and aren't listed.

## Requirements

### Functional Requirements

- **FR-001**: The summary of the plan job MUST show the number of created, updated,
  replaced and deleted objects separately. A replaced object counts once, as replaced.
- **FR-002**: The summary MUST list the address of every counted object under its kind
  of change.
- **FR-003**: Neither the summary nor the log may contain a value from the plan.
  [NEEDS CLARIFICATION: Q2, whether names of changed settings may be shown]
- **FR-004**: The summary MUST show the number of changed outputs separately from the
  objects.
- **FR-005**: The existing total, the hashes, the failure codes and the rules that block
  deleting and replacing MUST stay unchanged.
- **FR-006**: The summary MUST be readable before the approval is requested.
  [NEEDS CLARIFICATION: Q3, whether a stopped plan shows it too]
- **FR-007**: A deployment of `int` with unchanged inputs MUST show zero planned changes.
  The cause MUST be fixed where it arises, not with a general rule that ignores changes.
  [NEEDS CLARIFICATION: Q1, whether this pull request delivers it]
- **FR-008**: The runbook of the delivery MUST describe the summary and what it leaves out.

Visual decision: not required, because no page of the product changes.

Diagram decision: required. The runbook's delivery diagram gains the summary that the
reviewer reads.

## Success Criteria

### Measurable Outcomes

- **SC-001**: For a plan with every kind of change, all counts and addresses in the
  summary match the plan.
- **SC-002**: Zero values of a plan with marked values appear in the summary or the log.
- **SC-003**: The approver can compare the counts with an announcement such as "9 to add,
  5 to change, 0 to destroy" without calculating.
- **SC-004**: A repeated deployment of `int` with unchanged inputs shows zero changes.
- **SC-005**: The existing tests of the delivery pass.

## Assumptions

- Addresses are public already: they come from the public code and variable file.
- The repeated updates started between 11 November 2026, when
  [a repeat planned zero changes](../../docs/acceptance/int-environment.md), and
  24 November 2026, when
  [a plan showed 28](https://github.com/PerfectThymeTech/allegro/actions/runs/45443766626).
  The provider upgrade of 30 November therefore didn't start them.
- A deployment can only be planned from `main`, so the new summary shows the repeated
  updates only after a merge.
- Out of scope: the encrypted plan and its storage, who approves, and the allowed
  exceptions for deleting and replacing.
