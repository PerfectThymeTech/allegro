---
feature: 632-stale-queue-runs
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q6: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `7c101d11` for implementation, also as the owner of the pipeline and its security? Approving also confirms these agent decisions: an old run counts as stopped when it holds no runner, so there is no `force-cancel` (Q4); the cleanup reads only the 100 newest queue runs, more than on the whole busy 30 December (Q5).

**Recommended:** A, approve. The new permission stays in one small job that runs no code of a pull request, and it stops a run only if every sign says that it is old.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/7c101d11158d8c6255ed03bd73bff8de4103a9e2/specs/632-stale-queue-runs/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/7c101d11158d8c6255ed03bd73bff8de4103a9e2/specs/632-stale-queue-runs/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/7c101d11158d8c6255ed03bd73bff8de4103a9e2/specs/632-stale-queue-runs/tasks.md) at `7c101d11`.

Why it matters: implementation starts as soon as you approve. One job gets the right to
cancel runs, and the constitution wants the owner of that area to review such a design first.

What is built:

1. `queue-cleanup.yml`, a new workflow that stops the older queue runs of the same pull request.
2. 180 instead of 60 minutes in the checked-in ruleset and in `docs/setup.md`.
3. Corrected texts in `docs/process.md`, `docs/testing.md` and `CHANGELOG.md`.

Good to know:

- **It can be tried for real only after the merge**, because GitHub starts such a workflow
  only from `main`. Before that, tests run the real script against a list of invented runs.
- **An independent review agent looked at the design.** It found a serious gap: a renamed workflow
  with a higher count could have made a present run look old. The plan now compares the ID of
  the workflow. It also found that empty fields were not handled safely; that is fixed too.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q6: A` on the pull request. |
| B | Request changes: comment `@copilot Q6: B` and describe them, or name the agent decision to overturn. |

Earlier round: Q1 to Q3 were answered in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/637#issuecomment-8228756481).
The published questions are in
[this version](https://github.com/PerfectThymeTech/allegro/blob/35e4c635/specs/632-stale-queue-runs/questions.md).
