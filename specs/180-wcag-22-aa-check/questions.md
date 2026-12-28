---
feature: 180-wcag-22-aa-check
gate: analyze
round: 4
status: answered
---

# Implementation approval

The five answers of clarify round 1 are in the [spec](spec.md#clarifications), and the
full list is [kept here](https://github.com/PerfectThymeTech/allegro/blob/07fc2904a509e419bd5fc7b9d461e9a268055bc3/specs/180-wcag-22-aa-check/questions.md).

## Q10: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `8c160b1` for implementation? Approving also confirms these choices of the agent. Visual: the look stays, and the row of **Move** buttons sits below the name and labels and above the tabs. Existing flaw: a dragged card jumps back when the next item is selected; the same change corrects it, also on the legacy canvas. Check: it measures only the compact density, which has the smallest controls. Theme button: an existing test already proves the new name and the focus, so no test is added. Q6: a list of everything that can be dragged is in the decisions. Q7: the test of dragged cards is proven with a flaw put in on purpose. Q8: the tasks run only the test files of the changed parts, and CI runs all. Q9: the plan names what the trial didn't open.

**Recommended:** A, approve. Three tasks, no new dependency, setting, route or stored field.

Review the [plan](https://github.com/PerfectThymeTech/allegro/blob/8c160b1735783c0a25a63fc71fb9ab05f0f647b3/specs/180-wcag-22-aa-check/plan.md), [tasks](https://github.com/PerfectThymeTech/allegro/blob/8c160b1735783c0a25a63fc71fb9ab05f0f647b3/specs/180-wcag-22-aa-check/tasks.md) and [spec](https://github.com/PerfectThymeTech/allegro/blob/8c160b1735783c0a25a63fc71fb9ab05f0f647b3/specs/180-wcag-22-aa-check/spec.md) at `8c160b1`,
or only the [decisions](https://github.com/PerfectThymeTech/allegro/blob/8c160b1735783c0a25a63fc71fb9ab05f0f647b3/specs/180-wcag-22-aa-check/research.md).

Why it matters: implementation starts once you approve. The trial found one flaw on the pages: at 320 px
the session warning completely covers a focused link. The trial didn't open the shared menus,
so the check can still find something there.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q10: A` on the pull request. |
| B | Request changes: comment `@copilot Q10: B` and describe them, or name a choice to overturn. |

**Answer:** A, on 2026-12-28 in [comment 8163544542](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8163544542), from the account of marvinbuss.
