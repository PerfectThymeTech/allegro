---
feature: 350-record-turn-latency
gate: clarify
round: 1
status: answered
presentation_id: P350-C1
---

# Open questions: clarify round 1

All three are answered with the recommendation (A). Copilot decided them under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted them [from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543).
The round was answered in one comment, for example:

`@copilot P350-C1 Q1: yes, Q2: yes, Q3: A`

`yes` accepts the recommendation. Questions you leave out stay open. To put one
off, write `defer Qn: <reason>`. In a live session, answer in chat with the same ID.

The questions refer to the [specification at f085845](https://github.com/PerfectThymeTech/allegro/blob/f085845/specs/350-record-turn-latency/spec.md).

### Presentation

```json
{"gate": "clarify", "revision": "f085845", "presentation_id": "P350-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```

## Ready

## Q1: Number of turns in the totals

**Answer:** A: timed and estimated turns, for voice and for text, for each bucket and for the whole period. ([source](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543))

**Question:** Should each time bucket and the whole period also say how many turns were timed, and how many of those were estimated?

Why it matters: The issue asks only for percentiles in the totals. But the Quality page (#149) hides values based on too few turns, and it can't do that without the count.

**Recommended:** Option A: #149 needs the count, and it costs two small numbers for each kind of turn.

| Option | Description |
| --- | --- |
| A | Yes: timed and estimated turns, for voice and for text. |
| B | Only the number of timed turns. |
| C | No: only p50, p95 and p99, as the issue lists them. |
| Short | Another answer in at most 5 words |

Depends on: none. Covers: [FR-007](https://github.com/PerfectThymeTech/allegro/blob/f085845/specs/350-record-turn-latency/spec.md#functional-requirements).

Scope: Contents of the totals. Premises: #149 hides values under a minimum number of turns; Issue 350 lists only percentiles for the totals. Consequence: Decides which optional count fields the contract gains in the totals.

## Q2: Older conversations in a period

**Answer:** A: leave older records out of the percentiles, without a count. ([source](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543))

**Question:** When a period contains conversations recorded before this change, is it enough that they add nothing to the percentiles, without a separate count of them?

Why it matters: "Counts as no timing" can mean that they are left out, or that the totals say how many there were. Without a count, a week in which only half of the conversations have times looks like any other.

**Recommended:** Option A: It only matters until older records expire, and recording is off everywhere today, so there should be hardly any.

| Option | Description |
| --- | --- |
| A | Yes: leave them out of the percentiles and add no count. |
| B | No: the totals also say how many conversations have no timing because they are older. |
| Short | Another answer in at most 5 words |

Depends on: none. Covers: [FR-010](https://github.com/PerfectThymeTech/allegro/blob/f085845/specs/350-record-turn-latency/spec.md#functional-requirements).

Scope: Older records in the totals. Premises: Recording is off in every environment; Records expire. Consequence: Decides whether readers can tell an older conversation from one without timed turns.

## Q3: Waits longer than 10 seconds

**Answer:** A: at most 10 percent off up to 60 seconds. Longer waits count as 60 seconds. ([source](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543))

**Question:** How precise should the values be for turns that take longer than 10 seconds?

Why it matters: The issue sets the accuracy only up to 10 seconds. Slow agents and tools can take longer, and those are the conversations an operator looks for.

**Recommended:** Option A: It takes only a few more steps, agents may work at most 60 seconds on one turn, and the slowest conversations can still be told apart.

| Option | Description |
| --- | --- |
| A | At most 10 percent off up to 60 seconds. Longer waits count as 60 seconds. |
| B | At most 10 percent off up to 10 seconds. Longer waits count as 10 seconds. |
| Short | Another answer in at most 5 words |

Depends on: none. Covers: [FR-009 and the edge case for long turns](https://github.com/PerfectThymeTech/allegro/blob/f085845/specs/350-record-turn-latency/spec.md#edge-cases).

Scope: Range of the latency steps. Premises: Accuracy is decided only for 0.1 to 10 seconds; Slow turns must not be dropped. Consequence: Decides the number of fixed steps. Changing them later makes older summaries hard to add up.

## Blocked

None.

## Settled

None.
