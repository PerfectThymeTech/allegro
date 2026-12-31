---
feature: 680-stray-draft-line
gate: analyze
round: 2
status: answered
---

# Implementation approval

## Q3: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `f8ed6f9f`, so that Copilot may write the tests and the repair? Approving also confirms two agent decisions: in a window 320 pixels wide, the header itself stays higher with a draft, because the stray line doesn't cause that (Q2); and nothing new is shown in place of the two texts, because the header already shows the draft (visual decision).

**Recommended:** A, approve. The analysis found nothing open, and in a trial of the repair both texts were hidden in both themes and in wide and narrow windows, and still offered to a screen reader once.

Review the [spec](https://github.com/PerfectThymeTech/allegro/blob/f8ed6f9f907df4e1f55d7c69ff0372d57f3ce4a6/specs/680-stray-draft-line/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/f8ed6f9f907df4e1f55d7c69ff0372d57f3ce4a6/specs/680-stray-draft-line/plan.md) and [tasks](https://github.com/PerfectThymeTech/allegro/blob/f8ed6f9f907df4e1f55d7c69ff0372d57f3ce4a6/specs/680-stray-draft-line/tasks.md) at `f8ed6f9f`.

Why it matters: after the approval, Copilot commits the two failing browser tests first,
one for each text, then the repair with its documentation. Two things to know first:

- **One change more than the wrong name:** Dashboard and Test of the old console don't
  load the style that hides such texts. They get this one rule; without it, "Loading"
  would still show there.
- **The higher header at 320 pixels stays (Q2).** With a draft, the help button moves to
  a second row there, and the header grows by 20.5 pixels. If you want this changed too,
  it's better as its own issue.

The trial was discarded and isn't on this branch. Approval doesn't authorize a merge.

**Answer:** A, approved by @marvinbuss in
[one comment](https://github.com/PerfectThymeTech/allegro/pull/681#issuecomment-8256348022),
which also confirms Q2 and the visual decision.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q3: A` on the pull request. |
| B | Request changes: comment `@copilot Q3: B` and describe them, or name the agent decision to overturn. |

The first round, P680C1 with Q1, is answered: see
[its question and answer](https://github.com/PerfectThymeTech/allegro/blob/f8ed6f9f907df4e1f55d7c69ff0372d57f3ce4a6/specs/680-stray-draft-line/questions.md).
