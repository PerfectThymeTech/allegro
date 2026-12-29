---
feature: 344-windows-worker-check
gate: analyze
round: 1
status: answered
---

# Implementation approval

## Q1: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `3159a395` for implementation? On Windows the test waits up to five seconds for the stopped worker to disappear, and it still fails if the worker survives. Only the test changes, not the cleanup. The test `test_outer_timeout_reaps_nested_editor_group_before_disposal` has the same weak spot. It stays as it is, because you asked for only this test. To include it, choose B and say so.

**Recommended:** A, approve. In a scratch copy the new test failed without the fix, and all 50 tests of the file passed with it on Linux.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `3159a395`.

Why it matters: implementation starts automatically once you approve. Approval
doesn't authorize a merge. There are no agent decisions to confirm.

After the fix is pushed, one step needs you: the agent can't start workflows, so
please start **Actions → Windows validation → Run workflow** for the branch
`copilot/fix-windows-validation-failure`. The step "Check source and tooling
regressions" gives the proof. The whole run may still be cancelled later: the
runs of 26 and 28 December reached the 55-minute limit in a later step. That is a
separate problem, which this pull request doesn't solve.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q1: A` on the pull request. |
| B | Request changes: comment `@copilot Q1: B` and describe them, for example `also the nested editor test`. |

**Answer:** [A, approved](https://github.com/PerfectThymeTech/allegro/pull/541#issuecomment-8179607314)
by @marvinbuss on 2026-12-29, with one addition: the nested editor test uses the
same check. The design at `95d42cfe` contains it, without a new question, as he
asked. He starts the Windows run himself after T002.
