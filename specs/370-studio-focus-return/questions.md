---
feature: 370-studio-focus-return
gate: analyze
round: 1
status: open
---

# Implementation approval

## Q3: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `1f6f2a88` for implementation? The fix keeps the measured size of each card when new canvas data arrives, so React Flow no longer hides the card that has the focus. Approving also confirms this agent decision: Q1: the plan names the restored keyboard journey under Principle XVII (it had called that principle unaffected).

**Recommended:** A, approve. A test that holds back the size measurements failed in every run without the fix and passed with it, in a scratch copy.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `1f6f2a88`.

Why it matters: implementation starts automatically once you approve. Two things
to know first:

- The fix is in `configuration_graph.py`, which the canvas of the configuration
  editor shares. `studio.py` doesn't change.
- The original failure is rare: under load, the keyboard test passed 10 of 10
  runs even without the fix. The 20 runs in T003 therefore only guard against
  regressions; the forced test is the proof.

Nothing has been implemented on the branch. Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q3: A` on the pull request. |
| B | Request changes: comment `@copilot Q3: B` and describe them, or name the agent decision to overturn. |
