# Feature Specification: The approver sees what a deployment changes

**Issue**: [#525](https://github.com/PerfectThymeTech/allegro/issues/525)

**Observed behavior**: Whoever approves a deployment of `int` sees one number, for
example 41. It mixes new objects, updates and outputs, so it can't be compared with
the plan that a pull request announces. About 26 objects are updated on every
deployment, although nobody changed them.

**Expected behavior**: The approver sees how many objects a plan adds, changes and
destroys, which objects are replaced, and the addresses of all of them, without any
value. The repeated updates get their own issue, which the maintainer opens with the
addresses that this list shows after the next deployment.

```sdd-scope
{
  "repair": false,
  "expected": "The approver of a deployment sees the number and the addresses of the added, changed, replaced and destroyed objects and the names of the changed settings, without any value.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "The person who approves a deployment sees new information."},
    "intentChanged": {"value": "yes", "fact": "The runbook of the delivery says today that a plan shows only its hash and the number of changes. Issue 525 asks for more."},
    "interaction": {"value": "no", "fact": "No page of the product changes. The approval works as before; the job summary only gains text."},
    "interface": {"value": "no", "fact": "The existing result and its total stay as they are for the workflow that reads them."},
    "data": {"value": "no", "fact": "Nothing stored is read or written differently. The plan stays encrypted in its private place."},
    "access": {"value": "no", "fact": "Who may plan and approve doesn't change."},
    "security": {"value": "yes", "fact": "The public output of a deployment is limited to fixed metadata today. It gains object addresses and names of settings, and it must never gain a value from the plan."},
    "privacy": {"value": "no", "fact": "Addresses come from the public code and the public variable file and name no person."},
    "breaking": {"value": "no", "fact": "Existing inputs, outputs and failure codes stay valid."},
    "destructive": {"value": "no", "fact": "The rules that block deleting and replacing stay as they are."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous output."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-deployment-approver-view` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "[Bug]: The approver of a deployment sees only one number, and 26 objects are updated every time"

**Restores**: No recorded requirement. The list is an addition that the issue decides.
Zero changes on a repeat (FR-026 of `specs/004-int-environment-setup`) stays with the
follow-up issue.

## Clarifications

### Session 2026-12-29

Answers of @marvinbuss to `P525-1` in [this comment](https://github.com/PerfectThymeTech/allegro/pull/528#issuecomment-8169036522):

- Q: Should this pull request deliver only the list, and a follow-up issue the fix of the 26 repeated updates? → A: Only the list here. The maintainer opens the follow-up issue with the addresses after the next deployment. (Q1, FR-007)
- Q: May the list also name the changed settings of an updated object? → A: Yes, only of the first level and only names from the public documentation of the provider. Never a value, never a name from inside a setting. (Q2, FR-003, FR-009)
- Q: Should the list also appear for a stopped plan? → A: Yes, marked as stopped. (Q3, FR-006)

Settled by the agent within the agreed scope:

- Q: Does a setting count as changed when its new value is known only after the deployment? → A: Yes, otherwise the list could hide why an object is updated. It shows the name only. (FR-009) (agent decision Q4)

Given with the answers, not asked:

- The numbers come first, in one line that can be compared with a pull request, such as "9 to add, 5 to change, 0 to destroy". Outputs are counted separately, and the existing total stays in the output. (FR-001, FR-004, FR-005)
- A replacement counts as one to destroy and one to add, and is named as such. (FR-001)

## User Scenarios & Testing

### User Story 1 - See what will change before approving (Priority: P1)

As the person who approves a deployment, I see how many objects it adds, changes and
destroys, and which ones, so I can compare it with the announced plan.

**Why this priority**: Without it, a surprise among the updates goes unnoticed.

**Independent Test**: Give the plan step a plan with one object per kind of change, an
unchanged object and a changed output that all hold recognizable values, then read the
summary.

Acceptance scenarios: the six below cover the counts, the list, replacements, outputs, names of settings and stopped plans.

1. **Given** a plan that creates 9 objects and updates 5, **When** the plan job ends,
   **Then** its summary starts with "9 to add, 5 to change, 0 to destroy" and lists the
   14 addresses under their kind of change.
2. **Given** a plan with sensitive and ordinary values, **When** the plan job ends,
   **Then** neither its summary nor its log contains any of them.
3. **Given** a plan that only replaces one object for which that is allowed, **When** the
   plan job ends, **Then** its summary starts with "1 to add, 0 to change, 1 to destroy"
   and lists the object once, as replaced.
4. **Given** a plan that changes only outputs, **When** the plan job ends, **Then** all
   three object counts are 0 and the changed outputs are counted separately.
5. **Given** a plan that changes one entry inside the setting `tags` of an object,
   **When** the plan job ends, **Then** the list shows `tags` next to the address, and
   neither the name nor the value of the entry.
6. **Given** a plan that is stopped because of its changes, **When** the plan job fails,
   **Then** its summary has the same numbers and list, marked as stopped with the reason
   code, and the reason code in the log stays as it is.

### Edge Cases

- A plan without changes: the summary says so instead of showing empty lists.
- An address with characters that have a meaning in the summary's formatting is shown
  literally and can't change the layout.
- A plan with more addresses than a summary can hold: the counts stay complete, and the
  summary says how many addresses it leaves out. Destroyed and replaced objects come
  first, so they are left out last.
- A plan whose content can't be interpreted is stopped as before, and the summary shows no
  numbers that could be wrong.
- The summary can't be written, for example on a workstation: the plan works as before.
- Objects that are only read aren't changes and aren't listed.

## Requirements

### Functional Requirements

- **FR-001**: The summary of the plan job MUST start with the number of objects to add, to
  change and to destroy, in one line worded like the announcement in a pull request. A
  replaced object counts as one to add and one to destroy, and the summary MUST name it
  as replaced.
- **FR-002**: The summary MUST list the address of every counted object once, under its
  kind of change: destroyed, replaced, added or changed.
- **FR-003**: Neither the summary nor the log may contain a value from the plan, or a name
  from inside a setting.
- **FR-004**: The summary MUST show the number of changed outputs separately from the
  objects.
- **FR-005**: The existing total, the hashes, the failure codes and the rules that block
  deleting and replacing MUST stay unchanged.
- **FR-006**: The summary MUST be readable before the approval is requested. A
  plan that is stopped because of its changes MUST show it too, marked as stopped.
- **FR-007**: Not part of this feature. A deployment with unchanged inputs that shows zero
  changes is the subject of the follow-up issue.
- **FR-008**: The runbook of the delivery MUST describe the summary and what it leaves out.
- **FR-009**: For a changed object, the summary MUST name the settings that change: only
  names of the first level, as the public documentation of the provider lists them. A
  setting whose new value is known only after the deployment counts as changed.

Visual decision: not required, because no page of the product changes.

Diagram decision: required. The runbook's delivery diagram gains the summary that the
reviewer reads.

## Success Criteria

### Measurable Outcomes

- **SC-001**: For a plan with every kind of change, all counts and addresses in the
  summary match the plan.
- **SC-002**: For a plan with marked values and marked names inside its settings, none of
  them appears in the summary or the log.
- **SC-003**: The approver can compare the counts with an announcement such as "9 to add,
  5 to change, 0 to destroy" without calculating.
- **SC-004**: The existing tests of the delivery pass.

## Assumptions

- Addresses are public already: they come from the public code and variable file. This
  includes the identity in the addresses of the state storage's rights.
- The repeated updates started between 11 November 2026, when
  [a repeat planned zero changes](../../docs/acceptance/int-environment.md), and
  24 November 2026, when
  [a plan showed 28](https://github.com/PerfectThymeTech/allegro/actions/runs/45443766626).
  The provider upgrade of 30 November therefore didn't start them.
- A deployment can only be planned from `main`, so the new summary shows the repeated
  updates only after a merge. These facts are for the follow-up issue.
- Out of scope: the cause of the repeated updates, the encrypted plan and its storage, who
  approves, and the allowed exceptions for deleting and replacing.
