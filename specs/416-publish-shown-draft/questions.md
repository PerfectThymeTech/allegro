---
feature: 416-publish-shown-draft
gate: analyze
round: 1
status: open
---

# Implementation approval

## Q3: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `000880ad` for implementation? The card then checks and publishes only the draft that the page shows, and a refused **Update draft** names the item that was refused. Approving also confirms these agent decisions: the message for a changed draft uses the place where the card already explains a refused action (visual); Q1: an unknown request field stays refused with 403; Q2: the page tests also cover a draft that is replaced between the check and **Publish**.

**Recommended:** A, approve. It follows the issue's technical direction, reuses the existing version check and adds no page, setting, endpoint or stored field.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `000880ad`.

Why it matters: implementation starts once you approve. Three results to know first:

- **Draft gone:** if A was discarded and B created in another tab, the page says
  "This draft was discarded." and offers **Show live revision**. B is in the list but
  isn't opened by itself, as spec 154 already says. The note for A isn't kept for B.
- **Draft changed:** the page loads the same draft again, checks it and says "Your
  draft changed, or this page was open for too long. It was loaded again." The note
  stays.
- **More general sentences:** after a refused update, a sentence about two agents with
  the same name, or about a tool, no longer names them, as for a refused load.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q3: A` on the pull request. |
| B | Request changes: comment `@copilot Q3: B` and describe them, or name the agent decision to overturn. |

**Answer:**
