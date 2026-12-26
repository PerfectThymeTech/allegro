---
feature: 147-overview-live-now
gate: analyze
round: 3
status: answered
---

# Open questions: implementation approval

Answer with one comment on [the pull request](https://github.com/PerfectThymeTech/allegro/pull/367),
for example `@copilot Q7: A`. This one needs @marvinbuss's own answer, because it confirms
the first-round answers and defers an independent review (constitution X and XI).

## Q7: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `811c024e` for implementation, and defer the independent security review of what testers can see to #297? Approving also confirms these answers that Copilot gave for you under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685): Q1: follow the two images, without **Open conversations** and "switched mid-call"; Q2: no new diagram; Q3: a conversation without a community says "Default"; Q4: the security review waits for #297. It also confirms two agent decisions: Q5: on other pages the badge keeps its value for up to 40 seconds (it refreshes only every 30, so a 30-second limit would make it disappear each time); Q6: the browser gets the time of its own request back (it needs it to work out how old the values are).

Why it matters: testers will see the published names of the agents and communities in use, which their browsers can't read today. Until the review is done under #297, nobody may switch v2 on. Implementation starts automatically once you approve.

**Recommended:** Option A: v2 is off everywhere, the legacy console gets none of this, nothing is stored, and a revert removes it.

| Option | Description |
| --- | --- |
| A | Approve, confirm the decisions above and defer the security review to #297 |
| B | Security review first: implementation waits for an independent reviewer |
| C | Request changes (describe them, or name a decision to overturn) |

**Answer:** A, on 2026-12-26 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/367#issuecomment-8089402173) from @marvinbuss's account. Copilot decided it under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685); it is not a personal decision by him. It doesn't cover merging or switching v2 on.

## Earlier rounds

Clarify round 1 (Q1 to Q4) is answered in the
[spec](spec.md#clarifications) and the [ledger](gates.md#history).
