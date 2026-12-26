---
feature: 165-studio-tools-tab
gate: analyze
round: 5
status: answered
presentation_id: P165-A2
---

# Open questions: analyze pass 5

Presentation ID: **P165-A2**, for the [specification](spec.md), [plan](plan.md) and [tasks](tasks.md) at `4b419be0`.
Answer in one comment on the pull request, for example:

`@copilot P165-A2 Q21: A`

`Q21: yes` accepts the recommendation. This answer doesn't approve the
implementation. That is asked separately once the analysis finds nothing more.

## Analysis scan

```json
{"revision": "4b419be0", "pass": 5, "finding_ids": ["F12"]}
```

## Ready

## Q21: Changes to today's page

**Question:** May this feature change how today's page behaves, or only v2? (F12, CRITICAL)

Why it matters: Deferring the review of the new endpoint to #297 is allowed only if existing behavior is preserved while v2 is off ([constitution X](../../.specify/memory/constitution.md#x-specification-before-code)). Two planned changes also reach today's page, because both pages share the code. It would refuse constraints that aren't a valid schema, which it accepts today. It would also show a tool that left the reviewed catalog, where it fails today.

**Recommended:** Option A: It keeps the deferral possible and matches "Only in v2" in the issue. It costs one switch that the composition sets for v2.

| Option | Description |
| --- | --- |
| A | Only in v2. Both changes, and every other new check, take effect only there. Tests prove that today's page behaves as before. The review stays deferred to #297. |
| B | Also on today's page. Then the review can't be deferred, and the privacy and security review of the endpoint must happen before implementation. |
| Short | Name another behavior. |

Depends on: none. Covers: FR-004, FR-005, the edge case of a tool that left the catalog, [T001 and T004](tasks.md), F12 (CRITICAL).
Scope, premises and consequences: the plan's [proof that v2 stays off](plan.md#constitution-check). Option A changes research, plan, T001 and T004, but not what editors see in v2.

## Settled

- Q1 to Q5: [P165-C1](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272). Q9: [P165-A1](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8105054562). Both decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not personally by @marvinbuss.
- Q6 to Q8 and Q10 to Q20 are agent decisions, listed in the [ledger](gates.md). The approval question will name them.
