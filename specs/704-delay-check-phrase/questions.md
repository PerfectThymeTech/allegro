---
feature: 704-delay-check-phrase
gate: clarify
round: 2
status: answered
presentation_id: P706C2
---

# Open questions: clarify round 2

Presentation ID: **P706C2**

Answer on the pull request with one comment that starts with `@copilot`. To
accept the recommendation:

`@copilot P706C2 Q3: yes`

You can also name a letter, for example `Q3: B`. This answer doesn't approve the
implementation; that is a separate question after the plan.

## Ready

## Q3: Second attempt before the setting is known to work

**Question:** Should the second attempt of a voice start go without the setting, whatever the first one failed for, until the service has accepted the setting once on this replica?

Why it matters: Three rules can't all hold. The issue says that a start refused for another reason keeps the setting, #696 allows two attempts, and you now put first that a call never fails because of the setting. They collide if the first attempt is refused at random and the second because of the setting. GPT-Live 1.1 refused about one start in eight at random in an earlier round (13 of 97).

**Recommended:** Option A: It protects calls even if Azure refuses the setting in a way that we don't recognize, and it needs no third attempt. One gap stays, only if Azure refuses the setting: the first call of a restarted replica fails if its second attempt is then refused at random, about one in eight of these first calls.

| Option | Description |
| --- | --- |
| A | Yes. Until the service has accepted the setting once, every second attempt goes without it. Afterwards your rule from the issue applies. There are still at most two attempts. |
| B | Yes, and a refusal because of the setting doesn't count as an attempt, so a start can have up to three within the ten seconds. This closes the remaining gap of A, but changes the rule of issue 696 and the check of the stored attempts. |
| C | No. The second attempt keeps the setting, exactly as in the issue. A call then fails if its first attempt is refused at random and its second because of the setting. If Azure refuses the setting in a form that we don't recognize, every voice call fails. |

Depends on: none. Covers: FR-004, FR-005 and FR-008 in the [spec](spec.md).

## Blocked

None.

## Settled

- Q1: Yes. It counts if the service names the setting, or calls the request invalid without naming another part. Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112). Covers: FR-003 and FR-004.
- Q2: Yes, in both cases. The log shows with a fixed code that the setting wasn't confirmed, and later calls still ask for it. Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112). Covers: FR-006 and FR-007.

Two details that the agent settled (Q4 and Q5) are in the [spec](spec.md#clarifications).

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:3bf1f4999d4e7c629db7eb8d2e175801e5aabde1",
  "presentation_id": "P706C2",
  "ready_ids": [
   "Q3"
  ],
  "prior_ids": [
   "P706C1"
  ]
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
   "evidence": [
    {
     "feature": "704-delay-check-phrase",
     "authority": "human",
     "author": "marvinbuss",
     "answer": "Yes. It counts if the service names the setting, or calls the request invalid without naming another part.",
     "source": "https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112",
     "revision": "commit:a5911cd8483f8b280d722b71c385633534cad884",
     "scope": "Voice starts that the service refuses while the new setting is in the request.",
     "premises": [
      "Microsoft's reference says that unknown settings are refused and doesn't list this one.",
      "The service's error can name the refused part, but doesn't have to.",
      "The issue wants a start that is refused for another reason to keep the setting."
     ],
     "rationale": "Explicit reply to Q1 in clarify"
    }
   ],
   "presented": {
    "gate": "clarify",
    "revision": "commit:3bf1f4999d4e7c629db7eb8d2e175801e5aabde1",
    "presentation_id": "P706C2",
    "status": "settled"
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
   "evidence": [
    {
     "feature": "704-delay-check-phrase",
     "authority": "human",
     "author": "marvinbuss",
     "answer": "Yes, in both cases. The log shows with a fixed code that the setting wasn't confirmed, and later calls still ask for it.",
     "source": "https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112",
     "revision": "commit:a5911cd8483f8b280d722b71c385633534cad884",
     "scope": "Voice starts that the service accepts with an answer that lacks the setting or shows another time.",
     "premises": [
      "The runtime compares the service's answer with its request and ends the start if they differ.",
      "Such a start gets no second attempt under issue 696."
     ],
     "rationale": "Explicit reply to Q2 in clarify"
    }
   ],
   "presented": {
    "gate": "clarify",
    "revision": "commit:3bf1f4999d4e7c629db7eb8d2e175801e5aabde1",
    "presentation_id": "P706C2",
    "status": "settled"
   }
  },
  {
   "feature": "704-delay-check-phrase",
   "id": "Q3",
   "question": "Should the second attempt of a voice start go without the setting, whatever the first one failed for, until the service has accepted the setting once on this replica?",
   "decision": "second-attempt-before-first-acceptance",
   "scope": "Voice starts on a replica whose service has not yet accepted a start with the setting.",
   "premises": [
    "Issue 704 wants a start that is refused for another reason to keep the setting in its second attempt.",
    "Issue 696 allows at most two attempts for each start.",
    "marvinbuss ranked first that a voice call never fails because of the setting, whatever Azure answers.",
    "Agent decision Q4 says which refusals count as another reason.",
    "GPT-Live 1.1 refused about one start in eight at random in an earlier round (13 of 97)."
   ],
   "consequences": "Decides whether a call can fail if a random refusal and a refusal of the setting meet, or if Azure refuses the setting in a form that the runtime doesn't recognize.",
   "prerequisites": [],
   "options": {
    "A": "Yes. Until the service has accepted the setting once, every second attempt goes without it. Afterwards your rule from the issue applies. There are still at most two attempts.",
    "B": "Yes, and a refusal because of the setting doesn't count as an attempt, so a start can have up to three within the ten seconds. This closes the remaining gap of A, but changes the rule of issue 696 and the check of the stored attempts.",
    "C": "No. The second attempt keeps the setting, exactly as in the issue. A call then fails if its first attempt is refused at random and its second because of the setting. If Azure refuses the setting in a form that we don't recognize, every voice call fails."
   },
   "recommendation": "A",
   "rationale": "It protects calls even if Azure refuses the setting in a way that we don't recognize, and it needs no third attempt. One gap stays, only if Azure refuses the setting: the first call of a restarted replica fails if its second attempt is then refused at random, about one in eight of these first calls.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:3bf1f4999d4e7c629db7eb8d2e175801e5aabde1",
    "presentation_id": "P706C2",
    "status": "ready"
   }
  }
 ]
}
```
