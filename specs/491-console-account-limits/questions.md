---
feature: 491-console-account-limits
gate: analyze
round: 3
status: open
---

# Approval of the changed plan

The plan now names the read access to `evaluation-records`. A plan change that touches access needs a new approval, and
the comment that decided the access doesn't give it in words. Answer in one pull request comment, for example
`@copilot Q7: A`. The first approval, Q6, is in
[`235ce6d`](https://github.com/PerfectThymeTech/allegro/blob/235ce6da04cc1b976144756909b579eb808705e6/specs/491-console-account-limits/questions.md).

## Q7: Implementation approval

**Question:** Do you approve the plan at `f3d411f`, with the spec and tasks unchanged, still rated as Standard under principle X? New in the plan: the person who deletes also gets read access to `evaluation-records`, only for the query for open runs and with an end date; the deletion waits until runs are scored too; and a list of ID and `_etag` of all other documents replaces their number. The agent decisions confirmed with Q6 stay.

Why it matters:

- **The access is wider than its use.** The role covers all of `evaluation-records`, so the person could also read
  conversations, results and runs on other people's drafts. Only the approval, the name and the end date limit that.
- **Q6 kept Standard because the change gives nobody new access or data.** Merging still grants nothing, but the
  runbook now asks for this access. Principle X puts changed permissions and sensitive data under Enhanced, with a
  review of the design by the domain owner before the approval. An open review thread asks for that review.
- **No code changes with this answer.** After it, only the last comparison and its record are left.

**Recommended:** Option A: the access is decided, merging grants nothing, and each use needs its own approval.

| Option | Description |
| --- | --- |
| A | Approve the plan as Standard |
| B | Treat it as Enhanced: a domain owner reviews the access first, then the approval |
| C | Request changes: describe them |
