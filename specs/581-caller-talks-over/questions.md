---
feature: 581-caller-talks-over
gate: clarify
round: 1
status: answered
presentation_id: C581-1
---

# Open questions: clarify round 1

**Answered** by @marvinbuss on 2026-12-30 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/588#issuecomment-8206826550): Q1: A plus okay
("okay" with its forms, only while the agent is speaking), Q2: A, Q3: A.

Presentation ID: **C581-1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot C581-1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: What a listening sound is

**Question:** Which short sounds of the caller should the judge ignore while the agent speaks?

Why it matters: A list that is too wide hides real faults of the agent. A list that is too narrow keeps blaming it for a caller who only listens.

**Recommended:** Option A: It covers the case in the issue, and the judge stays strict: "Yes", "okay" or "stop" can be an answer or a real interruption, and the agent has to react to them.

| Option | Description |
| --- | --- |
| A | Only sounds that never answer a question, such as "mm-hm", "uh-huh", "hm" and "ah", with their forms in the languages of the voices. At most 1 second and two words. |
| B | Also short agreement, such as "yes", "okay", "right", "ja" or "hai", within the same limits. The judge then misses an agent that talks over such an answer. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-006 and FR-007 in the [spec](spec.md).

## Q2: Goodbye while the agent goes on

**Question:** Should the caller also take back its decision to end the call if the agent goes on before the goodbye has started?

Why it matters: The caller can decide to hang up during a pause, just before the agent gives the answer. The call then counts as given up although the answer came.

**Recommended:** Option A: It is the same fault, and a caller that hears the answer can still reach its goal. The limits of minutes and turns still end every call.

| Option | Description |
| --- | --- |
| A | Yes. The caller listens to the end and decides again, also about ending the call. |
| B | No. Once it has decided to end the call, it says its goodbye and leaves as today. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 and FR-002 in the [spec](spec.md).

## Q3: How the voice gets the words

**Question:** May the caller's words be sent to its voice as an instruction to read them exactly, as the issue proposes?

Why it matters: An instruction has more weight than the context used today. The caller's words can repeat what the agent said, so a text that sounds like an order could reach the voice with that weight.

**Recommended:** Option A: It is the form of the provider's guide for exact reading. The voice has no tools, agents or data, so the worst case is a wrong sentence in a test call.

| Option | Description |
| --- | --- |
| A | Yes, with protection: the words stand between marks as text to read, and such marks inside the words are removed. |
| B | No. The words stay context as today, and only the fixed instructions of the voice get stricter. The voice may then still add words. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-004 and FR-005 in the [spec](spec.md).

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
  "revision": "commit:459250b2c4950d8278ba6061ec462da250f55883",
  "presentation_id": "C581-1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "581-caller-talks-over",
   "id": "Q1",
   "question": "Which short sounds of the caller should the judge ignore while the agent speaks?",
   "decision": "listening-sound",
   "scope": "The turn-taking judge and the slowest answer of voice calls.",
   "premises": [
    "The issue asks for the length, few words and one small list for the languages of the voices.",
    "The voices speak English, Brazilian Portuguese, German, French, Hindi, Japanese and Korean."
   ],
   "consequences": "Decides the list, the limits and the cases in the tests.",
   "prerequisites": [],
   "options": {
    "A": "Only sounds that never answer a question, such as \"mm-hm\", \"uh-huh\", \"hm\" and \"ah\", with their forms in the languages of the voices. At most 1 second and two words.",
    "B": "Also short agreement, such as \"yes\", \"okay\", \"right\", \"ja\" or \"hai\", within the same limits. The judge then misses an agent that talks over such an answer.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It covers the case in the issue, and the judge stays strict: \"Yes\", \"okay\" or \"stop\" can be an answer or a real interruption, and the agent has to react to them.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:459250b2c4950d8278ba6061ec462da250f55883",
    "presentation_id": "C581-1",
    "status": "ready"
   }
  },
  {
   "feature": "581-caller-talks-over",
   "id": "Q2",
   "question": "Should the caller also take back its decision to end the call if the agent goes on before the goodbye has started?",
   "decision": "goodbye-drop",
   "scope": "Simulated voice calls that the caller ends itself.",
   "premises": [
    "Today the caller says its last words and ends the call, whatever the agent says meanwhile.",
    "The issue speaks of prepared words and doesn't name the goodbye."
   ],
   "consequences": "Decides whether goal reached and gave up can be withdrawn before the goodbye starts.",
   "prerequisites": [],
   "options": {
    "A": "Yes. The caller listens to the end and decides again, also about ending the call.",
    "B": "No. Once it has decided to end the call, it says its goodbye and leaves as today.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is the same fault, and a caller that hears the answer can still reach its goal. The limits of minutes and turns still end every call.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:459250b2c4950d8278ba6061ec462da250f55883",
    "presentation_id": "C581-1",
    "status": "ready"
   }
  },
  {
   "feature": "581-caller-talks-over",
   "id": "Q3",
   "question": "May the caller's words be sent to its voice as an instruction to read them exactly, as the issue proposes?",
   "decision": "words-as-instruction",
   "scope": "The voice session of a simulated caller.",
   "premises": [
    "FR-004 of spec 363 says that what the agents say never changes the caller's instructions.",
    "The voice session has no tools and no agents, and a request for work does nothing."
   ],
   "consequences": "Decides how the words reach the voice and which security case the tests cover.",
   "prerequisites": [],
   "options": {
    "A": "Yes, with protection: the words stand between marks as text to read, and such marks inside the words are removed.",
    "B": "No. The words stay context as today, and only the fixed instructions of the voice get stricter. The voice may then still add words.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is the form of the provider's guide for exact reading. The voice has no tools, agents or data, so the worst case is a wrong sentence in a test call.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:459250b2c4950d8278ba6061ec462da250f55883",
    "presentation_id": "C581-1",
    "status": "ready"
   }
  }
 ]
}
```
