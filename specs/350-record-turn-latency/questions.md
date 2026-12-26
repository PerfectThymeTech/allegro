---
feature: 350-record-turn-latency
gate: analyze
round: 2
status: answered
---

# Open questions: approval

The analysis found nothing open. Only the approval is missing. Answer in one
pull request comment, for example `@copilot Q6: A`, or `@copilot Q6: B` followed
by the changes you want.

The answers to clarify round 1 are in the [specification](spec.md#clarifications)
and in [the earlier version of this file](https://github.com/PerfectThymeTech/allegro/blob/87c6a9b/specs/350-record-turn-latency/questions.md).

## Q6: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `87c6a9b` for implementation, and defer the independent privacy review to #287, to be done before recording is first switched on? Approving also confirms these agent decisions: Q4: when a text conversation from before this change continues, only its later turns count (the earlier times were never stored); Q5: timing takes up to 1 KiB of the room for single events such as tool calls, so a very long record is marked truncated slightly earlier (the 32 KiB limit must hold).

Why it matters: Implementation starts automatically once you approve. All checklist items are checked.

**Recommended:** Option A: The analysis found nothing open, and recording is off in every environment.

| Option | Description |
| --- | --- |
| A | Approve and defer the privacy review to #287: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**What to know before approving**

- **Both release orders work.** The runtime sends the new values only when a
  request has the header `Prefer: turn-latency`. The new console always sends it.
  An older console doesn't, and gets the same fields as today.
- **Going back to an older runtime has a limit.** It answers `503` when it reads
  a record with timing, or a list page that contains one. This ends when the
  records expire or the newer runtime is back. No such record exists while
  recording is off. [Research R8](research.md#r8-going-back-to-an-older-runtime)
  has the details.

**What the deferral means:** records will keep how long callers waited, so an
independent privacy owner has to review the design. While recording is off,
nothing is collected, stored or returned, and tests prove this before merge. To
undo the change, revert the pull request. #287 decides about switching recording
on, but doesn't mention this review yet. The [plan](plan.md#review-deferral) has
the reasons, proof and owners. Reviews of this pull request aren't deferred.
