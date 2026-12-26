---
feature: 125-turn-timing-telemetry
gate: clarify
round: 1
status: answered
presentation_id: P125-C1
---

# Open questions: clarify round 1

Presentation ID: **P125-C1**, for the [specification](spec.md) at `4af5ca0b`.

All five questions are answered: [Q1: A, Q2: A, Q3: A, Q4: A, Q5: A](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632)
on 2026-12-26. Copilot decided this under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted it from his account. It isn't a personal decision by him.

## Ready

## Q1: Documentation diagrams

**Question:** Should the documentation have three sequence diagrams, one each for a text turn, a delegated voice turn and an undelegated voice turn, with the phases marked in order from top to bottom? (FR-016)

Why it matters: The diagrams are where a reader learns what each duration covers.

**Recommended:** Option A: It is my reading of your docs line in the issue. At a glance, a reader sees which phase covers which step.

| Option | Description |
| --- | --- |
| A | Yes: three sequence diagrams, with interrupted and estimated turns explained in text below |
| B | One combined diagram with branches for the three kinds of turn |
| C | No diagram is required: a table of phases is enough |
| Short | Provide a different short answer (5 words) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632), three small sequence diagrams. Text below them explains interrupted and estimated turns.

Depends on: none. Covers: [FR-016](spec.md#functional-requirements).
Scope: Documentation of turn timing. Premises: The issue asks for one sequence diagram for each kind of turn. Consequences: Sets the diagram decision for the documentation.

## Q2: Undelegated voice turn: the split

**Question:** When a voice turn is answered without the agents, which moment ends "end of turn" and begins "speech starts"? (FR-005)

Why it matters: The voice service doesn't say when it decided to answer, so the issue's two phases have no defined border here. The total is the same with every option.

**Recommended:** Option A: It is the only border the runtime can measure reliably. "Speech starts" will be close to zero, because the wait inside the voice service can't be split.

| Option | Description |
| --- | --- |
| A | The runtime receives the first audible audio of the answer from the voice service |
| B | The runtime receives the first transcript text of the answer, which may arrive before or after the audio |
| C | No border: show the whole wait as "end of turn" and "speech starts" as zero |
| Short | Provide a different short answer (5 words) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632), the first audible audio of the answer that the runtime receives from the voice service.

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope: Voice turns answered without the agents. Premises: The runtime sees no signal for the moment the voice service decides to answer. Consequences: Changes how the wait is divided, not its total.

## Q3: Undelegated voice turn: when it is final

**Question:** When should the runtime treat a voice turn as answered without the agents and send its event? (FR-005)

Why it matters: The voice service may speak a short remark first and delegate afterwards. An event sent too early would label that turn wrongly.

**Recommended:** Option A: The label is then always right. The cost is that Test Lab shows this turn's timing only when the next one begins.

| Option | Description |
| --- | --- |
| A | When the caller speaks again or the test ends |
| B | When the answer has been silent for two seconds: faster, but a late delegation makes it wrong |
| C | At the first audio of the answer: immediate, but remarks before a delegation are often counted as answers |
| Short | Provide a different short answer (5 words) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632), when the caller speaks again or the test ends.

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope: Voice turns answered without the agents. Premises: At most one event is sent per turn; A remark can come before a delegation. Consequences: Decides how soon and how reliably the console shows an undelegated turn.

## Q4: Greeting and goodbye

**Question:** Should the greeting at the start and the goodbye at the end count as turns, with a timing event and a log entry? (FR-001, FR-002, FR-014)

Why it matters: They come from agents too, but the caller didn't ask anything, so there is no wait to measure.

**Recommended:** Option A: Counting them would mix start-up time into the answer times that #350 stores.

| Option | Description |
| --- | --- |
| A | No: neither gets an event or a log entry |
| B | Log entry only, marked as greeting or goodbye |
| C | Yes: both, marked as greeting or goodbye |
| Short | Provide a different short answer (5 words) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632), neither the greeting nor the goodbye gets an event or a log entry.

Depends on: none. Covers: [FR-001, FR-002, FR-014](spec.md#functional-requirements).
Scope: Greeting and goodbye in text and voice. Premises: The greeting and the goodbye are written without a question from the caller. Consequences: Decides which answers count in later statistics.

## Q5: Failed turns

**Question:** What should happen when a turn fails, runs out of time or loses its client before the answer? (FR-002, FR-014)

Why it matters: The issue defines the event for completed and interrupted turns only. #141 expects a failed turn to have no timing.

**Recommended:** Option A: It matches #141, and operators still see how long a failed turn ran.

| Option | Description |
| --- | --- |
| A | No event to the client, but a log entry with the result "failed" and the durations so far |
| B | Neither an event nor a log entry |
| C | Both, marked as failed (#141 would have to change) |
| Short | Provide a different short answer (5 words) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632), no event, but a log entry with the result "failed" and the durations so far.

Depends on: none. Covers: [FR-002, FR-014](spec.md#functional-requirements).
Scope: Turns that end without an answer and weren't interrupted by the caller. Premises: #141 shows no timing for a failed turn. Consequences: Decides whether failed turns are visible in the console, the log or neither.

## Blocked

None.

## Settled

None.

## Presentation record

Agents use this frozen record to match replies. You don't need to read it.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "4af5ca0b",
  "presentation_id": "P125-C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3",
   "Q4",
   "Q5"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "125-turn-timing-telemetry",
   "id": "Q1",
   "question": "Should the documentation have three sequence diagrams, one each for a text turn, a delegated voice turn and an undelegated voice turn, with the phases marked in order from top to bottom?",
   "decision": "documentation-diagrams",
   "scope": "Documentation of turn timing",
   "premises": [
    "The issue asks for one sequence diagram for each kind of turn"
   ],
   "consequences": "Sets the diagram decision for the documentation",
   "prerequisites": [],
   "options": {
    "A": "Yes: three sequence diagrams, with interrupted and estimated turns explained in text below",
    "B": "One combined diagram with branches for the three kinds of turn",
    "C": "No diagram is required: a table of phases is enough",
    "Short": "Provide a different short answer (5 words)"
   },
   "recommendation": "A",
   "rationale": "It is my reading of your docs line in the issue. At a glance, a reader sees which phase covers which step.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "4af5ca0b",
    "presentation_id": "P125-C1",
    "status": "ready"
   }
  },
  {
   "feature": "125-turn-timing-telemetry",
   "id": "Q2",
   "question": "When a voice turn is answered without the agents, which moment ends \"end of turn\" and begins \"speech starts\"?",
   "decision": "undelegated-phase-border",
   "scope": "Voice turns answered without the agents",
   "premises": [
    "The runtime sees no signal for the moment the voice service decides to answer"
   ],
   "consequences": "Changes how the wait is divided, not its total",
   "prerequisites": [],
   "options": {
    "A": "The runtime receives the first audible audio of the answer from the voice service",
    "B": "The runtime receives the first transcript text of the answer, which may arrive before or after the audio",
    "C": "No border: show the whole wait as \"end of turn\" and \"speech starts\" as zero",
    "Short": "Provide a different short answer (5 words)"
   },
   "recommendation": "A",
   "rationale": "It is the only border the runtime can measure reliably. \"Speech starts\" will be close to zero, because the wait inside the voice service can't be split.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "4af5ca0b",
    "presentation_id": "P125-C1",
    "status": "ready"
   }
  },
  {
   "feature": "125-turn-timing-telemetry",
   "id": "Q3",
   "question": "When should the runtime treat a voice turn as answered without the agents and send its event?",
   "decision": "undelegated-final",
   "scope": "Voice turns answered without the agents",
   "premises": [
    "At most one event is sent per turn",
    "A remark can come before a delegation"
   ],
   "consequences": "Decides how soon and how reliably the console shows an undelegated turn",
   "prerequisites": [],
   "options": {
    "A": "When the caller speaks again or the test ends",
    "B": "When the answer has been silent for two seconds: faster, but a late delegation makes it wrong",
    "C": "At the first audio of the answer: immediate, but remarks before a delegation are often counted as answers",
    "Short": "Provide a different short answer (5 words)"
   },
   "recommendation": "A",
   "rationale": "The label is then always right. The cost is that Test Lab shows this turn's timing only when the next one begins.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "4af5ca0b",
    "presentation_id": "P125-C1",
    "status": "ready"
   }
  },
  {
   "feature": "125-turn-timing-telemetry",
   "id": "Q4",
   "question": "Should the greeting at the start and the goodbye at the end count as turns, with a timing event and a log entry?",
   "decision": "greeting-goodbye",
   "scope": "Greeting and goodbye in text and voice",
   "premises": [
    "The greeting and the goodbye are written without a question from the caller"
   ],
   "consequences": "Decides which answers count in later statistics",
   "prerequisites": [],
   "options": {
    "A": "No: neither gets an event or a log entry",
    "B": "Log entry only, marked as greeting or goodbye",
    "C": "Yes: both, marked as greeting or goodbye",
    "Short": "Provide a different short answer (5 words)"
   },
   "recommendation": "A",
   "rationale": "Counting them would mix start-up time into the answer times that #350 stores.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "4af5ca0b",
    "presentation_id": "P125-C1",
    "status": "ready"
   }
  },
  {
   "feature": "125-turn-timing-telemetry",
   "id": "Q5",
   "question": "What should happen when a turn fails, runs out of time or loses its client before the answer?",
   "decision": "failed-turns",
   "scope": "Turns that end without an answer and weren't interrupted by the caller",
   "premises": [
    "#141 shows no timing for a failed turn"
   ],
   "consequences": "Decides whether failed turns are visible in the console, the log or neither",
   "prerequisites": [],
   "options": {
    "A": "No event to the client, but a log entry with the result \"failed\" and the durations so far",
    "B": "Neither an event nor a log entry",
    "C": "Both, marked as failed (#141 would have to change)",
    "Short": "Provide a different short answer (5 words)"
   },
   "recommendation": "A",
   "rationale": "It matches #141, and operators still see how long a failed turn ran.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "4af5ca0b",
    "presentation_id": "P125-C1",
    "status": "ready"
   }
  }
 ]
}
```
