---
feature: 121-voice-text-switch
gate: clarify
round: 1
status: open
presentation_id: P121C1
---

# Open questions: clarify round 1

Presentation ID: **P121C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all four recommendations:

`@copilot P121C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: What the voice knows

**Question:** How should the voice learn what was said before the switch to voice?

Why it matters: The issue says that the voice must not ask for anything again. The agents that do the work already get the whole history. Only the voice model that speaks with the person doesn't know it yet.

**Recommended:** Option A: It needs no extra model call, can't get a summary wrong, starts faster and is less code. In a very long conversation, the voice may need a moment to look up something old.

| Option | Description |
| --- | --- |
| A | The latest exchanges word for word, up to a fixed size. For anything older, the voice asks the agents, which know everything. |
| B | A summary of at most 1,000 characters that a text model writes at the switch, as decided in #191. It also covers the oldest part, but adds a model call, up to 4 seconds of waiting and the case that the summary fails. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-004 and FR-005 in the [spec](spec.md).

## Q2: Spoken words before a switch

**Question:** Where should spoken words be kept until the person goes on by text?

Why it matters: Without a switch nothing may change, so the words of a normal call must not remain stored. But after a lost connection, the person must be able to go on with them.

**Recommended:** Option A: No words are stored unless the person goes on by text, so a normal call stays exactly as it is. A restart during a call is rare. The same rule covers voice after text: the typed part stays stored, and the spoken words are added at the next switch to text.

| Option | Description |
| --- | --- |
| A | Only in memory: during the call, and for up to 10 minutes after a lost connection. They are stored once the person goes on by text. If the service itself restarts during the call, they are lost and the conversation can't go on. |
| B | Stored during every call, and deleted when it ends without a switch. This also survives a restart, but the words of every caller in Test Lab are stored for a while, and a failed deletion leaves them until they expire. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-008 and FR-011 in the [spec](spec.md).

## Q3: After the service ends the voice

**Question:** Can the person go on by text after the service itself ended the voice, because of silence or the time limit?

Why it matters: The issue covers a lost connection and the button, but not this case. Today the agent says goodbye, and the test is over.

**Recommended:** Option A: The goodbye closes the conversation, so its result and entry stay clear. It also keeps the change small, and #191 decided the same for the page.

| Option | Description |
| --- | --- |
| A | No. The test ends as today. To go on by text, the person switches before. |
| B | Yes. The button stays after the goodbye, and the agent from before the goodbye goes on. The goodbye then no longer ends the conversation, which needs extra rules for its result and its entry. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-009 in the [spec](spec.md).

## Q4: An answer that isn't finished

**Question:** What happens to an answer that isn't finished when the person chooses Switch to text?

Why it matters: An agent can still be working, for example looking up an order, while the person switches.

**Recommended:** Option A: The button does what it says, at once. The person can simply ask again or write something else, and the agent still knows what was asked.

| Option | Description |
| --- | --- |
| A | The switch happens at once, and the unfinished answer is dropped. The agent knows the question and that it is still open. A step that already ran isn't repeated on its own. |
| B | The switch waits until the answer is there and shows it as text. Nothing is lost, but the person waits, in the worst case as long as the agent may work. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002, FR-003 and the edge cases in the [spec](spec.md).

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
  "revision": "commit:4b212e9d10133cf05775c9c4479fc830361dbda5",
  "presentation_id": "P121C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3",
   "Q4"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "121-voice-text-switch",
   "id": "Q1",
   "question": "How should the voice learn what was said before the switch to voice?",
   "decision": "earlier-words-for-voice",
   "scope": "Switch to voice.",
   "premises": [
    "The agents behind the voice get the whole stored history.",
    "The issue limits the plan to about 400 new lines of production code.",
    "The decisions of pull request 191 aren't binding."
   ],
   "consequences": "Decides whether a switch to voice needs another model call.",
   "prerequisites": [],
   "options": {
    "A": "The latest exchanges word for word, up to a fixed size. For anything older, the voice asks the agents, which know everything.",
    "B": "A summary of at most 1,000 characters that a text model writes at the switch, as decided in #191. It also covers the oldest part, but adds a model call, up to 4 seconds of waiting and the case that the summary fails.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It needs no extra model call, can't get a summary wrong, starts faster and is less code. In a very long conversation, the voice may need a moment to look up something old.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:4b212e9d10133cf05775c9c4479fc830361dbda5",
    "presentation_id": "P121C1",
    "status": "ready"
   }
  },
  {
   "feature": "121-voice-text-switch",
   "id": "Q2",
   "question": "Where should spoken words be kept until the person goes on by text?",
   "decision": "spoken-words-before-switch",
   "scope": "Voice conversations in Test Lab.",
   "premises": [
    "Today the words of a voice conversation are only in memory.",
    "The issue says that nothing changes without a switch.",
    "The runtime runs as one instance."
   ],
   "consequences": "Decides whether words of calls without a switch are ever stored, and what a restart costs.",
   "prerequisites": [],
   "options": {
    "A": "Only in memory: during the call, and for up to 10 minutes after a lost connection. They are stored once the person goes on by text. If the service itself restarts during the call, they are lost and the conversation can't go on.",
    "B": "Stored during every call, and deleted when it ends without a switch. This also survives a restart, but the words of every caller in Test Lab are stored for a while, and a failed deletion leaves them until they expire.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "No words are stored unless the person goes on by text, so a normal call stays exactly as it is. A restart during a call is rare. The same rule covers voice after text: the typed part stays stored, and the spoken words are added at the next switch to text.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:4b212e9d10133cf05775c9c4479fc830361dbda5",
    "presentation_id": "P121C1",
    "status": "ready"
   }
  },
  {
   "feature": "121-voice-text-switch",
   "id": "Q3",
   "question": "Can the person go on by text after the service itself ended the voice, because of silence or the time limit?",
   "decision": "after-automatic-end",
   "scope": "Voice conversations that end by silence or at the time limit.",
   "premises": [
    "A voice conversation ends with a goodbye after silence and at the time limit.",
    "The issue doesn't name this case."
   ],
   "consequences": "Decides whether a conversation can go on after its goodbye.",
   "prerequisites": [],
   "options": {
    "A": "No. The test ends as today. To go on by text, the person switches before.",
    "B": "Yes. The button stays after the goodbye, and the agent from before the goodbye goes on. The goodbye then no longer ends the conversation, which needs extra rules for its result and its entry.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The goodbye closes the conversation, so its result and entry stay clear. It also keeps the change small, and #191 decided the same for the page.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:4b212e9d10133cf05775c9c4479fc830361dbda5",
    "presentation_id": "P121C1",
    "status": "ready"
   }
  },
  {
   "feature": "121-voice-text-switch",
   "id": "Q4",
   "question": "What happens to an answer that isn't finished when the person chooses Switch to text?",
   "decision": "unfinished-answer-at-switch",
   "scope": "Switch to text while an agent works or speaks.",
   "premises": [
    "The issue says that the voice ends when the person chooses Switch to text.",
    "An agent can work for several seconds before it answers."
   ],
   "consequences": "Decides how long a switch can take and whether an open answer is lost.",
   "prerequisites": [],
   "options": {
    "A": "The switch happens at once, and the unfinished answer is dropped. The agent knows the question and that it is still open. A step that already ran isn't repeated on its own.",
    "B": "The switch waits until the answer is there and shows it as text. Nothing is lost, but the person waits, in the worst case as long as the agent may work.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The button does what it says, at once. The person can simply ask again or write something else, and the agent still knows what was asked.",
   "requirements": [
    "spec.md#edge-cases"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:4b212e9d10133cf05775c9c4479fc830361dbda5",
    "presentation_id": "P121C1",
    "status": "ready"
   }
  }
 ]
}
```
