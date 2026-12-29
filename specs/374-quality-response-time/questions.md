---
feature: 374-quality-response-time
gate: clarify
round: 1
status: answered
presentation_id: P374-1
---

# Open questions: clarify round 1

Answered on 2026-12-29 by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8172640362): Q1: A, Q2: A.

Two choices change the numbers, and the issue leaves them open. Answer both in one pull request
comment that starts with `@copilot`, for example `@copilot P374-1 Q1: A, Q2: yes`. `yes` accepts
the recommendation, and a short answer has at most five words. What you leave out stays open.

```json
{"presentation": {"gate": "clarify", "revision": "commit:1d5af1d601bc53f3264e11217adf83c58f6d30ab", "presentation_id": "P374-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}}
```

## Ready

## Q1: Runs in the line

**Question:** Which finished runs should the small line join when the page shows your draft? (FR-005)

Why it matters: The issue wants to show whether results slip over several versions, but the page shows one draft or version at a time. A run on a draft is visible only to the person who started it.

**Recommended:** Option A: it shows the way over several versions and ends with the number that the page shows.

| Option | Description |
| --- | --- |
| A | Runs on all published versions and on your own drafts, up to the run that the page shows. When the page shows the live version, only runs on published versions |
| B | Only runs on published versions, also for a draft. The draft's own number stands beside the line, not in it |
| C | Only runs on the draft or version that the page shows. The line starts again with each version |
| Short | Your own short answer (5 words or fewer) |

Depends on: none. Covers: [FR-005 and FR-006](spec.md#functional-requirements).
Scope, premises and consequences: Both lines, for the pass rate and the response time. With A, two editors can see different lines for their drafts. With every option, nobody learns of a run on someone else's draft. Runs of the Simulated callers page and single runs are never included.

## Q2: Voice turns that count

**Question:** Which voice turns should count for the response time when the caller and the agent interrupt each other or a call breaks off? (FR-002)

Why it matters: These turns move the number, and they decide whether a run reaches the 20 voice turns that it needs for a value.

**Recommended:** Option A: it measures how long callers really waited. A caller who cuts in later has still waited, as in the numbers of real calls (#350).

| Option | Description |
| --- | --- |
| A | Every turn where the agent is heard after the caller has stopped, also if the caller then cuts in. A turn doesn't count without an answer, or if the agent starts before the caller has stopped. Calls that end as errors don't count at all |
| B | Like A, but an agent who starts before the caller has stopped counts as 0 seconds |
| C | Like A, but the turns before the break of a call that ends as an error count too |
| Short | Your own short answer (5 words or fewer) |

Depends on: none. Covers: [FR-002 and FR-003](spec.md#functional-requirements).
Scope, premises and consequences: Only calls of runs on the Quality page. With B, an agent who often interrupts looks faster. With C, a run reaches 20 voice turns sooner, but the number includes calls that the run counts as errors.
