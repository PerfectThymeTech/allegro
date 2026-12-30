---
feature: 621-signin-secret-expiry
gate: analyze
round: 2
status: answered
---

# Open questions: approval to implement

Answer on the pull request with one comment:

`@copilot approve`

To change something instead, write for example `@copilot Q4: B, <what to change>`.

## Q4: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? The existing check of the secrets also reads the end date from Entra and fails with 14 days or fewer left. With several secrets, the one that ends last counts. It also fails when it can't read a date. The runbook names the check and the reminder, and says that a renewal is finished only after the deployment. There are two tasks instead of one, because the SDD gate requires a failing test and its fix as separate tasks for a repair; both are pushed together. Approving also confirms these agent decisions: visual: nothing visible changes in the console, and no diagram is needed; Q3: the test also covers a secret without an end date next to one with a date (the plan promises this result, and no case tested it); Q5: the second task also runs the documentation check of CI (it changes the runbook, and its checks left that one out).

Why it matters: implementation starts automatically once you approve.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

Design to approve, at commit `81bbf48`:
[spec](https://github.com/PerfectThymeTech/allegro/blob/81bbf48e141600557eb18942523dc809e5a6d0eb/specs/621-signin-secret-expiry/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/81bbf48e141600557eb18942523dc809e5a6d0eb/specs/621-signin-secret-expiry/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/81bbf48e141600557eb18942523dc809e5a6d0eb/specs/621-signin-secret-expiry/tasks.md).
The answered questions Q1 and Q2 are in the [earlier list](https://github.com/PerfectThymeTech/allegro/blob/9c759de15ded493f1477eaaebe452ca3253972d1/specs/621-signin-secret-expiry/questions.md).

**Answer:** A, approved by @marvinbuss on 2026-12-30, with the agent decisions Q3 and Q5 and the two tasks ([comment](https://github.com/PerfectThymeTech/allegro/pull/635#issuecomment-8225732037)).
