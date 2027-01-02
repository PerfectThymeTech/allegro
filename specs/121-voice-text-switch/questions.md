---
feature: 121-voice-text-switch
gate: clarify
round: 2
status: answered
presentation_id: P121C2
---

# Open questions: clarify round 2

Q5 was answered by marvinbuss on 2027-01-02 with option A in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8305565217): at most 460 new
lines, and no issue for the other parts for now. Nothing is open.

## Ready

## Q5: Size and scope

**Question:** Which parts of the feature should be built now, as all of them together need about 885 new lines instead of 400?

Why it matters: You asked for the numbers without three parts before anyone asks for more lines. Even without all three, the feature needs slightly more than 400.

| Version | New lines of product code | Plan with |
| --- | --- | --- |
| Everything in the issue | about 885 (estimate) | 935 |
| Without going on by text after a lost connection | about 775 (estimate) | 825 |
| Also without one entry for both channels; two entries name each other | about 670 (estimate) | 720 |
| Also without the switch from text to voice | 410 (counted in a trial copy) | 460 |

The estimates can be wrong by more than the 50 lines on top. The [plan](plan.md) names the lines for each file.

**Recommended:** Option A: It is the smallest version that keeps the two entries that name each other, which you named as the minimum, and it was written as a trial and counted. It brings the main case of the issue: going on by chat where the call ended.

| Option | Description |
| --- | --- |
| A | Only the switch from voice to text, with two entries in Conversations that name each other. Plan with at most 460 new lines (410 counted, 50 for what the trial leaves out). |
| B | Like A, but the two entries don't name each other. Plan with at most 385 new lines, so it fits into 400. |
| C | Both directions, with two entries that name each other, but not after a lost connection. Plan with about 720 new lines. |
| D | Everything in the issue. Plan with about 935 new lines. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001, FR-004, FR-005, FR-008, FR-010, FR-013, SC-001 and SC-004 in the [spec](spec.md).
Consequences: With A or B the switch goes only from voice to text, once in a conversation. The other parts then need an issue of their own. The spec and the plan follow your answer, and the trial copy isn't part of this pull request.

## Blocked

None.

## Settled

Answered by marvinbuss on 2027-01-02 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8304865724). The full texts
are in [round 1](https://github.com/PerfectThymeTech/allegro/blob/5406b7c7b0bc2ba6bbf93cd7df838c91d468aa28/specs/121-voice-text-switch/questions.md).

- Q1: option A. The latest exchanges word for word, up to a fixed size. For anything older, the voice asks the agents, which know everything.
- Q2: option A. Only in memory: during the call, and for up to 10 minutes after a lost connection. They are stored once the person goes on by text. If the service itself restarts during the call, they are lost and the conversation can't go on.
- Q3: option A. No. The test ends as today. To go on by text, the person switches before.
- Q4: option A. The switch happens at once, and the unfinished answer is dropped. The agent knows the question and that it is still open. A step that already ran isn't repeated on its own.

With option A or B of Q5, the answer to Q1 and the 10 minutes in Q2 aren't needed
yet. They stay valid for the parts that are built later.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:d0c59e37dd4e109fa00a843ec07c8e40c2c82040",
  "presentation_id": "P121C2",
  "ready_ids": [
   "Q5"
  ],
  "prior_ids": [
   "P121C1"
  ]
 },
 "choices": [
  {
   "feature": "121-voice-text-switch",
   "id": "Q5",
   "question": "Which parts of the feature should be built now, as all of them together need about 885 new lines instead of 400?",
   "decision": "scope-of-the-first-version",
   "scope": "The whole feature.",
   "premises": [
    "The limit is about 400 new lines of product code, tests not counted.",
    "A trial copy of the smallest version has 410 new lines. The larger versions are estimates.",
    "The smallest version leaves out the lost connection, the one entry for both channels and the switch from text to voice."
   ],
   "consequences": "With A or B the switch goes only from voice to text, once in a conversation. The other parts then need an issue of their own.",
   "prerequisites": [],
   "options": {
    "A": "Only the switch from voice to text, with two entries in Conversations that name each other. Plan with at most 460 new lines (410 counted, 50 for what the trial leaves out).",
    "B": "Like A, but the two entries don't name each other. Plan with at most 385 new lines, so it fits into 400.",
    "C": "Both directions, with two entries that name each other, but not after a lost connection. Plan with about 720 new lines.",
    "D": "Everything in the issue. Plan with about 935 new lines.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is the smallest version that keeps the two entries that name each other, which you named as the minimum, and it was written as a trial and counted. It brings the main case of the issue: going on by chat where the call ended.",
   "requirements": [
    "spec.md#functional-requirements",
    "plan.md"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:d0c59e37dd4e109fa00a843ec07c8e40c2c82040",
    "presentation_id": "P121C2",
    "status": "ready"
   }
  }
 ]
}
```
