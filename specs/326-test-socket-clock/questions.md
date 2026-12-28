---
feature: 326-test-socket-clock
gate: clarify
round: 1
status: answered
presentation_id: P326-1
---

# Open questions: clarify round 1

**Presentation ID: `P326-1`**

Answer both in one pull request comment that starts with `@copilot`, for example
`@copilot P326-1 Q1: A, Q2: A`. `Q1: yes` accepts the recommendation. A question
you leave out stays open.

**What is known:** a small backward correction of the system clock causes exactly
the failure seen in CI. A throwaway test showed this on the current code. Whether
it was the cause in CI can't be proven, because the log has no clock data. The
measurements are in the [spec](spec.md).

## Ready

## Q1: Small backward clock steps

**Question:** May a backward step of the system clock within the allowed skew (one second at most) be tolerated, and in which checks? (FR-001 to FR-003)

Why it matters: this changes a written security rule. The
[conversation contract](../002-multimodal-agent-management/contracts/conversation.md)
of feature 002 says "Reject untrusted clocks, excessive skew or backward time",
and issue #326 suggests the opposite for small steps.

**Recommended:** Option A: the same step can hit any of the four checks. With B, the connection opens, but a step during the session still ends it. In the probe, 1 ms was enough in the management application and 20 ms in the runtime.

| Option | Description |
| --- | --- |
| A | Tolerate it in all four checks on this path: the ticket and connection check, the management application's link to the runtime, and the runtime's admission and permit checks. The runtime's checks also serve more than test sessions, for example the permits for quality judging. |
| B | Tolerate it only in the ticket and connection check that the issue names. |
| C | Keep refusing every backward step, and only improve the test output. The refusal can then happen again. |
| Short | Provide a different short answer (5 words at most) |

Depends on: none. Covers: [FR-001 to FR-003](spec.md#functional-requirements).
Scope, premises and consequences: with A or B, larger steps and any backward step
of the clock that measures elapsed time stay refused, and no time limit gets
longer than its signed or configured value. This spec and `docs/` would record
the new rule, because the files of feature 002 can't be edited here.

## Q2: Naming the clock as the cause

**Question:** Should the server log also say when the clock was the cause of a refusal? (FR-005)

Why it matters: the close reason alone wouldn't explain the next failure. A clock
refusal closes with `test_permission_denied`, and so do a wrong role, an unknown
ticket and an expired one.

**Recommended:** Option A: the next failure then names its cause, and the browser still gets the same general reason.

| Option | Description |
| --- | --- |
| A | Show the close code and reason in the test output, and write one server log entry when a clock check refuses. It has no caller or tester content. |
| B | Show only the close code and reason in the test output, as the issue suggests. |
| Short | Provide a different short answer (5 words at most) |

Depends on: none. Covers: [FR-004 and FR-005](spec.md#functional-requirements).
Scope, premises and consequences: the messages, close codes and close reasons
that the browser receives don't change in either option.

## Blocked

None.

## Settled

- Q1: A. Covers FR-001 to FR-003.
- Q2: A. Covers FR-004 and FR-005.

**Answer:** [Q1: A, Q2: A](https://github.com/PerfectThymeTech/allegro/pull/495#issuecomment-8156699438)
on 2026-12-28 for presentation `P326-1`. Copilot decided this in the maintainer's
local Allegro Project, under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
and posted it from his account, as principle XI allows since version 8.1.0. It
isn't a personal decision by him. If a review objects that a person must decide,
its thread stays open for him.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:9f41f69ba698d7325ae06173f7172fadf7aa6e92", "presentation_id": "P326-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
