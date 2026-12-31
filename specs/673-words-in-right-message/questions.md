---
feature: 673-words-in-right-message
gate: clarify
round: 1
status: answered
presentation_id: P673-1
---

# Open questions: clarify round 1

The [spec](spec.md) is written. @marvinbuss answered all four questions with option A in
[one comment](https://github.com/PerfectThymeTech/allegro/pull/677#issuecomment-8255393658). The answers are in the spec.

**Presentation ID: P673-1.** Answer in one comment on the pull request, for example
`@copilot P673-1 Q1: A, Q2: A, Q3: A, Q4: A`. `Q2: yes` accepts a recommendation, and a short answer of
up to five words also works. Questions you leave out stay open.

```json
{"gate": "clarify", "revision": "commit:683161696e47b7af300851f4cc4b728c387d122a", "presentation_id": "P673-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Ready

## Q1: Unheard words

**Question:** What happens to words whose sound was never heard, because the agent was interrupted or the call ended? (FR-004)

Why it matters: Editors and judges read these messages as what the caller heard. Issue 673 names such words, but doesn't say whether they disappear.

**Recommended:** Option A: The text then says what was heard, as FR-009 of feature 363 wants. The unheard words of an answer are no longer readable anywhere.

| Option | Description |
| --- | --- |
| A | Leave them out. The piece of text during which the sound stopped stays whole, so a message can end a word or so too late |
| B | Keep them at the end of the message that was interrupted, so the text shows what the agent wanted to say |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-004](spec.md#requirements).
Scope, premises and consequences: Applies to both sides of new calls. The words arrive before their sound. Decides which words of an interrupted or cut message are stored.

## Q2: Agent change without a pause

**Question:** When another agent goes on with a pause of less than 0.3 seconds, does its text start a new message? (FR-002)

Why it matters: Today both agents then share one message under the first agent's name. Feature 363 decided to wait for a pause of 0.3 seconds, but issue 673 wants every word under the agent that said it.

**Recommended:** Option A: Only this puts every word under the right agent. It replaces the earlier decision, and the time of the change is then only as exact as the times of the words.

| Option | Description |
| --- | --- |
| A | Yes. A new message starts where the new agent's words start, also without a pause |
| B | No. As today, a new message starts only after a pause of 0.3 seconds, and until then the words stay under the first agent |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-002](spec.md#requirements).
Scope, premises and consequences: Applies to changes of the agent in new calls. Feature 363 agent decision Q20 waits for a pause of 0.3 seconds. Replaces or keeps an earlier decision about messages at a handover.

## Q3: Long pause in a sentence

**Question:** May a message still end in the middle of a sentence when the voice itself is silent there for a second or longer? (FR-001, SC-002)

Why it matters: The third criterion of the issue allows this only after an interruption. But a message ends after one second of silence, and the turn-taking judge uses the times of the messages.

**Recommended:** Option A: The text then shows a real pause of the voice, which is a fault worth seeing. Joining sentences would change the times that the judge uses.

| Option | Description |
| --- | --- |
| A | Yes. The rule of one second stays, and such a real pause doesn't count against the criterion |
| B | No. The message goes on until the sentence ends, however long the pause is |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-001](spec.md#requirements), [SC-002](spec.md#success-criteria).
Scope, premises and consequences: Applies to the end of messages in new calls. A message ends after one second of silence. Decides how the third acceptance criterion is read.

## Q4: Proof in a recorded run

**Question:** When is the new recorded run checked, and who starts it? (SC-002)

Why it matters: The run needs `int` with the corrected app. I can't start or listen to one from here, so the third criterion can't be proven by automated tests alone.

**Recommended:** Option A: `int` normally runs what is merged, and the change touches only the text of new calls, so it's easy to correct or revert. The issue is closed by the merge and has to be opened again if the run shows a fault.

| Option | Description |
| --- | --- |
| A | After the merge: you start a recorded run in `int` and note the result in issue 673. The automated tests are enough to merge |
| B | Before the merge: you put this branch on `int` and start the run, and the pull request waits for the result |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [SC-002](spec.md#success-criteria).
Scope, premises and consequences: Applies to the third acceptance criterion of issue 673. A recorded run needs the corrected app in int. Decides what the merge waits for.
