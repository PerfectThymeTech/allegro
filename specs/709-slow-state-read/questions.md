---
feature: 709-slow-state-read
gate: analyze
round: 3
status: answered
---

# Implementation approval

**Answered** by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296511687): Q16: approve.

## Q16: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `1b4c4f5c` for implementation, also as the owner of the runtime and its security? Approving also confirms these agent decisions: every failed read that wasn't slow counts as refused by the store (Q4); a successful check by any part of the call ends the repeat (Q6); each disturbance writes exactly one log line with the ID of the call (Q7); the documents say that a voice call that ends this way gives the browser another existing reason (Q8); an interruption during a disturbance has the same effect as at any other time (Q9); the tests of the 5 seconds cover voice, text and the simulated caller (Q10); a read that began during one of our own writes may be used again until the write ends, as today (Q14); one more test covers a slot that is released while the model in a text conversation is silent (Q15).

**Recommended:** A, approve. The last check of the design found nothing HIGH, and its three smaller points are corrected. The main part worked in a trial copy outside the repository, with a stand-in for the store.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/1b4c4f5cbaa1e3cf394add41be26746d5ff16f73/specs/709-slow-state-read/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/1b4c4f5cbaa1e3cf394add41be26746d5ff16f73/specs/709-slow-state-read/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/1b4c4f5cbaa1e3cf394add41be26746d5ff16f73/specs/709-slow-state-read/tasks.md) at `1b4c4f5c`.

Why it matters: implementation starts as soon as you approve. The change decides how long a call
may go on without a confirmed right, and the constitution wants the owner of that area to review
such a design first.

What is built:

1. A running call survives a slow or failed check. It ends after 5 seconds without a successful
   one, or at once after a confirmed refusal.
2. The log line `test.check` names the cause.
3. Tests for voice, text and the simulated caller, and corrected pages in `docs/`.

Good to know:

- **The price:** if the right of a call is withdrawn while the store gives no answer, the call can
  go on for about 5 seconds more. Tools and requests to the model wait during that time.
- **Not tried in code:** the rule for a fresh state, the exact reason while an agent works (Q12),
  and the rule for overlapping reads and writes (Q13 and Q14). For the last one I only ran a
  simulation. T002 and T003 test all of them.
- **Not checked independently:** my corrections after the last check (Q14 and Q15), because you
  asked for only one more check.
- **The real store in `int`** hasn't been part of any trial.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot approve` or `@copilot Q16: A` on the pull request. |
| B | Request changes: comment `@copilot Q16: B` and describe them, or name the agent decision to overturn. |

## Settled

- Q1 to Q3: [answered by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104).
- Q11, Q12 and the rule for a fresh state: [answered by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524).
- Q13 and the simpler rule for reads: [answered by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296216055). It replaces my
  decision Q5. The question is in the
  [earlier version](https://github.com/PerfectThymeTech/allegro/blob/98be510e4328a8c19e1ef58af6cef999c3e2487e/specs/709-slow-state-read/questions.md).

The reasons for the agent decisions are in the [ledger](gates.md#history).

### Analysis scan

The three findings are settled at `1b4c4f5c`.

```json
{"revision": "commit:98be510e4328a8c19e1ef58af6cef999c3e2487e", "pass": 3, "finding_ids": ["F11", "F12", "F13"]}
```
