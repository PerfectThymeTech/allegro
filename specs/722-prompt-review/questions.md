---
feature: 722-prompt-review
gate: implement
round: 1
status: answered
---

# The line limit: one decision

T001 and T002 are done and pushed: the server part of the review works. Before the page (T003) I stop,
because everything you approved doesn't fit into 600 new lines of product code.

My estimates in the plan were too low. T001 and T002 are counted. For T003 and T004 I wrote a draft of
the page to count it; it isn't tested and isn't in this pull request.

| Part | Plan | Now |
| --- | ---: | ---: |
| T001, runtime | 129 | 160, counted |
| T002, service | 108 | 175, counted |
| T003 and T004, page | 252 | about 430, from the draft |
| T005, command for the fixed set | 65 | about 100, like the command it follows |
| **Total** | **554** | **about 865** |

The function hasn't grown. Most of the difference is on the page: following applied texts for **Undo**, and
the states, the focus and the announcements of the cards.

## Q19: Line limit

**Question:** May the feature have up to 900 new lines of product code, so that everything you approved is built?

Why it matters: 600 lines aren't enough even if the command, **Apply all** and the exact **Undo** are all left out.
That would still be about 710.

| Option | Description |
| --- | --- |
| A | Up to 900 lines. Everything is built as approved |
| B | Up to 800 lines, without the command for the fixed set. The prompts of the set stay, and the command gets its own issue. Until it exists, nobody can measure the quality of the reviews, which the issue asks for before a release beyond `int` |
| C | Up to 750 lines: like B, also without **Apply all**, and **Undo** works only until the next change of the field. The issue asks for **Apply all** |

**Recommended:** Option A: the lines are needed for what the issue asks for, and B and C only move that work to later.

After A, I go on with T003 right away. B and C change the spec, so I update the design, check it again and ask you for a
new approval first. In all cases I stop and ask again above the new limit.

**Answer** by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8304259814):
at most 750 new lines. **Apply all** stays. **Undo** follows no place any more, and there is no command for the fixed
set; a maintainer checks its prompts by hand. The comment approves both changes of the design.

Your approval of the design (Q18) is recorded in
[the gate ledger](https://github.com/PerfectThymeTech/allegro/blob/6c8c8110/specs/722-prompt-review/gates.md).
