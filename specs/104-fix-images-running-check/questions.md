---
feature: 104-fix-images-running-check
gate: implement
round: 2
status: answered
---

# T015: Single-mode traffic evidence

[Round 1 response](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7750973110):
In both stable `Single` observations, the serving revision had
`properties.trafficWeight` present as integer `100`. Neither complete
`2024-03-01` list returned historical revisions. Their field presence and
values are **unverified**, not zero.

## Implementation round 2, Q1: Historical revision traffic weights

**Answer:** The [maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7751181793)
accepts both independently identified serving observations for T015. No
historical rows were available. Their absence no longer blocks merge; only
the live historical observation moves to the deployment maintainer's
[pending follow-up](../../docs/runbooks/image-publishing.md#one-time-follow-up-historical-traffic-weights).
All automated checks remain required. This decision is not fresh approval.

## Implementation approval after analysis pass 2

[Pass 1 decision B](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7742596572)
originally required both observations before merge. Round 2 above supersedes
that timing for historical revisions only.

**Answer:** [@marvinbuss approved implementation](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7743560559)
of the earlier design on 2026-12-15. That approval does not cover revised T015.
