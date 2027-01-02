---
feature: 121-voice-text-switch
gate: analyze
round: 3
status: answered
presentation_id: P121C3
---

# Open questions: analyze round 3

The check of the design found five serious points (HIGH). They belong to three choices. The smaller
points are settled, see *Settled*. The approval to build comes in a round of its own.

With option A for all three, the feature needs about 0 to 25 lines more than planned, by estimate. The 50
lines in reserve are already planned for other parts, so 460 can get tight. The limit stays: above it, the
work stops and you decide.

### Analysis scan

```json
{
 "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
 "pass": 3,
 "finding_ids": [
  "F1",
  "F2",
  "F3",
  "F10",
  "F11"
 ]
}
```

## Ready

## Q7: New words or results during saving

**Question:** What should happen if something new is said or done while the conversation is being saved for text? (F2 and F10, HIGH)

Why it matters: Before the voice ends, the conversation is saved, which can take up to 4 seconds. Meanwhile the agents work on, and the last spoken words can still arrive. The plan saves only once. Text could then go on without a tool result, without the last words, or with the wrong agent.

**Recommended:** Option A: Compare just before the voice ends, and save again if something is new. So the person presses once, and text has everything that was understood. It needs only a few lines more than option B.

| Option | Description |
| --- | --- |
| A | Directly before the voice ends, the runtime compares the saved conversation with the current one. If something is new, it saves again, for at most 4 seconds in total. After that, the switch is refused and the voice goes on. The sentence that the agent is just saying doesn't count, because it is dropped. About 10 to 35 new lines. |
| B | It compares too, but saves only once. If something is new, the switch is refused, and the person has to press again. About 10 to 15 new lines. |
| Short | A different short answer (at most 10 words) |

Depends on: none. Covers: FR-002, FR-003 and FR-007 in the [spec](spec.md#functional-requirements). Findings: [F2](https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/backend/src/caller_runtime/api/voice.py#L1039), [F10](https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/backend/src/caller_runtime/services/conversation.py#L1044-L1057).
Consequences: The plan, the data model and the first and third task get the comparison. The microphone is muted while the conversation is being saved.

## Q8: Second try after an unclear save

**Question:** What should happen if the store gave no clear answer and the person chooses Switch to text again later in the call? (F3, HIGH)

Why it matters: In the plan, all tries of a call use the same id. The second try could then find the copy of the first one and take it as its own. Everything said in between would be missing in text, and nobody would notice.

**Recommended:** Option A: Each try saves a new copy, and an unclear answer counts as failed. So text can never start with an old copy, and it needs about 10 lines less than the plan.

| Option | Description |
| --- | --- |
| A | Each try saves a new copy with a new id. An unclear answer counts as failed: the voice goes on, and the page says that the words may be kept. A copy from an earlier try can stay in the store until its time is over (1 day). The page never gets its id, so nobody goes on with it. About 10 lines less. |
| B | There is only one copy for each call. The next try reads the older copy and replaces it with the current conversation. About 8 to 15 new lines. |
| Short | A different short answer (at most 10 words) |

Depends on: none. Covers: FR-002, FR-003 and FR-011 in the [spec](spec.md#functional-requirements). Findings: [F3](https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/backend/src/caller_runtime/adapters/text_history_repository.py#L137-L161).
Consequences: With A, several copies of one call can exist for up to 1 day, each only for its owner. This replaces the rule of one id for each call, which came from the independent review of privacy.

## Q9: Call ends by itself during saving

**Question:** What should happen if the call ends by itself while the conversation is being saved, for example because the connection is lost? (F1 and F11, HIGH)

Why it matters: The words may then be saved although no switch took place. The spec says that they are gone in this case, which would be untrue. The plan also doesn't say what the page does then, so it could start text with the wrong conversation.

**Recommended:** Option A: The test ends as today, and the notice next to the button says in advance that the words are kept from the moment of pressing. This fits your answer to Q3 and needs no extra code.

| Option | Description |
| --- | --- |
| A | The test ends as today. Text starts only if the last message of the call names the saved conversation. The notice next to the button says in advance that the words are kept from the moment of pressing, even if the call then ends. No extra lines. |
| B | Like A, and after such an end the page also says that the words may have been kept. About 15 to 25 new lines. |
| Short | A different short answer (at most 10 words) |

Depends on: none. Covers: FR-007, FR-009, FR-011 and FR-012 in the [spec](spec.md#functional-requirements). Findings: [F1](https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/specs/121-voice-text-switch/spec.md#L98-L99), [F11](https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/management/management_app/components/live_audio_js.py#L229-L232).
Consequences: The spec says that words can be kept in this case. The contract, the third and the fifth task name this end and its tests.

## Blocked

None.

## Settled

Answered by marvinbuss on 2027-01-02. Q1 to Q4 are from [this comment](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8304865724), and Q5 is from
[this one](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8305565217). The full texts are in
[round 1](https://github.com/PerfectThymeTech/allegro/blob/5406b7c7b0bc2ba6bbf93cd7df838c91d468aa28/specs/121-voice-text-switch/questions.md) and
[round 2](https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/specs/121-voice-text-switch/questions.md).

- Q1: option A. For the switch to voice, which was left out.
- Q2: option A. Spoken words are only in memory until the person goes on by text.
- Q3: option A. If the service ends the voice itself, the test ends as today.
- Q4: option A. The unfinished answer is dropped, and the agent knows the open question.
- Q5: option A. Only the switch from voice to text, two entries that name each other, at most 460 new lines.

Settled by the agent. The approval question will name them again, and you can change each one:

- Visual: one text button with an icon directly next to the microphone. The line in the thread looks like the line for a change of the agent.
- Q6: if nobody writes after the switch, there is only the entry of the call.
- Q10 (F4, MEDIUM): every later save keeps the version and the id of the call.
- Q11 (F5, MEDIUM): the runtime looks whether the text entry exists, instead of guessing from the history.
- Q12 (F6, MEDIUM): the first task also connects the new service, because a check refuses unused code.
- Q13 (F7, MEDIUM): tests for the time limit, a reload and a finished tool are named in the tasks.
- Q14 (F8, MEDIUM): the plan names the test of the published schema that changes.
- Q15 (F9, LOW): the number of switches stays 0 on both entries, because each has one channel.
- Q16 (F12, MEDIUM): if the place of the call isn't free yet, the button tries again with the same conversation.
- Q17 (F13, MEDIUM): if the text entry exists although the first look missed it, it is read once more and continued.
- Q18 (F14, MEDIUM): the button is directly next to the microphone. The plan had put it in a row below.
- Q19 (F15, LOW): a test counts how often a finished tool runs.

```json
{
 "presentation": {
  "gate": "analyze",
  "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
  "presentation_id": "P121C3",
  "ready_ids": [
   "Q7",
   "Q8",
   "Q9"
  ],
  "prior_ids": [
   "P121C1",
   "P121C2"
  ]
 },
 "choices": [
  {
   "id": "Q7",
   "question": "What should happen if something new is said or done while the conversation is being saved for text? (F2 and F10, HIGH)",
   "decision": "changes-while-saving",
   "scope": "The time between Switch to text and the end of the voice.",
   "premises": [
    "Saving can take up to 4 seconds, and the agents work on in this time.",
    "Spoken words can arrive after they were said.",
    "Q4: the unfinished answer is dropped, and the agent knows the open question."
   ],
   "consequences": "The plan, the data model and the first and third task get the comparison. The microphone is muted while the conversation is being saved.",
   "options": {
    "A": "Directly before the voice ends, the runtime compares the saved conversation with the current one. If something is new, it saves again, for at most 4 seconds in total. After that, the switch is refused and the voice goes on. The sentence that the agent is just saying doesn't count, because it is dropped. About 10 to 35 new lines.",
    "B": "It compares too, but saves only once. If something is new, the switch is refused, and the person has to press again. About 10 to 15 new lines.",
    "Short": "A different short answer (at most 10 words)"
   },
   "recommendation": "A",
   "rationale": "Compare just before the voice ends, and save again if something is new. So the person presses once, and text has everything that was understood. It needs only a few lines more than option B.",
   "requirements": [
    "spec.md#functional-requirements",
    "plan.md#design"
   ],
   "findings": [
    {
     "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
     "pass": 3,
     "id": "F2",
     "severity": "HIGH",
     "location": "plan.md Design 1 and 2; api/voice.py work",
     "summary": "Tools and handovers that finish during the save are missing in the saved copy.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/backend/src/caller_runtime/api/voice.py#L1039"
    },
    {
     "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
     "pass": 3,
     "id": "F10",
     "severity": "HIGH",
     "location": "data-model.md entries; services/conversation.py",
     "summary": "Words of the caller that arrive during the save are missing, also when no agent is working.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/backend/src/caller_runtime/services/conversation.py#L1044-L1057"
    }
   ],
   "feature": "121-voice-text-switch",
   "prerequisites": [],
   "evidence": [],
   "presented": {
    "gate": "analyze",
    "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
    "presentation_id": "P121C3",
    "status": "ready"
   }
  },
  {
   "id": "Q8",
   "question": "What should happen if the store gave no clear answer and the person chooses Switch to text again later in the call? (F3, HIGH)",
   "decision": "second-try-after-unclear-save",
   "scope": "Repeated tries to switch in one call.",
   "premises": [
    "The store can save a copy although its answer is lost.",
    "Stored words are deleted after 1 day in every deployed environment.",
    "The page says after an unclear answer that the words may be kept."
   ],
   "consequences": "With A, several copies of one call can exist for up to 1 day, each only for its owner. This replaces the rule of one id for each call, which came from the independent review of privacy.",
   "options": {
    "A": "Each try saves a new copy with a new id. An unclear answer counts as failed: the voice goes on, and the page says that the words may be kept. A copy from an earlier try can stay in the store until its time is over (1 day). The page never gets its id, so nobody goes on with it. About 10 lines less.",
    "B": "There is only one copy for each call. The next try reads the older copy and replaces it with the current conversation. About 8 to 15 new lines.",
    "Short": "A different short answer (at most 10 words)"
   },
   "recommendation": "A",
   "rationale": "Each try saves a new copy, and an unclear answer counts as failed. So text can never start with an old copy, and it needs about 10 lines less than the plan.",
   "requirements": [
    "spec.md#functional-requirements",
    "data-model.md"
   ],
   "findings": [
    {
     "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
     "pass": 3,
     "id": "F3",
     "severity": "HIGH",
     "location": "plan.md Design 2; data-model.md Integrity",
     "summary": "A second try accepts the older copy of the same id, so words in between are lost.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/backend/src/caller_runtime/adapters/text_history_repository.py#L137-L161"
    }
   ],
   "feature": "121-voice-text-switch",
   "prerequisites": [],
   "evidence": [],
   "presented": {
    "gate": "analyze",
    "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
    "presentation_id": "P121C3",
    "status": "ready"
   }
  },
  {
   "id": "Q9",
   "question": "What should happen if the call ends by itself while the conversation is being saved, for example because the connection is lost? (F1 and F11, HIGH)",
   "decision": "call-ends-while-saving",
   "scope": "A call that ends without the person while a switch is being saved.",
   "premises": [
    "Q3: if the service ends the voice itself, the test ends as today.",
    "Going on by text after a lost connection was left out (Q5).",
    "A lost connection can't bring the page a last message."
   ],
   "consequences": "The spec says that words can be kept in this case. The contract, the third and the fifth task name this end and its tests.",
   "options": {
    "A": "The test ends as today. Text starts only if the last message of the call names the saved conversation. The notice next to the button says in advance that the words are kept from the moment of pressing, even if the call then ends. No extra lines.",
    "B": "Like A, and after such an end the page also says that the words may have been kept. About 15 to 25 new lines.",
    "Short": "A different short answer (at most 10 words)"
   },
   "recommendation": "A",
   "rationale": "The test ends as today, and the notice next to the button says in advance that the words are kept from the moment of pressing. This fits your answer to Q3 and needs no extra code.",
   "requirements": [
    "spec.md#edge-cases",
    "contracts/switch.md"
   ],
   "findings": [
    {
     "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
     "pass": 3,
     "id": "F1",
     "severity": "HIGH",
     "location": "spec.md Edge Cases; data-model.md States",
     "summary": "A call that ends during the save can leave stored words although the spec says that they are gone.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/specs/121-voice-text-switch/spec.md#L98-L99"
    },
    {
     "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
     "pass": 3,
     "id": "F11",
     "severity": "HIGH",
     "location": "plan.md start, end and slot; contracts/switch.md",
     "summary": "It isn't said what the page does when the call ends without the id of the saved conversation.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/fc2f05f473d3d94f8ddd44e77237be263931b06b/code/management/management_app/components/live_audio_js.py#L229-L232"
    }
   ],
   "feature": "121-voice-text-switch",
   "prerequisites": [],
   "evidence": [],
   "presented": {
    "gate": "analyze",
    "revision": "commit:fc2f05f473d3d94f8ddd44e77237be263931b06b",
    "presentation_id": "P121C3",
    "status": "ready"
   }
  }
 ]
}
```
