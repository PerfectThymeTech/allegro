---
feature: 416-publish-shown-draft
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q6: Implementation approval

**Question:** Do you approve the corrected spec, plan and tasks at `21b9cfd` for implementation? They replace the version approved in Q3, which missed that the Overview also uses the check request and would have broken its draft summary. Now the check takes the draft's ID and version together, as Releases always sends them, or neither, as the Overview does; **Publish** always needs the ID. Approving also confirms these agent decisions: the message for a changed draft uses the place where the card already explains a refused action (visual); Q1: an unknown request field stays refused with 403; Q2: the page tests also cover a draft that is replaced between the check and **Publish**; Q4: the first failing test expects the answer that the code really gives today, 403 instead of 409; Q5: the spec's security fact is worded exactly, without changing its answer.

**Recommended:** A, approve. The result for editors on Releases is the one approved in Q3, the Overview stays as it is, and there is still no new page, setting, endpoint or stored field.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `21b9cfd`, or only the
[decision on the Overview](research.md#the-overview-keeps-its-request) and the
[contract](contracts/draft-check.md).

Why it matters: implementation starts once you approve. Changed since Q3:

- **Check request:** both fields were required for everyone. The Overview sends
  neither, so it would have shown that the draft can't be read. Only one of the two
  fields is refused with 422.
- **New requirement FR-006:** the Overview keeps showing the check of the editor's own
  draft. Its code and tests stay unedited, and its tests run with this change.
- **Rejected:** both fields required, and the Overview reads the draft first. That is one
  more request, and a false error whenever the draft changes in between.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q6: A` on the pull request. |
| B | Request changes: comment `@copilot Q6: B` and describe them, or name the agent decision to overturn. |

**Answer:** [A, approved](https://github.com/PerfectThymeTech/allegro/pull/452#issuecomment-8122614428)
on 2026-12-27 for the corrected spec, plan and tasks at `21b9cfd`, including the
visual decision and agent decisions Q1, Q2, Q4 and Q5. Copilot decided this under
@marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
and posted it from his account. It isn't a personal decision by him, and it
doesn't authorize a merge or switching drafts on.
