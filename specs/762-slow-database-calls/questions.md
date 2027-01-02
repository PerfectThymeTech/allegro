---
feature: 762-slow-database-calls
gate: clarify
round: 1
status: answered
presentation_id: P762-1
---

# Open questions: clarify round 1

Answer in one pull request comment that starts with `@copilot` and names the list, for example:
`@copilot P762-1 Q1: A, Q2: A, Q3: A`. `Q2: yes` accepts the recommendation. Questions you leave
out stay open. A short answer of up to five words is fine too.

The issue already decides the rest. The [spec](spec.md) also assumes that:

- a failed write of the silence clock never ends a call, whatever caused the write (FR-006), and
- the 200 ms count for the sound in both directions (SC-001). The issue only measured the sound coming in.

Say so if one of them is wrong.

## Ready

## Q1: Checks that aren't for sound

**Question:** May checks for text and around an agent's tool call also use a known state of up to 5 seconds, without waiting for the store?

Why it matters: in a quiet text conversation, a withdrawal that is stored elsewhere could be noticed up to about 5 seconds later than today.

**Recommended:** Option A: one rule is simpler. Starting a tool is itself a write that only succeeds if the stored state hasn't changed, so it stays protected.

| Option | Description |
| --- | --- |
| A | Yes, the same rule everywhere. |
| B | Text output yes, but checks around a tool call use a state of at most half a second, and wait if needed. |
| C | No, only sound. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements), [FR-008](spec.md#functional-requirements).

## Q2: Words that can't be stored

**Question:** If the caller speaks but the silence clock can't be stored until its stored limit has passed, should the call still go on?

Why it matters: today the stored limit ends the call, even if the caller is speaking at that moment.

**Recommended:** Option A: it is what the issue asks for. A refusal and the total time still end the call, and so do 5 seconds without a confirmed state.

| Option | Description |
| --- | --- |
| A | Yes, as long as the store still confirms the call. All other limits stay. |
| B | Yes, but for at most 30 seconds past the stored limit. |
| C | No, the stored limit ends the call, as today. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).

## Q3: Where the 200 ms are checked

**Question:** How should the limit of 200 ms for 99 % of the sound be checked?

Why it matters: you measured 119 ms on a fast computer. CI machines are shared and slower, so a strict check there could block merges for no reason.

**Recommended:** Option A: with the fault, the sound was 7 to 10 seconds late, so 1 second tells the fault from a slow machine. The real limit is still proven.

| Option | Description |
| --- | --- |
| A | CI checks that all five calls hold and 99 % of the sound is at most 1 second late. A recorded run on a named computer shows the 200 ms. |
| B | CI checks the 200 ms itself. |
| C | CI checks only that all five calls hold. A recorded run shows the 200 ms. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [SC-001](spec.md#measurable-outcomes).

## Blocked

None.

## Settled

None.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:22574a932762bc5a104d85907e013c9d615230ce", "presentation_id": "P762-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
