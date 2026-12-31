---
feature: 652-draft-publish-author
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q5: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `74bac21e` for implementation? Approving also confirms these agent decisions: the security document also says that testers see the name in the notification, that an operator with a grant on the database can read it, and that later revisions repeat it for unchanged agents (Q2); the test that looks for the name where it doesn't belong also covers a changed agent, debug logs and a lost answer of the store (Q3); two code comments and two places in the security document are made exact (Q4).

**Recommended:** A, approve. Two arguments pass the name to the function that a publish without a draft already uses. No field, permission or setting is new.

Read the [spec](https://github.com/PerfectThymeTech/allegro/blob/74bac21eb833df599182f0f8be538f01438e3f00/specs/652-draft-publish-author/spec.md),
[plan](https://github.com/PerfectThymeTech/allegro/blob/74bac21eb833df599182f0f8be538f01438e3f00/specs/652-draft-publish-author/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/74bac21eb833df599182f0f8be538f01438e3f00/specs/652-draft-publish-author/tasks.md) at `74bac21e`.

Why it matters: implementation starts as soon as you approve. From the next deployment
to `int` on, every revision published from a draft keeps its publisher's name for good.

What is built:

1. A failing test that shows the missing name.
2. The fix in two files of the console, with tests for an approver who isn't the publisher, unchanged
   agents, earlier revisions and a sign-in without a name.
3. The three points you asked for in `docs/security.md`, and one sentence each in the configuration
   guide and the platform runbook.

Good to know:

- **"Only editors can read the name" is true for a revision in the console, but testers see it elsewhere.**
  The notification about a published revision shows "Published by" with the name to
  editors and testers for 30 days. It does so today, with and without a draft. The document will say
  this, and nothing about it changes. If testers shouldn't see the name, that needs its own issue.
- **An independent review agent checked the privacy effect.** It found the design safe to
  implement and three minor gaps, which are Q2 to Q4. It didn't check the real role assignments and backup
  settings in `int`. The privacy review by another person stays due before anybody else gets access.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q5: A` on the pull request. |
| B | Request changes: comment `@copilot Q5: B` and describe them, or name the agent decision to overturn. |

**Answer:** A, approved by marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/653#issuecomment-8238477506).

Earlier round: Q1 was answered in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/653#issuecomment-8238151269).
The published question is in
[this version](https://github.com/PerfectThymeTech/allegro/blob/74bac21eb833df599182f0f8be538f01438e3f00/specs/652-draft-publish-author/questions.md).
