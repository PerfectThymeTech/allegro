---
feature: 675-pause-after-first-sentence
gate: clarify
round: 1
status: open
presentation_id: P675-1
---

# Open questions: clarify round 1

Answer in one comment on the pull request, for example
`@copilot P675-1 Q1: A, Q2: A, Q3: A`. You can answer some of them now; the others stay open.
`Q2: yes` accepts the recommendation, and a short answer has at most five words.

**What is known:** the runtime holds a finished rest back until GPT-Live has said its first word
**and** confirmed the first sentence. Without a confirmation it waits 2 seconds after that word. A
trial with a scripted voice showed this. How much of the real pause comes from it, and how much
from GPT-Live itself, isn't known. The fix removes the wait for the confirmation in any case
([details](spec.md#what-was-observed)).

## Ready

## Q1: Start or gap

**Question:** May an early answer start later if that avoids a pause in the middle? (FR-003, FR-004)

Why it matters: the issue asks for both, no gap and an unchanged start. If the agent writes slowly, only one of them can be certain.

**Recommended:** Option A: the start stays as fast as now, and the first part gets longer while it is spoken. More pieces could bring small pauses of their own, which Q2 would show.

| Option | Description |
| --- | --- |
| A | No. The first sentence starts as now, and further finished sentences follow while the agent still writes. A very slow agent can still cause a gap. This replaces "the rest in one piece" from #587 (its Q3). |
| B | Yes. The answer starts only when two sentences are finished. Every early answer starts a little later, but half of them must still be heard within 3.8 and 3.4 seconds. |
| C | No, and the rest still comes in one piece. This is the smallest change, but a slowly written rest keeps its gap. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-003 and FR-004](spec.md#functional-requirements).
Scope, premises and consequences: only early answers whose rest isn't ready in time. It decides when the first part starts and in how many pieces the rest follows.

## Q2: Measuring GPT-Live

**Question:** How do we measure GPT-Live's own share of the pause before the fix is planned? (FR-007)

Why it matters: if GPT-Live itself needs a second to go on, removing our waits alone doesn't reach the target.

**Recommended:** Option A: it answers both questions under "To find out first" before anything is built. I can't reach `int` from here, so somebody with access has to run it.

| Option | Description |
| --- | --- |
| A | I add a small probe next to those of feature 007, and you run it in `int` before I plan. It gives the rest at different moments and measures the confirmation, the pause and whether the first sentence is cut off. It uses fixed, made-up sentences. Your answer allows me to write the probe before the approval; the runtime stays untouched. |
| B | No probe. I plan the fix from what is known, and the recorded run after the merge shows whether it is enough. |
| C | A first pull request adds only the new log times. The fix is planned after a recorded run with them. This is the slowest way, but it measures real calls. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-005 and FR-007](spec.md#functional-requirements).
Scope, premises and consequences: evidence for the cause. With B the plan rests on an assumption about GPT-Live.

## Q3: Missed target

**Question:** What happens if the recorded run after the merge misses the 0.6 seconds? (SC-002)

Why it matters: `int` gets builds only from `main`, so the run comes after the merge, which already closes the issue.

**Recommended:** Option A: a shorter pause is still better for callers, and the new issue starts with real figures.

| Option | Description |
| --- | --- |
| A | The fix stays. You start the run after the rollout, and a missed target becomes a new bug issue with its figures. |
| B | The fix is reverted and this issue is reopened. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [SC-002 and SC-003](spec.md#success-criteria).
Scope, premises and consequences: the acceptance run only. If the answers start later than in run 23 (SC-003), the same rule applies.

## Blocked

None.

## Settled

None.

## Record of this list

```json
{"gate": "clarify", "revision": "commit:1e2d5929cea0e7955eabbcc658b68d97c55dd3e0", "presentation_id": "P675-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
