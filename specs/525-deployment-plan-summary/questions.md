---
feature: 525-deployment-plan-summary
gate: clarify
round: 1
status: answered
presentation_id: P525-1
---

# Open questions: clarify round 1

Presentation ID: **P525-1**

Three decisions need a person. Answer them in one comment on
[the pull request](https://github.com/PerfectThymeTech/allegro/pull/528). To accept all recommendations:
`@copilot P525-1 Q1: A, Q2: B, Q3: A`

You can also answer only some of them; the others stay open. This answer doesn't approve the implementation.

## Presentation

```json
{"gate": "clarify", "revision": "commit:e104a6634adce610e3ba33e54548416e0fdd096f", "presentation_id": "P525-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

## Ready

## Q1: Repeated updates

**Question:** Should this pull request deliver only the list for the approver, and a follow-up issue the fix of the 26 repeated updates? (FR-007)

Why it matters: merging this pull request closes #525. The deployment workflow plans only from `main`, so the new list can show the 26 objects only after the merge.

**Recommended:** Option A: The list helps every approver at once, and the cause can then be fixed from facts instead of a guess.

| Option | Description |
| --- | --- |
| A | Only the list here. After the next deployment, you open a follow-up issue with the 26 addresses, and FR-007 moves there |
| B | Both here. Someone with access to the private plans reads the latest one and posts the 26 addresses and the names of the changed settings, without values. This pull request waits for that |
| Short | Your own answer (5 words or fewer) |

Depends on: nothing. Covers: FR-007 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/e104a6634adce610e3ba33e54548416e0fdd096f/specs/525-deployment-plan-summary/spec.md#functional-requirements).

Scope: FR-007 and what closing issue 525 means. Premises: A deployment can only be planned from main; The addresses of the 26 objects are only in the private plan. Consequences: Decides whether issue 525 closes before the repeated updates are fixed.

## Q2: Names of changed settings

**Question:** May the list also name the changed settings of an updated object, for example "tags", but never their values? (FR-003)

Why it matters: an address shows which object is updated, but not why. The issue asks for numbers and addresses only, and the log is public.

**Recommended:** Option B: Without the names, someone still has to open the private plan to find the cause. Only the setting's own name from the public provider documentation is shown, nothing from inside it, such as the name of a single tag.

| Option | Description |
| --- | --- |
| A | Numbers and addresses only, as the issue says |
| B | Also the names of the changed settings of updated objects |
| Short | Your own answer (5 words or fewer) |

Depends on: nothing. Covers: FR-003 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/e104a6634adce610e3ba33e54548416e0fdd096f/specs/525-deployment-plan-summary/spec.md#functional-requirements).

Scope: FR-003, for updated objects only. Premises: The log is public; An address alone doesn't tell why an object is updated. Consequences: Decides whether the public list can show the cause of an update.

## Q3: Stopped plans

**Question:** Should the list also appear when the plan step stops because of its changes? (FR-006)

Why it matters: the step stops when a run with `expect_no_changes` finds changes, or when a plan deletes something that isn't allowed. Today such a run shows only a reason code, so nobody sees which objects caused it.

**Recommended:** Option A: That is when somebody has to find the objects. The run still stops, and the list follows the same rules about values.

| Option | Description |
| --- | --- |
| A | Yes, also for a stopped plan, marked as stopped |
| B | No, only for a plan that waits for approval |
| Short | Your own answer (5 words or fewer) |

Depends on: nothing. Covers: FR-006 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/e104a6634adce610e3ba33e54548416e0fdd096f/specs/525-deployment-plan-summary/spec.md#functional-requirements).

Scope: FR-006, for plans that never reach an approver. Premises: Today such a run shows only a reason code. Consequences: Decides whether a failed check names the objects behind it.

## Blocked

None.

## Settled

None.
