---
feature: 146-in-app-notifications
gate: analyze
round: 1
status: answered
---

# Open question: approval

Reply in a pull request comment: `@copilot Q12: A` or `@copilot approve`.
To change something, answer `Q12: B` and describe it, or name the decision
to overturn. The clarify answers are in the [specification](https://github.com/PerfectThymeTech/allegro/blob/2d70017/specs/146-in-app-notifications/spec.md#clarifications).

The second scan of this [design](https://github.com/PerfectThymeTech/allegro/blob/2d70017/specs/146-in-app-notifications/plan.md) had no findings: every requirement
has a task, and 6 tasks in 3 phases are within the review limits. The first scan
had six, all fixed. One was a mistake in the specification: it said that links in
the console ask about unsaved work before they leave a page. They don't.

## Q12: Implementation approval

**Question:** Do you approve the spec, plan and tasks at commit 2d70017 for implementation? Approving also defers the independent security and privacy reviews to #297, where they must be finished before any environment turns this on (P146-C1 Q3; Constitution X). It also confirms these agent decisions: the bell follows Help and uses the existing popover, list row and icon tile; Q4: someone with both roles lands on Releases; Q5: a notification stays after its revision was replaced; Q6: opening a row with unsaved work does what the sidebar links do, without a question; Q7: a publish with an access token, or by someone without a display name, says "Published by a colleague"; Q8: "Mark all read" covers the rows on the screen, so one that arrives unseen stays new; Q9: Releases loads at most ten pages to find a linked revision, otherwise it says so and shows live; Q10: one Terraform value adds container, access and setting together; Q11: a notification that can't be stored isn't retried, so a store failure or a restart can lose one.

Why it matters: implementation starts automatically once you approve. Two effects to know: a page change updates the number only if the last read is a minute old, which narrows the issue's text as you asked. And backups can keep names for up to seven days (the default) after the 30 days.

**Recommended:** Option A: the design follows your answers, adds no dependency or service, and stays switched off everywhere until #297.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**Answer:** A, approved in [this comment](https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109926497),
decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from
@marvinbuss's account. It covers Q4 to Q11 and the deferral of the reviews to
#297, but not merging or switching anything on.
