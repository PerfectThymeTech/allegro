---
feature: 505-cancelled-greeting-cleanup
gate: clarify
round: 1
status: open
presentation_id: P505C1
---

# Open questions: clarify round 1

The cause is reproduced, see the [spec](spec.md). These three decisions need a
person. Answer in one pull request comment, for example
`@copilot P505C1 Q1: A, Q2: A, Q3: A`, or in a live session. `yes` accepts a
recommendation. Unanswered items stay open.

Presented revision: `commit:15c274e10a5f2e365316d9e71034e4205f606edc`

## Ready

## Q1: Stop during the cleanup of a cancelled greeting

**Question:** Should this issue also correct a stop that interrupts the cleanup of a cancelled greeting? (FR-001)

Why it matters: the tester sees the same wrong "pending", but this is a second
gap that needs its own correction.

**Recommended:** Option A: it is the same promise to the tester, and correcting only the first gap would leave the issue half solved. It was reproduced with a slow shared record (2 of 2 runs).

| Option | Description |
| --- | --- |
| A | Correct both here, each with one focused test. That is one more test than the issue asks for, still within two tasks. |
| B | Correct only the likely cause of the failed run here. The second gap gets its own issue. |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements), edge cases.
Scope, premises and consequences: the stop may wait for this cleanup, within its existing limit.

## Q2: Which requests are corrected

**Question:** Should the correction apply to every model and tool request that is cancelled at this moment, not only to the greeting? (FR-001)

Why it matters: after the same fault during a call, the caller's next request of
that kind is refused.
[Issue #396 recorded this as a limit that stays](../396-greeting-first-request/research.md),
and the correction would remove it.

**Recommended:** Option A: all of them use the same code, so a special case for the greeting would be more work and leave the fault in the others.

| Option | Description |
| --- | --- |
| A | All model and tool requests. Voice connections stay as they are, because they end in another way. |
| B | Only the greeting. The recorded limit stays for all other requests. |

Depends on: none. Covers: [FR-001 and FR-002](spec.md#functional-requirements).
Scope, premises and consequences: if the shared record can't be reached within the existing limit, the request stays open as today.

## Q3: What the load test expects

**Question:** What should the load test expect when a greeting is cancelled before its request was sent? (FR-004)

Why it matters: the test ends with "exactly five requests were sent". When the
cause was reproduced, only four were sent, so the test would still fail after
the correction of the service.

**Recommended:** Option A: it stays strict and no longer fails when a slow machine cancels a greeting early. All five calls must still report `complete`.

| Option | Description |
| --- | --- |
| A | Each of the five greetings was either sent, or withdrawn cleanly before it was sent. Both together must be five. |
| B | Keep "exactly five sent" and give the greeting more time than 0.3 seconds in this test. The failure gets rarer, but stays possible. |
| C | Leave the check as it is. |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements), [SC-002](spec.md#measurable-outcomes).
Scope, premises and consequences: only the test changes, no limit of the service.
