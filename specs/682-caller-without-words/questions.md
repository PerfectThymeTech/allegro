---
feature: 682-caller-without-words
gate: clarify
round: 1
status: answered
presentation_id: P682-C1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Presentation ID: **P682-C1**

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P682-C1 Q1: A, Q2: yes, Q3: yes`.
- **In a live agent session**, answer in chat when the agent asks.

Name any or all questions in one reply. Omitted ones stay open. `Q2: yes` accepts the
recommendation. Write `defer Qn: <reason>` to
defer a question with low impact.

## Ready

## Q1: Which failures get a second request

**Question:** Which failures of the caller's model get the one second request in a voice call? (FR-002)

Why it matters: The issue asks for it when an answer can't be used, but it also names a refused request and a busy model as causes, and the log can't say which one it was.

**Recommended:** Option A: ask once more after every failure except a conversation that is too long, because none of these failures is Allegro's fault, and one rule for all is the smallest change that also helps with a busy model.

| Option | Description |
| --- | --- |
| A | Every failure, except a conversation that is too long for the model. If the model is busy or can't be reached, the second request waits one second. |
| B | Only an answer that can't be used: incomplete, not readable or refused by the model. A busy or unreachable model ends the call at once, as today. |
| C | As B, but while the model is busy or can't be reached, the caller waits and asks again until its minutes are over, as text conversations do. |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements).
Scope: simulated callers in the runtime. Premises: The runtime asks the model exactly once per turn today; A busy or unreachable model ends a voice call but not a text conversation.
Consequences: B can still end a call as Error because of one busy moment; C needs more code and can keep a call silent for minutes.

## Q2: Text conversations

**Question:** What should happen in a text conversation when the caller's model gives an answer that can't be used, also when it goes on without words? (FR-006)

Why it matters: Such an answer ends a text conversation as an error too. It comes from another place than the issue names (domain/caller_turn.py, not written_caller.py), and a text caller can't wait today.

**Recommended:** Option A: the runtime asks the model once more, and a second such answer ends the conversation as today. This stays in the runtime and covers the same failure. Without a caller that can wait, a second request is the closest to the rule for calls.

| Option | Description |
| --- | --- |
| A | The runtime asks the model once more, also when it went on without words. After a second such answer the conversation ends as an error, as today. |
| B | Text conversations stay as they are. Only voice calls change. |
| C | A text caller can also wait. This needs a change in the console, which the issue excludes. |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope: simulated callers in the runtime. Premises: A text conversation ends at the first unusable answer today; The console already waits and asks again when the model is busy or can't be reached; No change in the console is wanted.
Consequences: With A, two answers without words in a row still end a text conversation; with B, the same failure stays there.

## Q3: Time for both requests

**Question:** How long may both requests of one turn take together? (FR-004)

Why it matters: One request may take 30 seconds today. After 30 seconds of silence Allegro asks whether the caller is still there, and after 60 it says goodbye.

**Recommended:** Option A: 30 seconds together. Then a caller is never silent for longer than today, and a slow model can't make a call end as if Allegro had ended it. The seen failure came after 3.6 seconds, so there is enough time for a second request.

| Option | Description |
| --- | --- |
| A | 30 seconds together, as one request today. A request that uses up all of the time gets no second one, and the call ends with this reason. |
| B | 30 seconds each, so up to 60 seconds. In text conversations the console gives up after 40 seconds, so there it could fail anyway. |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope: simulated callers in the runtime. Premises: One request has a limit of 30 seconds; The console waits at most 40 seconds for the next text message.
Consequences: With A, a very slow answer ends the call without a second request; with B, Allegro can say goodbye while the caller's model is still being asked.

## Blocked

None.

## Settled

All three answers are from @marvinbuss in [one comment](https://github.com/PerfectThymeTech/allegro/pull/685#issuecomment-8256340504) and apply to revision
`588446ea5b1462e7dd63a40d4c06d34078725ebf`.

- Q1: A, every failure except a conversation that is too long; one second of waiting if the model is busy or can't be reached. Covers: [FR-002](spec.md#functional-requirements).
- Q2: A, once more in the runtime, no change in the console. Covers: [FR-006](spec.md#functional-requirements).
- Q3: A, 30 seconds together. Covers: [FR-004](spec.md#functional-requirements).

## Presentation record

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:588446ea5b1462e7dd63a40d4c06d34078725ebf",
    "presentation_id": "P682-C1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3"
    ],
    "prior_ids": []
  }
}
```
