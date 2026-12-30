---
feature: 604-say-ai-once
gate: analyze
round: 4
status: answered
---

# Approval to implement

The fourth analysis pass found nothing. The design to approve is commit
[`3a941980`](https://github.com/PerfectThymeTech/allegro/tree/3a941980754ac0f7300748f88cd7bf4d0b6d7f6d/specs/604-say-ai-once):
[spec](https://github.com/PerfectThymeTech/allegro/blob/3a941980754ac0f7300748f88cd7bf4d0b6d7f6d/specs/604-say-ai-once/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/3a941980754ac0f7300748f88cd7bf4d0b6d7f6d/specs/604-say-ai-once/plan.md) and
[eight tasks](https://github.com/PerfectThymeTech/allegro/blob/3a941980754ac0f7300748f88cd7bf4d0b6d7f6d/specs/604-say-ai-once/tasks.md).

**In short**: the request that writes the greeting today also asks for the half sentence. The
application checks the text itself and adds the words if they are missing, so no second request is
needed. A first answer without a greeting works the same way. One fixed line for the agents and one
for the voice keep later answers honest. The rule and the words are in one file of their own in
each application, and `VOICE_INSTRUCTIONS` stays unchanged.

### Analysis scan

```json
{"revision": "commit:3a941980754ac0f7300748f88cd7bf4d0b6d7f6d", "pass": 4, "finding_ids": []}
```

## Q14: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Visual: no mockup (Channels gets one more text field in the existing style); Q6: Channels refuses own words that don't say it, and a conversation uses the default words if such words reach it anyway (otherwise they would switch it off); Q7: task T005 also updates the existing tests of the instructions (its push would fail otherwise); Q8: the check accepts word stems, and its error message suggests "chatbot" or "AI" with a word for assistant (honest words in other languages could be refused otherwise); Q9: in text, words before a tool call or handover count as said, in voice only the complete answer does (these are the words that people get); Q10: tasks and known limits name four small gaps (coverage and wording); Q12: the data model says the same as Q9 (it differed from the plan); Q13: tasks T003 to T006 run the affected tests, and Project checks runs all of them (all backend tests take too long after each task).

Why it matters: implementation starts automatically once you approve.

**Recommended:** Option A: a trial of the check judged all 28 sample texts correctly, and the greeting needs no additional model request.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

To approve, comment `@copilot approve` on the pull request.

Worth knowing before you decide:

- **What people hear**: the voice says the greeting in its own words. Tests prove only what it is given. Your test calls in `int` show the rest.
- **Caller speaks first**: the voice can say something small before an agent answers. If its words for "I'm an AI" aren't recognized, the first answer says it again.
- **Other languages**: if the model leaves it out in a language other than English or German, the default words are added in English.
- **Text answers without a greeting**: the first words appear only when the first sentence is complete, after 200 characters at most.
- **Deployment**: a version with own words gets the new schema 2.4.0, which an older runtime refuses. So the runtime is deployed before or together with management. To go back, remove the own words first.
- **Own words** can have at most 120 characters. The two fixed lines don't count towards the size limits of an editor's texts.
- **Work in parallel**: #594 doesn't use schema 2.4.0, and #608 has no code yet. T001 compares both again before the first code.

All limits are in the [plan](plan.md#known-limits), the trial is in the [research](research.md).

## Earlier rounds

- Clarify round 1, Q1 to Q5: A for all five, with your notes for the plan ([questions](https://github.com/PerfectThymeTech/allegro/blob/086f667fca7816cbb0ea7cb0beb0e3d68e528bfe/specs/604-say-ai-once/questions.md), [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708)).

The agent decisions are in the [ledger](gates.md#history). Q13 replaces Q11.
