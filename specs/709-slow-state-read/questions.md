---
feature: 709-slow-state-read
gate: clarify
round: 1
status: answered
presentation_id: S709A
---

# Open questions: clarify round 1

**Answered:** @marvinbuss chose A for all three in [this comment](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104).

Three cases weren't settled by the issue. Everything else in the [spec](spec.md) follows it.

Presentation ID: **S709A**. Answer with one comment on the pull request, for example
`@copilot S709A Q1: A, Q2: A, Q3: A`. To accept all recommendations, write
`@copilot S709A Q1: yes, Q2: yes, Q3: yes`. Questions you leave out stay open.

## Ready

## Q1: An agent's own check

**Question:** When an agent's own check of the stored state fails once while it prepares an answer, should the check be repeated within the time the agent already has? (FR-001, FR-006)

Why it matters: the agent checks the state itself before its work. A slow check there may already use the agent's time of up to 10 seconds, but one failed check ends the whole call today. The issue says that an agent's work keeps its limits, and also that one failed read doesn't end a call.

**Recommended:** Option A: the time limit stays as it is, as the issue asks, and the caller still hears the whole answer. Without the repeat, the same fault would still cut calls off at this place.

| Option | Description |
| --- | --- |
| A | Repeat it. The agent gets no extra time, and the call ends if no check succeeds for 5 seconds. |
| B | Don't repeat it. One failed check of an agent still ends the call, as today. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001, FR-006](spec.md#functional-requirements).
Scope: Checks in a running call before and during an agent's work. Consequences: With B, a single failed read can still end a call while an agent works.

## Q2: Identity check without an answer

**Question:** When the identity of the workload can't be checked because the sign-in service doesn't answer, should the call go on for up to 5 seconds, as with a slow store? (FR-001, FR-003)

Why it matters: the once-per-second check also verifies the identity of the management app. It needs public keys from Microsoft Entra, which the runtime fetches again every five minutes, so also during calls. If that fetch is slow or fails, the call ends today, although nobody refused anything.

**Recommended:** Option A: no answer isn't a refusal. An identity that is wrong or has expired still ends the call at once. The price is that such a change can be noticed up to 5 seconds later while the sign-in service is down.

| Option | Description |
| --- | --- |
| A | Treat it like a slow store: repeat the check, and end the call after 5 seconds without success. The log names the sign-in service as the cause. |
| B | End the call at once, as today. Only the stored state gets the 5 seconds. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001, FR-003](spec.md#functional-requirements).
Scope: The identity part of the once-per-second check in voice calls and simulated callers. Consequences: With A, a third cause joins the log: no answer from the sign-in service. With B, a slow sign-in service still ends calls.

## Q3: Start of the 5 seconds

**Question:** Should the 5 seconds count from the first check that gets no answer, instead of from the last one that succeeded? (FR-002)

Why it matters: a voice call checks every second, so both are nearly the same. A text conversation only checks when something happens. If the model thinks for 6 seconds, the last success is already older than 5 seconds, and the first slow check would end the answer at once.

**Recommended:** Option A: every call gets the same patience. In a voice call the last success is then at most about 6 seconds old, still far below the 20 seconds of a takeover.

| Option | Description |
| --- | --- |
| A | From the start of the first check that fails or is slow. |
| B | From the last successful check, exactly as the issue words it. Text conversations would then also need a check every second. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements).
Scope: All running voice calls, text conversations and simulated callers. Consequences: With B, text conversations read the store more often. With A, a text conversation can rely on a state that is older than 5 seconds.

## Blocked

None.

## Settled

None.

## Record of this list

```json
{"gate": "clarify", "revision": "commit:38bf9660f9aedad09e1eb33dc838e453d63da377", "presentation_id": "S709A", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
