---
feature: 125-turn-timing-telemetry
gate: analyze
round: 4
status: open
---

# Open questions: approval

The analysis of the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at
`97bfc083` is clean. Only your approval is missing. Approve with one comment
on the pull request:

```text
@copilot approve, and defer the event's independent security and privacy reviews to #299
```

To ask for changes instead, describe them or name the decision to change, for
example `@copilot Q17: B, Q11: <your choice>`.

## Q17: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `97bfc083` for implementation, and defer the independent security and privacy reviews of the `turn.timing` event to #299, to be done before Console v2 is switched on? The `test.turn` log entry isn't part of the deferral: it starts with the next runtime deployment. Approving also confirms these agent decisions: Q6: voice events show agents and tool calls with their times inside "agents" (#141 needs them); Q7: each tool call says completed or failed, without the reason (#141 names failed calls); Q8: an undelegated turn without a known end of sentence counts from the arrival of the caller's last words and is marked `estimated` (it has no delegation to count from); Q9: a spoken request to clarify is an answer, the spoken line after a failure isn't (only the first is a reply); Q11: an event that is too large drops tool calls first, then handovers, never agents (agents always fit); Q12: a client lost after an undelegated answer gives a completed log entry and no event (the answer had started); Q13: until T008, handovers are empty and limits are 0 (each push says what its event holds); Q14: caller words with neither an answer nor a delegation aren't a turn of their own (the next words continue it); Q15: late words of the same sentence belong to the turn in which they were spoken (one sentence is one turn); Q16: only words that the runtime accepts as caller speech place the timeline (a stray position would shift later waits).

Why it matters: Implementation starts automatically once you approve. All checklist items are checked.

**Recommended:** Option A: The analysis found nothing open, and the event stays off until Console v2 is switched on.

| Option | Description |
| --- | --- |
| A | Approve and defer both reviews of the event to #299: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**What the deferral means:** the event stays off because the console asks for
it only in Console v2, which is off by default. Tests prove this before merge.
To undo it, select the legacy console. The [plan](plan.md#review-deferral) has
the reasons, proof and owners. Reviews of this pull request aren't deferred.

**One thing for you to do:** #299 has no entry for these two reviews and the
check of the voice timeline yet. An agent can't edit issues here, so please
add one.

Earlier answers and decisions are in the
[specification](spec.md#clarifications) and the [ledger](gates.md).
