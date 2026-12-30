---
feature: 587-answer-sooner-voice
gate: clarify
round: 1
status: answered
presentation_id: P587-C1
---

# Clarify round 1

**Answered** by @marvinbuss on 2026-12-30 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8216180388):
Q1: A, Q2: A, Q3: A, Q4: A, Q5: A. See *Settled*. The questions below stay as they were
presented.

Presentation ID: **P587-C1**. The questions are about the [specification](spec.md) at
`65d5110d`. Answer in one comment on the pull request, for example
`@copilot P587-C1 Q1: A, Q2: yes`. `yes` accepts the recommendation, and
`@copilot P587-C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes, Q5: yes` accepts all of them.
Questions you leave out stay open.

## Ready

## Q1: Text before a handover or a tool

**Question:** When should the voice get the first sentence, given that the agent may still hand over or use a tool after writing it? (FR-003)

Why it matters: An agent sometimes writes "Let me check that for you." and only then hands over or uses a tool. Today nobody hears that text, because it is dropped. A sentence that was already spoken can't be taken back.

**Recommended:** Option A: A single sentence before a handover or a tool stays unheard, as today, and the wait is normally only for the next word. If more than one sentence comes first, what was heard stays in the history, and the next agent goes on without repeating it.

| Option | Description |
| --- | --- |
| A | As soon as the next sentence begins. What was already spoken stays in the history and isn't repeated. |
| B | As soon as the first sentence ends. The caller also hears short sentences such as "Let me check that for you." |
| C | Only when it's certain that no handover or tool follows. That is known only at the end of the answer, so nothing gets faster. |

Depends on: nothing. Covers: [FR-003](spec.md#functional-requirements).
Scope: Voice answers of all agents. Premises: Text before a handover or a tool is dropped today; Whether a handover or a tool follows is known only when the agent has finished the step. Consequences: Decides when the first sentence is spoken and which texts callers newly hear.

## Q2: Very short first sentence

**Question:** Should a very short first sentence such as "Sure." be spoken at once, or together with the next one? (FR-004)

Why it matters: "Sure." is spoken in less than a second. If the rest isn't ready then, the caller hears a gap, and the logged time looks better than the answer feels.

**Recommended:** Option A: Waiting for the second sentence costs little, avoids the gap, and also covers most full stops that don't end a sentence, such as "Dr." or "1.".

| Option | Description |
| --- | --- |
| A | Fewer than five words: together with the next sentence. |
| B | Always at once, however short. |

Depends on: nothing. Covers: [FR-004](spec.md#functional-requirements).
Scope: First sentence of a voice answer. Premises: The first sentence of an answer can be a single word. Consequences: Decides the length of the first spoken part and what the logged time means.

## Q3: The rest of the answer

**Question:** Should the rest of the answer follow in one piece when it is complete, or sentence by sentence while it is written? (FR-005)

Why it matters: Each piece is a separate handover to the voice. Many pieces can sound choppy and be reworded one by one. One piece can leave a gap if a long answer is written slowly.

**Recommended:** Option A: The first sentence is being spoken while the agent writes the rest, so the rest is often ready in time. The log shows how long the agent still wrote, so the next round can tell whether more pieces are worth it.

| Option | Description |
| --- | --- |
| A | In one piece, when the answer is complete. Long answers are split by size, as today. |
| B | Sentence by sentence, each as soon as it is complete. |

Depends on: nothing. Covers: [FR-005](spec.md#functional-requirements).
Scope: Voice answers with more than one sentence. Premises: The first sentence is spoken while the rest is written. Consequences: Decides how natural a long answer sounds and whether a gap can occur after the first sentence.

## Q4: More agents than Routing can be offered

**Question:** What should happen when a configuration has more agents than Routing can be offered at once? (FR-011)

Why it matters: Routing can be offered at most 128 tools and handovers together, but a configuration may have 200 agents in 50 communities. Without a rule, every request that starts at Routing would fail there.

**Recommended:** Option A: Every published configuration keeps working, and no community gets lost. An agent that doesn't fit is reached through the first agent of its community, as today.

| Option | Description |
| --- | --- |
| A | Goodbye and the first agent of every community always fit in. The other agents follow in a fixed order until the limit, and the log says when some are left out. |
| B | Above the limit, Routing gets only the first agents, as today, and the log says so. |
| C | Publishing such a configuration is refused with a message. |

Depends on: nothing. Covers: [FR-011](spec.md#functional-requirements).
Scope: Routing in voice and text. Premises: The model service accepts at most 128 tools and handovers together; A configuration may have 200 agents and 50 communities. Consequences: Decides whether very large configurations keep working and which agents they reach directly.

## Q5: Agents that no link reaches

**Question:** Should Routing also hand over to an enabled agent that no link from the first agent of its community reaches today? (FR-008)

Why it matters: Such an agent, with its tools, gets no requests from callers today. An editor may have left the link out by mistake or on purpose. With yes, callers can reach it as soon as this is released, without a new publication.

**Recommended:** Option A: The issue says "every enabled agent", and it is the simplest rule to understand. To keep an agent away from callers, an editor disables it.

| Option | Description |
| --- | --- |
| A | Yes, every enabled agent of the community. The release notes tell editors to check for agents without a link. |
| B | No, only agents that the links from the first agent lead to, directly or over other agents. |

Depends on: nothing. Covers: [FR-008](spec.md#functional-requirements).
Scope: Routing in voice and text. Premises: The issue asks that Routing sees every enabled agent of the communities it can reach; An agent without a link gets no requests from callers today. Consequences: Decides which agents, and so which tools, callers can reach.

## Blocked

None.

## Settled

- Q1: A, Q2: A and Q4: A ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8216180388)).
- Q3: A. Sentence by sentence becomes a follow-up if the log shows a gap. Nothing is
  prepared for it now ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8216180388)).
- Q5: A. The Handovers tab and the release notes say it clearly ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8216180388)).

The reply names no presentation ID. P587-C1 is the only list ever posted, the reply came
after it and answers every question by its number.

One choice of Copilot, which the later approval confirms: the
Handovers tab of Routing gets one corrected sentence, without a diagram. To change it,
say so in the same comment.

## Presentation record

```json
{
  "gate": "clarify",
  "revision": "commit:65d5110d1f34512fe73a4152645f27da06831d48",
  "presentation_id": "P587-C1",
  "ready_ids": [
    "Q1",
    "Q2",
    "Q3",
    "Q4",
    "Q5"
  ],
  "prior_ids": []
}
```
