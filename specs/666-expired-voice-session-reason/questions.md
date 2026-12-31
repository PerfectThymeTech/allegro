---
feature: 666-expired-voice-session-reason
gate: clarify
round: 1
status: answered
presentation_id: P666-1
---

# Open questions: clarify round 1

Presentation ID: **P666-1**. Answer both in one comment on the pull request, for example
`@copilot P666-1 Q1: A, Q2: A`. `Q1: yes` accepts the recommendation. An answer you leave out
stays open.

**What was found:** the background task that can win is the voice relay, which reads the events of
the voice model. If it notices the expiry first, it marks the session as ended and the reason is
lost. The client then gets 4403 `session_terminal` or, which the issue doesn't mention, 4502
`model_unavailable`. Details are in the
[spec](https://github.com/PerfectThymeTech/allegro/blob/f74381644c967d35a25982dc9ffc30d24be7e27a/specs/666-expired-voice-session-reason/spec.md).

## Ready

## Q1: Caller voice of the evaluation

**Question:** Does the caller voice of the evaluation get the same correction as the Test page?

Why it matters: the evaluation's simulated caller has its own voice endpoint with the same relay.
The code can lose the reason there in the same way. I read this in the code and didn't try it.

**Recommended:** Option A: both use the same relay, so correcting only one would leave a known
fault in the other.

| Option | Description |
| --- | --- |
| A | Yes: both endpoints are corrected, each with its own test. |
| B | No: only the Test page. The caller voice needs its own issue. |
| Short | Another short answer (5 words) |

Depends on: none. Covers: [edge cases and FR-001](https://github.com/PerfectThymeTech/allegro/blob/f74381644c967d35a25982dc9ffc30d24be7e27a/specs/666-expired-voice-session-reason/spec.md#edge-cases).
Scope, premises and consequences: decides whether a second endpoint is changed and tested. Its
own rule for the time limit stays.

## Q2: Another failure close to the expiry

**Question:** Which reason does the client get if another failure ends the session, and it also expires before it is closed?

Why it matters: closing takes a moment, and the time can run out in it. The answer decides whether
a real failure can look like an expiry.

**Recommended:** Option A: the issue asks for 4401 when a session ended because it expired. The
real failure stays visible for the tester and for operators.

| Option | Description |
| --- | --- |
| A | The first cause: a lost authority stays 4403, a failed voice model stays 4502. |
| B | Always 4401 `session_expired` once the time has run out. |
| Short | Another short answer (5 words) |

Depends on: none. Covers: [edge cases and FR-003](https://github.com/PerfectThymeTech/allegro/blob/f74381644c967d35a25982dc9ffc30d24be7e27a/specs/666-expired-voice-session-reason/spec.md#edge-cases).
Scope, premises and consequences: applies to every voice session this change covers. With B, a
failure shortly before the limit is reported as an expiry.

## Blocked

None.

## Settled

Answered by @marvinbuss in
[one comment](https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8243939668):

- **Q1: A.** Both endpoints are corrected, each with its own test.
- **Q2: A.** The first cause wins.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:f74381644c967d35a25982dc9ffc30d24be7e27a", "presentation_id": "P666-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
