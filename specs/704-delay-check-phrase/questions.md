---
feature: 704-delay-check-phrase
gate: clarify
round: 1
status: answered
presentation_id: P706C1
---

# Open questions: clarify round 1

Presentation ID: **P706C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept both recommendations:

`@copilot P706C1 Q1: yes, Q2: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Refusals because of the setting

**Question:** Should a refusal count as caused by the new setting if the service only calls the request invalid and doesn't say which part?

Why it matters: Microsoft says that unknown settings are refused, but I found no published code for it. The service can name the part it refuses, but doesn't have to. If we miss such a refusal, both attempts have the setting, and every voice call in `int` fails until it is removed.

**Recommended:** Option A: It keeps calls working in both cases. The price is small: if the request is invalid for another reason, this replica does without the setting until it is restarted, and the log shows that. The runtime reads the service's text only for this decision and never logs it.

| Option | Description |
| --- | --- |
| A | Yes. It counts if the service names the setting, or calls the request invalid without naming another part. |
| B | No. It counts only if the service names the setting. If Azure refuses without naming it, every voice call fails. |
| C | Partly. The second attempt goes without the setting as in A, but after an unnamed refusal the replica remembers it only if that attempt worked. This avoids giving up the setting by mistake, with one more rule to test. |

Depends on: none. Covers: FR-003 and FR-004 in the [spec](spec.md).

## Q2: Setting not confirmed

**Question:** Should a call begin if the service accepts the start but doesn't confirm the 0.8 seconds, or confirms another time?

Why it matters: Today, a start fails without a second attempt if the service's answer differs from what we asked for. Azure may accept the setting but leave it out of its answer. Then every voice call would fail. The issue doesn't mention this case.

**Recommended:** Option A: The setting only decides when a short sentence may come, so it is no reason to refuse a call. The voice, instructions, model and the rest of the answer are still checked as strictly as today.

| Option | Description |
| --- | --- |
| A | Yes, in both cases. The log shows with a fixed code that the setting wasn't confirmed, and later calls still ask for it. |
| B | Only if it is missing. If the service confirms another time, the call fails as today. |
| C | No. Both fail as today. If Azure doesn't confirm the setting, every voice call fails. |

Depends on: none. Covers: FR-001 and FR-006 in the [spec](spec.md).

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
  "revision": "commit:a5911cd8483f8b280d722b71c385633534cad884",
  "presentation_id": "P706C1",
  "ready_ids": [
   "Q1",
   "Q2"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "704-delay-check-phrase",
   "id": "Q1",
   "question": "Should a refusal count as caused by the new setting if the service only calls the request invalid and doesn't say which part?",
   "decision": "refusal-because-of-setting",
   "scope": "Voice starts that the service refuses while the new setting is in the request.",
   "premises": [
    "Microsoft's reference says that unknown settings are refused and doesn't list this one.",
    "The service's error can name the refused part, but doesn't have to.",
    "The issue wants a start that is refused for another reason to keep the setting."
   ],
   "consequences": "Decides when the second attempt and later starts go without the setting.",
   "prerequisites": [],
   "options": {
    "A": "Yes. It counts if the service names the setting, or calls the request invalid without naming another part.",
    "B": "No. It counts only if the service names the setting. If Azure refuses without naming it, every voice call fails.",
    "C": "Partly. The second attempt goes without the setting as in A, but after an unnamed refusal the replica remembers it only if that attempt worked. This avoids giving up the setting by mistake, with one more rule to test."
   },
   "recommendation": "A",
   "rationale": "It keeps calls working in both cases. The price is small: if the request is invalid for another reason, this replica does without the setting until it is restarted, and the log shows that. The runtime reads the service's text only for this decision and never logs it.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:a5911cd8483f8b280d722b71c385633534cad884",
    "presentation_id": "P706C1",
    "status": "ready"
   }
  },
  {
   "feature": "704-delay-check-phrase",
   "id": "Q2",
   "question": "Should a call begin if the service accepts the start but doesn't confirm the 0.8 seconds, or confirms another time?",
   "decision": "setting-not-confirmed",
   "scope": "Voice starts that the service accepts with an answer that lacks the setting or shows another time.",
   "premises": [
    "The runtime compares the service's answer with its request and ends the start if they differ.",
    "Such a start gets no second attempt under issue 696."
   ],
   "consequences": "Decides whether calls work with a service that ignores or changes the setting.",
   "prerequisites": [],
   "options": {
    "A": "Yes, in both cases. The log shows with a fixed code that the setting wasn't confirmed, and later calls still ask for it.",
    "B": "Only if it is missing. If the service confirms another time, the call fails as today.",
    "C": "No. Both fail as today. If Azure doesn't confirm the setting, every voice call fails."
   },
   "recommendation": "A",
   "rationale": "The setting only decides when a short sentence may come, so it is no reason to refuse a call. The voice, instructions, model and the rest of the answer are still checked as strictly as today.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:a5911cd8483f8b280d722b71c385633534cad884",
    "presentation_id": "P706C1",
    "status": "ready"
   }
  }
 ]
}
```
