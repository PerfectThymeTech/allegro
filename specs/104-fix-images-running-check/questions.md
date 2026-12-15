---
feature: 104-fix-images-running-check
gate: implement
round: 1
status: open
---

# T015: Single-mode traffic evidence

## Q1: Revision traffic weights

**Question:** After an authorized read-only check of all `2024-03-01` revision
list pages on an existing stable `Single` app, was `properties.trafficWeight`
present and what values did you observe for the known serving revision and
for each historical revision? Report only presence and values by role.

Follow the [one-time check](quickstart.md#t015-one-time-compatibility-check-before-merge).
Identify the roles independently of age and weight. Do not deploy or change
traffic. Reply on PR #195 using this format:

`@copilot Q1: serving: <presence and value>; historical: <presence and value for each>`

Do not include identifiers, raw responses, settings or credentials. Report
missing fields as absent, not zero. If the check is inconclusive, say so.
T015 and merge remain blocked without evidence of a positive integer for the
serving revision and explicit zeros for all historical revisions. A different
response shape requires revision and retesting.

## Implementation approval after analysis pass 2

[Pass 1 decision B](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7742596572)
resolved C1 in the plan for verification. The [one-time compatibility check](quickstart.md#t015-one-time-compatibility-check-before-merge)
remains outstanding at T015 before merge, not before T010.

**Answer:** [@marvinbuss approved implementation](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7743560559)
of the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) on 2026-12-15.
This does not authorize agent access to Azure or deployment and does not satisfy T015.
