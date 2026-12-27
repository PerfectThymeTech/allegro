---
feature: 415-studio-minimap-focus
gate: analyze
round: 1
status: open
---

# Implementation approval

## Q1: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `5f0271f9` for the repair that is already on this branch? The fix keeps focused buttons and all cards clear of the minimap, and removes only the confirmed handover. Approving also confirms this agent decision: the visual result is the one in the image of this pull request, with every card above or left of the minimap (it is what the issue asks for and changes no color, text or control).

**Recommended:** A, approve. All three defects were seen without the fix, and the tests pass with it.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `5f0271f9`.

Why it matters: after the approval, Copilot runs `ci.py check`, the two changed
test files and the converge pass, and merges `main` before the last push. No
code change is planned. Two things to know first:

- **The tests show two of the defects only indirectly.** Without the fix, the
  browser test stops at the hidden **Collapse** button, before **Fit to
  screen**. The unit test fails because `remove` now takes the kind as well. In
  scratch copies of both tests, a card was covered after **Fit to screen**, and
  confirming gamma removed the handover to Peer.
- **The scope record cites spec 162.** It accepts a document in the repository,
  not an issue. The spec's text names issue #415 as the source.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q1: A` on the pull request. |
| B | Request changes: comment `@copilot Q1: B` and describe them, or name the agent decision to overturn. |
