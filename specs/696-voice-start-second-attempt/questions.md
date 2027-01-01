---
feature: 696-voice-start-second-attempt
gate: clarify
round: 1
status: answered
presentation_id: P697C1
---

# Open questions: clarify round 1

Presentation ID: **P697C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P697C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Refusals that count

**Question:** Should every refusal by the voice service get a second attempt, except a refused sign-in?

Why it matters: The issue names `model_not_deployed` and "refuses a start" in general. The service can also refuse for other reasons, for example too many requests or a request that it calls invalid. A second attempt rarely helps with an invalid request.

**Recommended:** Option A: It is what the issue says and the simplest rule. I know of no published list of the service's codes, so a list of ours could miss the next short fault. The cost is one more attempt for a start that would fail anyway.

| Option | Description |
| --- | --- |
| A | Yes, every refusal except a refused sign-in. This includes too many requests and faults of the service. |
| B | Every refusal except a refused sign-in and a request that the service calls invalid. |
| C | Only a fixed list: model not deployed, too many requests, and faults of the service. An unknown code gets no second attempt. |

Depends on: none. Covers: FR-001 and FR-002 in the [spec](spec.md).

## Q2: Pause before the second attempt

**Question:** How long should the runtime wait before the second attempt?

Why it matters: In `int`, the next start worked a few seconds later. We don't know whether one right after the refusal would have worked. The caller waits in silence meanwhile, and both attempts must fit in the ten seconds of a start.

**Recommended:** Option A: It gives a short fault a moment to pass, and the caller barely notices it. If too little time is left for the pause, there is no second attempt.

| Option | Description |
| --- | --- |
| A | One second. |
| B | No wait. The caller waits least, but the same fault may still be there. |
| C | Three seconds. This is closest to what was seen in int, but the silence is clearly noticeable. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-003 in the [spec](spec.md).

## Q3: End of the first attempt

**Question:** May the second attempt begin although the service never confirmed the end of the first one, with the log entry about the second attempt as the only record of that?

Why it matters: Today, only the service's message that a session is closed counts as proof, and a refused start never gets it. Without an exception, no second attempt is possible. After a broken connection, the service may even have begun a session that we don't know about.

**Recommended:** Option A: The runtime closes the first connection before the second attempt, and the project already relies on the service ending a session when its connection closes. The call itself then ends cleanly, so it shouldn't look like a failure.

| Option | Description |
| --- | --- |
| A | Yes. The log entry about the second attempt is the record, and the call ends as normal in the log. |
| B | Yes, but the end of the call is also logged as unconfirmed. Every call that needed a second attempt then counts as a failed end in the log, even if it went well. |
| C | Only after a refusal. A broken connection gets no second attempt, which is less than the issue asks for. |

Depends on: none. Covers: FR-004 and FR-007 in the [spec](spec.md).

## Blocked

None.

## Settled

Answered by @marvinbuss on 2027-01-01 in [one comment](https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8283848562), and integrated in the
[clarifications](spec.md#clarifications):

- Q1: A, every refusal except a refused sign-in.
- Q2: A, one second. No setting for the pause or the number of attempts.
- Q3: A, the log entry about the second attempt is the record, and the call ends as normal.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:b877cbf961a373791b006dce5a40b91e8b986558",
  "presentation_id": "P697C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "696-voice-start-second-attempt",
   "id": "Q1",
   "question": "Should every refusal by the voice service get a second attempt, except a refused sign-in?",
   "decision": "refusals-that-count",
   "scope": "Voice starts that the service refuses before the session has begun.",
   "premises": [
    "The issue excludes a refused sign-in and a changed or invalid answer.",
    "The refusals in int had the code model_not_deployed."
   ],
   "consequences": "Decides which failures of a start lead to a second attempt.",
   "prerequisites": [],
   "options": {
    "A": "Yes, every refusal except a refused sign-in. This includes too many requests and faults of the service.",
    "B": "Every refusal except a refused sign-in and a request that the service calls invalid.",
    "C": "Only a fixed list: model not deployed, too many requests, and faults of the service. An unknown code gets no second attempt."
   },
   "recommendation": "A",
   "rationale": "It is what the issue says and the simplest rule. I know of no published list of the service's codes, so a list of ours could miss the next short fault. The cost is one more attempt for a start that would fail anyway.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:b877cbf961a373791b006dce5a40b91e8b986558",
    "presentation_id": "P697C1",
    "status": "ready"
   }
  },
  {
   "feature": "696-voice-start-second-attempt",
   "id": "Q2",
   "question": "How long should the runtime wait before the second attempt?",
   "decision": "second-attempt-pause",
   "scope": "The time between the two attempts of a voice start.",
   "premises": [
    "A start has at most ten seconds today.",
    "In int, the next start worked a few seconds later."
   ],
   "consequences": "Decides how long the caller waits and how likely the second attempt is to work.",
   "prerequisites": [],
   "options": {
    "A": "One second.",
    "B": "No wait. The caller waits least, but the same fault may still be there.",
    "C": "Three seconds. This is closest to what was seen in int, but the silence is clearly noticeable.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It gives a short fault a moment to pass, and the caller barely notices it. If too little time is left for the pause, there is no second attempt.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:b877cbf961a373791b006dce5a40b91e8b986558",
    "presentation_id": "P697C1",
    "status": "ready"
   }
  },
  {
   "feature": "696-voice-start-second-attempt",
   "id": "Q3",
   "question": "May the second attempt begin although the service never confirmed the end of the first one, with the log entry about the second attempt as the only record of that?",
   "decision": "first-attempt-end",
   "scope": "The record of a first attempt that failed, and the exception from the closure rule of feature 002.",
   "premises": [
    "The contract of feature 002 accepts only a closed message of the service as proof that a voice session ended.",
    "FR-016 of feature 008 requires that an unconfirmed end is recorded for operators and allows it only when the call is released."
   ],
   "consequences": "Allows the second attempt at all, and decides what operators see when such a call ends.",
   "prerequisites": [],
   "options": {
    "A": "Yes. The log entry about the second attempt is the record, and the call ends as normal in the log.",
    "B": "Yes, but the end of the call is also logged as unconfirmed. Every call that needed a second attempt then counts as a failed end in the log, even if it went well.",
    "C": "Only after a refusal. A broken connection gets no second attempt, which is less than the issue asks for."
   },
   "recommendation": "A",
   "rationale": "The runtime closes the first connection before the second attempt, and the project already relies on the service ending a session when its connection closes. The call itself then ends cleanly, so it shouldn't look like a failure.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:b877cbf961a373791b006dce5a40b91e8b986558",
    "presentation_id": "P697C1",
    "status": "ready"
   }
  }
 ]
}
```
