---
feature: 227-package-origin-guard
gate: analyze
round: 1
status: open
---

# Analysis pass 1: first push to a new branch

[Q1–Q3](https://github.com/PerfectThymeTech/allegro/pull/235#issuecomment-7777615611)
and [Q4–Q5](https://github.com/PerfectThymeTech/allegro/pull/235#issuecomment-7778595432)
are [recorded in the spec](spec.md#clarifications). All 15 requirements and
five success criteria map to [tasks](tasks.md). One conflict remains before
implementation approval can be requested.

## Q6: First push without a verified starting point

**Question:** When pushing a new branch with complete local history but no verified record of which commits the destination already has, should the guard scan the entire branch or stop until that record is available? (I1, HIGH)

Why it matters: A stale local record or a different remote could hide a contaminated commit that has never reached this destination.

**Recommended:** Option A: Scan all commits reachable from the new tip when no baseline can be verified. This covers first publication even to an empty destination without trusting stale records.

The [edge case](spec.md#edge-cases) excludes commits on *any* remote
reference, and the [assumptions](spec.md#assumptions) treat missing references
as missing history. The [push contract](contracts/publication.md#git-boundaries)
instead distinguishes an unknown destination baseline from missing commits.

| Option | Description |
| --- | --- |
| A | Align the spec with the contract: exclude only verified destination history, otherwise scan the entire new branch. Cover empty, stale and different remotes in T004/T006. |
| B | Require a verified destination baseline, including proof of an empty destination. Align the spec, contract and T004/T006 to block until verified. |
| Short | Provide a different resolution in ten words or fewer. |

Both options block missing ancestry and leave the agreed PR and repository
checks unchanged. Reply on [PR #235](https://github.com/PerfectThymeTech/allegro/pull/235)
with `@copilot Q6: A` or your choice. This is not implementation approval.
