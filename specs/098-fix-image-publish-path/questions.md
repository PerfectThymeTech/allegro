---
feature: 098-fix-image-publish-path
gate: analyze
round: 4
status: open
---

# Open questions: analyze round 4

The revised artifacts need human decisions before another analyze pass. Reply on the pull request with one
comment starting with `@copilot`, for example `@copilot Q1: A, Q2: A, Q3: A, Q4: A`.

## Q1: Rejected alternatives in the plan

**Question:** How should the plan record rejected alternatives and their reasons? (C1, CRITICAL)

Why it matters: Constitution Principle XVI requires each rejected alternative and its reason in `plan.md`;
the current plan links to `research.md` but does not record them itself.

**Recommended:** Option A: Summarize each relevant rejected alternative and its reason in the plan, retaining
the research link for detail.

| Option | Description |
| --- | --- |
| A | Add the alternatives and reasons to `plan.md`. |
| B | Provide another constitution-compliant plan change. |

## Q2: Task and old-path exception disagree

**Question:** How should T007's instruction to name the full old image path in `docs/containers.md` be
reconciled with SC-003? (I1, HIGH)

Why it matters: SC-003 excludes that document from the old-path exceptions, and the current documentation
correctly describes the former owner without giving the full path.

**Recommended:** Option A: Revise T007 to describe the move from the former owner's account without requiring
the full old path.

| Option | Description |
| --- | --- |
| A | Align T007 with SC-003 and the existing documentation. |
| B | Propose another resolution. |

## Q3: Non-atomic tag creation

**Question:** How should the copy's no-overwrite contract account for a concurrent writer between the final
lookup and tag creation? (I2, HIGH)

Why it matters: GHCR has no atomic create-if-absent operation; the script rechecks before writing, but that
does not eliminate the race. The runbook already tells the maintainer to stop other publishers.

**Recommended:** Option A: Make exclusive control of both pinned destination tags an explicit prerequisite in
the spec and plan, and retain the documented quiescence and recheck; stop the copy if exclusivity cannot be
ensured.

| Option | Description |
| --- | --- |
| A | Specify and document exclusive control as a required precondition for the copy. |
| B | Specify another enforceable no-overwrite mechanism and its design. |

## Q4: Copy task field citations

**Question:** How should the script task cite the digest and visibility fields it implements? (C2, HIGH)

Why it matters: T013 implements digest comparison and anonymous visibility checks but does not explicitly cite
`data-model.md`'s `Published image.digest` and `Published image.visibility` fields.

**Recommended:** Option A: Add both exact field citations to T013.

| Option | Description |
| --- | --- |
| A | Cite both fields explicitly in T013. |
| B | Propose another implementing-task mapping. |
