---
feature: 385-unsaved-change-question
gate: analyze
round: 2
status: open
---

# Implementation approval

## Q5: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `6031ffe9`, so that Copilot may write the test and the fix? One mark in the browser covers all four pages, and none is left out. Approving also confirms these agent decisions: nothing visible changes (visual decision), and a change that the server refused but the field still shows counts as unsaved, because leaving would lose it (Q4).

**Recommended:** A, approve. The analysis found nothing open, and in a trial of this design all four pages asked before a reload.

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/6031ffe9c9a50c0ec8ff591754a6476e86b6c685/specs/385-unsaved-change-question/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/6031ffe9c9a50c0ec8ff591754a6476e86b6c685/specs/385-unsaved-change-question/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/6031ffe9c9a50c0ec8ff591754a6476e86b6c685/specs/385-unsaved-change-question/tasks.md) at `6031ffe9`.

Why it matters: after the approval, Copilot commits the failing test first, then
the fix with its documentation, and then checks the four pages. No server
change, setting, dependency or text is planned. Three things to know first:

- **What was tried:** the trial was discarded and isn't on this branch. With it,
  the browser tests of Judges and Simulated callers passed. The browser tests of
  Agent Studio and today's page haven't run with it yet; T003 runs them.
- **The regression test covers today's page and Judges only**, as the answers
  ask. Simulated callers and Agent Studio are tried by hand in T003.
- **After a reload question, "stay" keeps asking until the next change.** The
  browser has closed the connection by then, and it opens again with the next
  change. Until then the page can't know that the last one is saved.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q5: A` on the pull request. |
| B | Request changes: comment `@copilot Q5: B` and describe them, or name the agent decision to overturn. |

The first round, C385-1 with Q1 to Q3, is answered: see
[its questions and answers](https://github.com/PerfectThymeTech/allegro/blob/6031ffe9c9a50c0ec8ff591754a6476e86b6c685/specs/385-unsaved-change-question/questions.md).
