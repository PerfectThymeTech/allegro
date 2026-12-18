---
feature: 119-evaluation-foundation
gate: analyze
round: 7
status: open
---

# Approval request: empty private storage only

## Q1: Storage-only implementation

**Question:** Do you approve the storage-only spec, plan and tasks at d92166f4 for offline implementation, starting with T062?

Why it matters: approval starts removal of the mixed draft's application,
bindings, grants and deletion paths. The target is seven empty private
storage/network resources explicitly selected in `int`, zero additions
when unconfigured, no data, workload, expiry or new access. The existing
code has not yet been reduced to that boundary.

**Recommended:** A for the bounded offline implementation only.

| Option | Decision |
| --- | --- |
| A | Approve the [exact design and tasks](https://github.com/PerfectThymeTech/allegro/tree/d92166f421e619fe3b9ccb8790cdcef67dcb188d/specs/119-evaluation-foundation) for T062, T065 and T064. Stop on broader effects or uncertain isolation. |
| B | Request changes; implementation remains blocked. |

On [#183](https://github.com/PerfectThymeTech/allegro/pull/183), reply
`@copilot approve` or `@copilot Q1: B` with changes. Neither response
authorizes a deployment, grant, deletion, release, activation or merge.

## Analysis pass 7

All active requirements and criteria have coverage. No unresolved
design findings, accepted risks or unchecked checklist items. This is not
a successful infrastructure test, implementation or operational sign-off.

| Scope | Tasks |
| --- | --- |
| FR-023/034/036, SC-009/018: empty private resources, opt-in, no active paths | T062, T065, T064 |
| FR-037/038, SC-020: safe transitions, limits, documentation and recovery | T062, T065, T064 |
| Four constrained configuration fields in [the storage inventory](data-model.md) | T062 |

## Superseded round 5

The maintainer selected the narrow storage increment in #183. The
[prior combined question](https://github.com/PerfectThymeTech/allegro/blob/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation/questions.md)
is superseded here, **not** answered as approval. [#273](https://github.com/PerfectThymeTech/allegro/issues/273)
retains Option A, review evidence and the pre-intake controls. Prior
approvals and conditional deferrals do not apply to the new design.
