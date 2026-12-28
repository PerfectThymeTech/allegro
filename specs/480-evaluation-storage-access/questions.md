---
feature: 480-evaluation-storage-access
gate: analyze
round: 2
status: answered
---

# Implementation approval

The analysis took three passes, and the last one found nothing left to fix. Answer in one pull request
comment, for example `@copilot Q3: A`. The answered first round is in
[`b9d7db1`](https://github.com/PerfectThymeTech/allegro/blob/b9d7db1554d0bf08ce5209b424593447416edbe7/specs/480-evaluation-storage-access/questions.md).

## Q3: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `a137a63` for implementation, including one change that the issue doesn't name: the delivery check may let a plan delete the console's four evaluation grants? Today the pipeline refuses every such deletion, so the pages could be switched on but not off again. Approving also confirms: the security and the privacy review stay deferred to #273 and are due before the value is first set (Q1); the agent decision (visual) to show the console's access as a dashed part of the existing architecture diagram; and the fix of D1, the only finding rated CRITICAL: the plan now has the threat and cost analysis that the constitution asks for (text only, same design).

Why it matters:

- **The delivery check protects against deletions, and this loosens it.** The exception names four full
  addresses. Replacing one of them, deleting anything else, or removing the evaluation storage in the same plan
  stays refused. Deleting these grants removes no data.
- **Merging changes nothing in `int`.** To test the pages there, you still need both reviews in #273, a console
  image with this change, a recent runtime image, and the separate change with the value and the new fingerprint.
- **Older console images can't start runs** once a run has been started with the new one. Going back to one
  is safe only with the pages switched off.
- **The app has no limit for the cost of a month.** It limits a run to 200 conversations and three at once. The
  change that sets the value has to name a cost ceiling.

**Recommended:** Option A: it's three tasks, everything stays off, and without the exception the criterion for switching off can't be met through the pipeline.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, with the exception in the delivery check |
| B | Request changes: describe them, or name a decision to overturn |
| C | Leave the exception out: I change the spec and plan first, and switching off through the pipeline stays refused |

**Answer:** A, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/482#issuecomment-8146189245). Decided by Copilot under
the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of
marvinbuss, and not a personal decision of his. It doesn't cover merging or setting the value anywhere.
