---
feature: 174-conversation-insights
gate: clarify
round: 1
status: answered
presentation_id: P174-C1
---

# Open questions: clarify round 1

**Q1: A, Q2: A, Q3: A**, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/508#issuecomment-8162916443), which also decides how the card reads. Copilot decided them under the maintainer's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). They aren't personal decisions of the maintainer.

**Presentation ID: P174-C1.** Three questions on what the two rules calculate. The rest follows from the issue and
is in the [spec](https://github.com/PerfectThymeTech/allegro/blob/4980542dc0f12c5e7e78d7f983097fe8f83a068d/specs/174-conversation-insights/spec.md).

Answer in one pull request comment, for example `@copilot P174-C1 Q1: A, Q2: yes, Q3: B`. `yes` accepts the
recommendation, and questions you leave out stay open. In a live session, answer in the chat.

## Ready

## Q1: Period of the revision before

**Question:** Which conversations of the revision before are compared with the last seven days of the live revision? (FR-001)

Why it matters: a revision gets no new conversations once it is replaced, so this decides how long after a release the card can show the finding.

**Recommended:** Option A: the finding stays visible while callers keep interrupting more often. With B it disappears within a week of the release, even if nothing got better.

| Option | Description |
| --- | --- |
| A | Those from the seven days before the live revision was published. This works until these records are deleted: tests after 30 days, real conversations after 90. |
| B | Only those from the last seven days, on both sides. |

Depends on: none. Covers: [FR-001](https://github.com/PerfectThymeTech/allegro/blob/4980542dc0f12c5e7e78d7f983097fe8f83a068d/specs/174-conversation-insights/spec.md#functional-requirements).
Scope, premises and consequences: the interruption rule only. The live side is always the last seven days.

## Q2: Interruptions per voice conversation

**Question:** Are an agent's interruptions divided by the voice conversations it took part in, or by all voice conversations of the revision? (FR-001)

Why it matters: this decides the percentage in the sentence, and which voice conversations must number at least 50 on each side.

**Recommended:** Option A: with B, "Interruptions on Billing Desk up 12%" could simply mean that more callers reached Billing.

| Option | Description |
| --- | --- |
| A | Those the agent took part in. It needs 50 of them on each side, so agents with few calls get no finding. |
| B | All voice conversations of the revision. 50 in total on each side are enough. |

Depends on: none. Covers: [FR-001](https://github.com/PerfectThymeTech/allegro/blob/4980542dc0f12c5e7e78d7f983097fe8f83a068d/specs/174-conversation-insights/spec.md#functional-requirements).
Scope, premises and consequences: the interruption rule only. The limits themselves stay as the issue sets them.

## Q3: Largest effect

**Question:** How are findings of the two rules ranked to choose the three with the largest effect? (FR-005)

Why it matters: one rule gives a percentage and the other a number of conversations. With more than three findings, the ranking decides which ones are hidden.

**Recommended:** Option A: it compares both rules by how much happened this week. An agent with many calls and 12% more interruptions can then rank above one with few calls and 50% more.

| Option | Description |
| --- | --- |
| A | By one number for both: the additional interruptions this week compared with the rate before, or the conversations that moved on. |
| B | The strongest finding of each rule first, then the next strongest in turn. If both rules found something, both show. |
| C | By the number in the sentence, so 12% ranks above 9 conversations. |

Depends on: none. Covers: [FR-005](https://github.com/PerfectThymeTech/allegro/blob/4980542dc0f12c5e7e78d7f983097fe8f83a068d/specs/174-conversation-insights/spec.md#functional-requirements).
Scope, premises and consequences: only the order and the choice of findings. Their sentences don't change.

## Blocked

None.

## Settled

None.

## Presentation

```json
{"gate": "clarify", "revision": "commit:4980542dc0f12c5e7e78d7f983097fe8f83a068d", "presentation_id": "P174-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
