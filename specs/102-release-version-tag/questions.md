---
feature: 102-release-version-tag
gate: analyze
round: 2
status: answered
---

# Implementation approval

Add one comment to the pull request:

- `@copilot approve` to approve, or
- `@copilot Q9: B, <what to change>` to request changes.

This is about the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) after analyze pass 2, which
found nothing. The answers to the first round are in the [spec](spec.md#session-2026-12-30) and the
[ledger](gates.md).

## Q9: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Q4: a run that a person starts by hand on a release tag is a release (as today); Q5: if the registry gives an unclear answer to the job of only one image, the other image can still get the version, and running the release again adds the missing one (a shared check would need one more job); Q6: a third run for the same commit replaces the one that still waits, and a person runs that one again (keeping all waiting runs needs an exception in the actionlint configuration, which is outside the limits of the issue); Q7: the script task also runs the tests of the int copy script (it uses the changed function); Q8: the bring-up guide no longer advises to run the first publication again (that run fails because its tags exist).

Why it matters: implementation starts automatically once you approve.

**Recommended:** Option A. The change has four tasks and adds no workflow, action or permission. Nothing changes for int.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |
