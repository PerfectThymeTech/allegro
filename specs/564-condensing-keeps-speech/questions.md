---
feature: 564-condensing-keeps-speech
gate: analyze
round: 1
status: answered
---

# Implementation approval

## Q1: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `5f90fe4` for implementation? Approving also confirms these choices that the issue doesn't name: words that began earlier than the entries that stay are placed by their start time, not at the end; words that began within the condensed part stay as spoken, after the account; and the new words don't start a second condensing right away, because the next model step checks the size anyway. The work starts only once #558 is in `main`, because the mark for missing words comes from there. If you approve earlier, comment `@copilot continue` after #558 is merged.

**Recommended:** A, approve. The fix changes one function, in two tasks. In a trial copy outside the repository, the caller's words were missing without the fix and reached the agent with it. The tests at the voice endpoint haven't run to the end yet; the second task and CI run them.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `5f90fe4`, or only the
[trial and decisions](research.md).

Why it matters: implementation starts once you approve.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q1: A` on the pull request. |
| B | Request changes: comment `@copilot Q1: B` and describe them. |

## Answer

Q1: A, approved in
[@marvinbuss's comment](https://github.com/PerfectThymeTech/allegro/pull/565#issuecomment-8194401116).
