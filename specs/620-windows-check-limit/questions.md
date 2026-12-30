---
feature: 620-windows-check-limit
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q3: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `4f926082`, so that Copilot may change the two workflows, their tests and the guides? Approving also confirms the one agent decision: a sentence in `CHANGELOG.md` that says the full suite runs on Windows every night is corrected too (Q2).

**Recommended:** A, approve. The analysis has nothing open, and on Linux the console tests pass without the steps that are removed.

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/4f926082c9dd67e4bafc1c65c09ab028b97e1311/specs/620-windows-check-limit/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/4f926082c9dd67e4bafc1c65c09ab028b97e1311/specs/620-windows-check-limit/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/4f926082c9dd67e4bafc1c65c09ab028b97e1311/specs/620-windows-check-limit/tasks.md) at `4f926082`.

Why it matters: after the approval, Copilot changes the tests first, then the two
workflows and the guides. Three things to know first:

- **You start one Windows run.** After the last change is pushed, open **Actions →
  Windows validation → Run workflow** and choose
  `copilot/fix-windows-nightly-check-timeout`. Copilot can't start it, and the issue
  is done only when it is green. How long the console tests take on Windows without a
  browser is known only then.
- **A failure of last night is no longer seen.** On 30 December, one runtime test
  failed on Windows:
  `test_a_write_under_way_may_use_all_the_time_after_the_call[True]` in
  [this run](https://github.com/PerfectThymeTech/allegro/actions/runs/52719328995).
  The shorter check leaves the runtime tests out, as the issue decided. If the failure
  matters to you, open an issue for it.
- **`Harness checks` and `Dependency review` don't run again on *ready* either**,
  because they belong to the same workflow. Their last results stay on the commit.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q3: A` on the pull request. |
| B | Request changes: comment `@copilot Q3: B` and describe them, or name the agent decision to overturn. |

The first round, C620-1 with Q1, is answered: see
[its question and answer](https://github.com/PerfectThymeTech/allegro/blob/4f926082c9dd67e4bafc1c65c09ab028b97e1311/specs/620-windows-check-limit/questions.md).

**Answer:** A, approved at `4f926082` with the agent decision Q2, by @marvinbuss on
2026-12-30 ([comment](https://github.com/PerfectThymeTech/allegro/pull/629#issuecomment-8219521941)).
Copilot does T001 to T004 and stops. The maintainer starts the Windows run for T005, and
converge comes together with T005.
