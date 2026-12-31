---
feature: 675-pause-after-first-sentence
gate: clarify
round: 1
status: answered
presentation_id: P675-1
---

# Open questions: clarify round 1

All three questions are answered by @marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/678#issuecomment-8255425447).
The questions with all options are in
[the version that was posted](https://github.com/PerfectThymeTech/allegro/blob/898e72945a42b309393778733d57d25857d13604/specs/675-pause-after-first-sentence/questions.md).

## Ready

None.

## Blocked

None.

## Settled

- Q1: C. An early answer starts as soon as now, and the rest still comes in one piece. A gap because
  an agent writes slowly gets its own issue. Covers:
  [FR-003 and FR-004](spec.md#functional-requirements).
- Q2: B. No probe before the plan. One simple safeguard stays: giving the rest earlier must not cut
  off the first sentence or change the order. A log field says how long the finished rest waited.
  Covers: [FR-005, FR-007 and FR-008](spec.md#functional-requirements).
- Q3: A. The fix stays, and a missed target becomes a new bug issue. @marvinbuss starts the run after
  the next deployment. Covers: [SC-002 and SC-003](spec.md#success-criteria).

## Record of this list

```json
{"gate": "clarify", "revision": "commit:1e2d5929cea0e7955eabbcc658b68d97c55dd3e0", "presentation_id": "P675-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
