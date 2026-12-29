---
feature: 510-end-of-voice-call
gate: clarify
round: 1
status: answered
presentation_id: P510C1
---

# Open questions: clarify round 1

Presentation ID: **P510C1**

**Answered** with Q1: A, Q2: A and Q3: A in a
[comment on pull request #530](https://github.com/PerfectThymeTech/allegro/pull/530#issuecomment-8171293277),
see the [clarifications](spec.md#clarifications). The list below stays as it was
published.

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P510C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

This follows from the rule in the issue, so it isn't a question: **End call** or a
new live version doesn't change the result once the call is over, also while its
last parts are still being stored. Today both can.

## Ready

## Q1: Which endings keep the cut-off part

**Question:** Which endings of a call keep the part that was still being spoken?

Why it matters: The issue decides this for a caller that leaves. When the time is up in the middle of an answer, the start of that answer is lost today. The same goes for a goodbye of Allegro that the end cuts off.

**Recommended:** Option A. It fits "what was heard until the end is kept" and leaves **End call** as #156 describes it.

| Option | Description |
| --- | --- |
| A | Every normal end keeps it, for both sides: the caller leaves, a limit is reached, or Allegro ends the call. After End call, a new live version or an error it is dropped, as today. |
| B | Only when the caller leaves, as today. The documentation names this exception. |
| C | Every end keeps it, also End call, a new live version and an error. This changes the rule of #156 that End call drops the unfinished part. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-003 and FR-005 in the [spec](spec.md).

## Q2: Storage that stays slow after the end

**Question:** What should happen when the storage still does not answer after the time is up?

Why it matters: Today the call then ends as an error and the last parts are lost. In my test this happened with a delay of 20 seconds for each part.

**Recommended:** Option A. No part is lost while the app runs, and the result is always right. The app already waits like this to store the result itself.

| Option | Description |
| --- | --- |
| A | The call ends on time for both sides. The app keeps trying until the last parts and the result are stored. Until then the page shows the call as running. If the app restarts before that, the call shows as interrupted, as today. |
| B | The app waits up to one second longer, then stores Limit of minutes. Parts that are not stored by then are missing, and the page does not say so. |
| C | As today: the call ends as an error when a part could not be stored in time. This makes an exception to the rule that the first reason is the result. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001, FR-002 and FR-004 in the [spec](spec.md).

## Q3: The first real voice call

**Question:** Did the first real voice call in int show anything about the end of a call that belongs in this issue?

Why it matters: The issue asks to add it if it is small. I can't see `int`, and I found no result of a voice call in #510 or #527, the issue about the second test there.

**Recommended:** Option A. The two known cases can be corrected now, and a later finding gets its own issue.

| Option | Description |
| --- | --- |
| A | No, or not tested yet: add nothing here. |
| B | Yes: add what you describe in the same comment. I then check whether it is small and about the end of a call. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: the scope of the spec in the [spec](spec.md).

## Blocked

None.

## Settled

None.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:85aa1372726761877ef7bec7a26494b289df8fc3",
  "presentation_id": "P510C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "510-end-of-voice-call",
   "id": "Q1",
   "question": "Which endings of a call keep the part that was still being spoken?",
   "decision": "cut-off-part",
   "scope": "Voice calls with simulated callers.",
   "premises": [
    "The issue keeps the part when the caller leaves.",
    "#156 FR-009 drops the unfinished message after an end by hand."
   ],
   "consequences": "Decides which words the transcript of a call holds and what the documentation says.",
   "prerequisites": [],
   "options": {
    "A": "Every normal end keeps it, for both sides: the caller leaves, a limit is reached, or Allegro ends the call. After End call, a new live version or an error it is dropped, as today.",
    "B": "Only when the caller leaves, as today. The documentation names this exception.",
    "C": "Every end keeps it, also End call, a new live version and an error. This changes the rule of #156 that End call drops the unfinished part.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It fits \"what was heard until the end is kept\" and leaves **End call** as #156 describes it.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#edge-cases"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:85aa1372726761877ef7bec7a26494b289df8fc3",
    "presentation_id": "P510C1",
    "status": "ready"
   }
  },
  {
   "feature": "510-end-of-voice-call",
   "id": "Q2",
   "question": "What should happen when the storage still does not answer after the time is up?",
   "decision": "slow-storage",
   "scope": "Voice calls with simulated callers.",
   "premises": [
    "The first reason that ends a call is its result.",
    "The call itself ends within two seconds of its limit.",
    "The app already tries to store the result until the storage answers."
   ],
   "consequences": "Decides whether the last parts can be missing and how long the page can show a finished call as running.",
   "prerequisites": [],
   "options": {
    "A": "The call ends on time for both sides. The app keeps trying until the last parts and the result are stored. Until then the page shows the call as running. If the app restarts before that, the call shows as interrupted, as today.",
    "B": "The app waits up to one second longer, then stores Limit of minutes. Parts that are not stored by then are missing, and the page does not say so.",
    "C": "As today: the call ends as an error when a part could not be stored in time. This makes an exception to the rule that the first reason is the result.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "No part is lost while the app runs, and the result is always right. The app already waits like this to store the result itself.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#edge-cases"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:85aa1372726761877ef7bec7a26494b289df8fc3",
    "presentation_id": "P510C1",
    "status": "ready"
   }
  },
  {
   "feature": "510-end-of-voice-call",
   "id": "Q3",
   "question": "Did the first real voice call in int show anything about the end of a call that belongs in this issue?",
   "decision": "int-findings",
   "scope": "The scope of this issue.",
   "premises": [
    "The issue asks to add small findings about the end of a call.",
    "No result of a real voice call is recorded in the issues that were read."
   ],
   "consequences": "Can add a requirement to this feature.",
   "prerequisites": [],
   "options": {
    "A": "No, or not tested yet: add nothing here.",
    "B": "Yes: add what you describe in the same comment. I then check whether it is small and about the end of a call.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The two known cases can be corrected now, and a later finding gets its own issue.",
   "requirements": [
    "spec.md#clarifications"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:85aa1372726761877ef7bec7a26494b289df8fc3",
    "presentation_id": "P510C1",
    "status": "ready"
   }
  }
 ]
}
```
