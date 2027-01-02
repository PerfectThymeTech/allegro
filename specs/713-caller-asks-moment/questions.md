---
feature: 713-caller-asks-moment
gate: clarify
round: 1
status: answered
presentation_id: M713A
---

# Open questions: clarify round 1

The issue leaves two cases open. Everything else in the [spec](spec.md) follows it.

Presentation ID: **M713A**. Answer with one comment on the pull request, for example
`@copilot M713A Q1: A, Q2: A`. To accept both recommendations, write
`@copilot M713A Q1: yes, Q2: yes`. Questions you leave out stay open.

## Ready

## Q1: The caller goes on without a request

**Question:** When a caller asks for a moment and then adds a sentence that is not a request, such as "One moment. My card is upstairs.", should they still get the 60 seconds? (FR-003)

Why it matters: the issue says that only the newest words count, and that a request after "One moment" ends the moment. It doesn't say what other words do. Without a model request, the runtime can't tell reliably whether a sentence is a request.

**Recommended:** Option A: it follows "only the newest words count" literally, and "One moment… could you check my order?" gets the normal limit even if the voice answers it alone. The price is that "One moment. My card is upstairs." also gets only the normal limit, unless Allegro says something like "Take your time".

| Option | Description |
| --- | --- |
| A | No. Only the caller's last sentence counts. "One moment, I have to look for it." is one sentence and gets the 60 seconds. |
| B | Yes. Everything the caller said without a longer pause counts, until the agents work on a request. A request that the voice answers alone, such as "One moment… are you still open?", then also gets 60 seconds afterwards. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope: The caller's own words in voice calls. Consequences: With A, some callers who explain themselves are asked at the normal limit. With B, some silences after an answered request last 60 seconds before the question. With both, words after a longer pause are new words.

## Q2: The voice hands the words to the agents

**Question:** When the voice hands the caller's words to the agents as a request, should that end the moment, even if the caller only said "One moment, I have to look for it."? (FR-001, FR-003)

Why it matters: "One moment, could you check my order?" is one sentence with a listed phrase. Only the handover shows that it holds a request. But the voice could also hand over a plain "One moment", and then the two can't be told apart.

**Recommended:** Option A: the issue asks for the normal limit after a request, and the handover is the clearest sign of one. The issue reports no handover of a plain "One moment": the voice answered or stayed quiet.

| Option | Description |
| --- | --- |
| A | Yes. After a handover, only Allegro's answer counts, as today: "Take your time" still gives 60 seconds, other answers the normal limit. |
| B | No. The caller's words keep counting. "One moment, could you check my order?" in one sentence then also gives 60 seconds after the answer. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001, FR-003](spec.md#functional-requirements).
Scope: Caller words that lead to a request to the agents. Consequences: With A, a plain "One moment" that the voice hands over can still be asked at the normal limit. With B, the question after such a request can come about 30 seconds later than the issue asks.

## Blocked

None.

## Settled

- Q1: Option B, by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/714#issuecomment-8296313013), for presentation M713A. The caller's whole last turn counts:
  everything they said since Allegro last spoke. Covers: FR-003.
- Q2: Option B, by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/714#issuecomment-8296313013), for presentation M713A. A handover doesn't end the moment.
  Covers: FR-001, FR-003.

## Record of this list

```json
{"gate": "clarify", "revision": "commit:3177dcbba66e6feb78db5c4b505bd6c7341f95f4", "presentation_id": "M713A", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
