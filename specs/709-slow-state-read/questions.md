---
feature: 709-slow-state-read
gate: analyze
round: 4
status: answered
---

# Implementation approval

**Answered** by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8302322094): Q17: approve.

## Q17: Implementation approval

**Question:** Do you approve the smaller spec, plan and tasks at `53562259` for implementation, also as the owner of the runtime and its security? Approving also confirms these agent decisions, which your comment doesn't mention: after a failed read, sound asks the store again only after half a second (D1); the log line also says `ended` when the call ends for another reason during a disturbance (D2); a state that overlapped another own write isn't kept (D3); no answer from the sign-in service becomes its own error (D4); every failed read that wasn't slow counts as refused by the store (Q4, as before).

**Recommended:** A, approve. It is the design that you described. In the trial, `admission.py` grows by 82 lines, within your 60 to 100.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/53562259844a6e22427e390ec89712998cfe684f/specs/709-slow-state-read/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/53562259844a6e22427e390ec89712998cfe684f/specs/709-slow-state-read/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/53562259844a6e22427e390ec89712998cfe684f/specs/709-slow-state-read/tasks.md) at `53562259`.

Why it matters: your approval of the larger plan doesn't cover this one, and implementation starts as
soon as you approve. The change decides how long a call may go on without a confirmed right, and the
constitution wants the owner of that area to review such a design first.

Why the agent decisions are needed:

- **D1, the pause for sound:** without it, each piece of sound waited 0.3 seconds for a slow store. In
  the trial only 41 of 300 pieces arrived, and the call ended after 3 seconds.
- **D2, `ended`:** sound can reach the 5 seconds before `watch` does and end the call. Without this, the
  log wouldn't name the cause.
- **D3, overlapping writes:** you asked for no order of reads and writes. This keeps only the counter
  that `main` already has and uses it for writes too. Without it, a late answer brought back an older
  state, and a call that was ready was refused its sound.
- **D4, the sign-in service:** today its silence looks like a wrong identity, which ends the call at once.

Good to know:

- **The price:** a right that is withdrawn during a disturbance can take up to about 6 seconds to end
  the call.
- **Text conversations are protected less than the issue asks.** They have no `watch`, so they have no
  log line. After a bad check they go on only while the last confirmed state is under 5 seconds old.
  That is almost always so, but one bad check can still end such a conversation.
- **Other files:** four more source files get 37 new lines together. Four existing tests need another
  setup; what they expect of a call stays the same.
- **More tests than you listed:** the simulated caller, the work of an agent, the sign-in service, a
  text conversation, and the corrections from the check.
- **Not checked independently:** my corrections after the check of this design. The trial has tests
  for those in the code.
- **The real store in `int`** hasn't been part of any trial.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot approve` or `@copilot Q17: A` on the pull request. |
| B | Request changes: comment `@copilot Q17: B` and describe them, or name the agent decision to overturn. |

## Settled

- The five points of the smaller design, its size, its tests and what is dropped:
  [decided by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8298159838).
- Q1 and Q2 still count: [answered by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104).
- All other earlier answers belong to the larger design. They are in the
  [earlier version](https://github.com/PerfectThymeTech/allegro/blob/3b516733203ec031bd037e772949c012b684c311/specs/709-slow-state-read/questions.md).

The reasons are in the [research](research.md#decisions) and the [ledger](gates.md#history).

### Analysis scan

All findings of this pass are settled at `53562259`.

```json
{"revision": "commit:53562259844a6e22427e390ec89712998cfe684f", "pass": 4, "finding_ids": ["F14", "F15", "F16", "F17", "F18", "F19"]}
```
