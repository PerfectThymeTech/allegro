---
feature: 670-replay-end-test-wait
gate: analyze
round: 2
status: answered
---

# Implementation approval

**Answered** by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/671#issuecomment-8253145315): Q5: A, approve, with 10 rounds for the keyboard test from the start.

## Q5: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `ee43bdb6` for implementation? Approving also confirms these agent decisions: the new test runs as often as the keyboard test, in the same rounds (Q2); the upper limit of the wait is proven once by dropping the confirmation, because the page closes the connection itself after 10 seconds (Q3); both tests let the confirmation through right after "Replay finished.", so that a slow machine doesn't reach these 10 seconds (Q4).

**Recommended:** A, approve. Only one test file and the testing guide change, and the design passed a trial with the confirmation held back on a busy machine.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/ee43bdb612835110f0f1af6cddb95bee8aea2d21/specs/670-replay-end-test-wait/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/ee43bdb612835110f0f1af6cddb95bee8aea2d21/specs/670-replay-end-test-wait/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/ee43bdb612835110f0f1af6cddb95bee8aea2d21/specs/670-replay-end-test-wait/tasks.md) at `ee43bdb6`.

Why it matters: implementation starts as soon as you approve.

What is built:

1. A small helper that holds back the confirmed end of the replay. With it, the keyboard test and
   the voice test of today fail first, which proves the cause.
2. Both tests go back only after the page has closed the connection of the replay. That is the
   signal that it has handled the confirmed end.
3. A new test that goes back before the confirmation and expects the focus on the conversation.
4. One sentence in `docs/testing.md`.

Good to know:

- **The first commit fails on purpose.** `Project checks` is red until the second one.
- **The rounds take about 30 minutes**: about 25 for 20 rounds of the keyboard test and the new
  test, about 6 for three rounds of the voice test. If the time gets short, it's 10 rounds
  instead of 20, as you allowed, and the ledger says so.
- **The trial differs in one point.** There, the confirmation came just before "Back to session",
  not right after "Replay finished." (Q4).

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: start implementation. |
| B | Request changes: describe them, or name the agent decision to overturn. |

Earlier round: Q1 was answered in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/671#issuecomment-8248065283). The
question is in [this version](https://github.com/PerfectThymeTech/allegro/blob/3913c2e451da237be2169a62be0d62b0d876eed5/specs/670-replay-end-test-wait/questions.md).
