---
feature: 161-overview-traffic-routing
gate: clarify
round: 1
status: answered
presentation_id: P161-1
---

# Open questions: clarify round 1

One decision needs a person before planning starts. Answer with one comment on
[the pull request](https://github.com/PerfectThymeTech/allegro/pull/417) that starts
with `@copilot`, for example `@copilot P161-1 Q1: A`. `Q1: yes` accepts the
recommendation, and a different answer of up to five words is fine too.

Scanned: the [spec](spec.md) at `97810a0a`. Everything else follows from the issue or is
listed under [Assumptions](spec.md#assumptions).

## Ready

## Q1: Handed back to routing

**Question:** In "Where calls go", how should we count a conversation that a community handed back to routing without answering, and that the Routing agent then ended with a goodbye? (FR-005)

Why it matters: the issue asks for two things that conflict here. Such a conversation
should count once, for its first community. But the totals that the Overview already
reads count it twice, under that community and under "Ended at routing", and don't say
how often that happens. The issue also rules out a second read.

Example: 10 conversations, 6 for Billing, 3 for Support and 1 that ended at routing.
If one of the 6 was also handed back and ended at routing, the list counts 11 and shows
Billing 55 %, Support 27 %, Ended at routing 18 % instead of 60 %, 30 % and 10 %.

**Recommended:** Option A: it keeps the single read that the issue decided, and only this path is affected. I have no figures on how often it happens. The rows still add up to 100 %.

| Option | Description |
| --- | --- |
| A | Use the totals as they are. The conversation counts in both rows, and the documentation says so |
| B | Count it only for its first community. Exact, but needs one more read of the totals for each range, at most once a minute |
| Short | Provide a different short answer (up to 5 words) |

**Answer:** A, in [this reply](https://github.com/PerfectThymeTech/allegro/pull/417#issuecomment-8109597164).
Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
not a personal decision of @marvinbuss.

Depends on: none. Covers: [FR-005](spec.md#functional-requirements) and FR-006.
Scope, premises and consequences: only **Where calls go**. Both options leave the runtime
and the chart unchanged. B needs an exception to "no second read" in the issue.

## Blocked

None.

## Settled

None.

## Presentation

```json
{"gate": "clarify", "revision": "commit:97810a0a", "presentation_id": "P161-1", "ready_ids": ["Q1"], "prior_ids": []}
```
