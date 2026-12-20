---
feature: 129-per-user-drafts
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1 after the #129 rewrite

The [original five questions](https://github.com/PerfectThymeTech/allegro/blob/fa040b679a5c51ffada08c89280f84e79a9a0ed4/specs/129-per-user-drafts/questions.md)
were superseded, not answered. No round has been completed. Answer only this batch.

Reply on [PR #290](https://github.com/PerfectThymeTech/allegro/pull/290) in one
comment starting with `@copilot`. Use a letter or `yes` for the recommendation
for each question. For example, `@copilot Q1: A, Q2: A, Q3: A` accepts all
three recommendations. These answers do not approve implementation or activation.

## Q1: Draft privacy and overlap warnings

**Question:** Should only the owning editor see draft content, and what should another editor see when their changes overlap? (FR-003, FR-007)

Why it matters: Editors need a warning without gaining access to a colleague's unpublished work.

**Recommended:** Option A - Keep content owner-only and flag the shared targets in each editor's own draft without identifying the other editor. This is enough to locate the overlap.

| Option | Description |
| --- | --- |
| A | Each owner sees which of their own targets overlap, not the other editor's identity or values. |
| B | Each owner sees only that an overlap exists, without specific targets or names. |
| C | Also name the other editor on the shared targets, subject to explicit identity-disclosure review. |

All choices keep the warning advisory and within the environment. No peer draft,
diff or audit access, new role or change to existing audit permissions is granted.

## Q2: Lifetime and role removal

**Question:** Within approved retention limits, how long should a saved draft remain recoverable if the editor stops working on it or loses the role? (FR-002)

Why it matters: Losing access should not silently destroy work or allow sensitive data to be kept indefinitely.

**Recommended:** Option A - Revoke access immediately on role loss. Keep the draft until publish, discard or the approved retention limit, whichever comes first, without deleting it just because the role changed.

| Option | Description |
| --- | --- |
| A | No additional inactivity expiry. The same owner can resume if access is restored while the draft is retained. |
| B | Apply a shorter inactivity limit as well. Specify the duration in your reply. |

Both choices immediately deny former editors access. Neither extends existing
retention or changes audit retention. An unconfirmed policy is not permission
to store drafts indefinitely.

## Q3: From draft status to review

**Question:** Should the top bar show the provisional revision and count beside Review and publish, leading to one small dialog for review and any required update? (FR-006–008)

Why it matters: Editors should see how much work is pending and whether they can publish, even on a narrow screen or with a keyboard.

**Recommended:** Option A - Follow the issue's layout: a status pill followed by Review and publish in the existing shell slots, both opening the same interim dialog. Show any update requirement before the publish action.

| Option | Description |
| --- | --- |
| A | Show “Draft R14 · 4 changes” then “Review and publish”; either opens review with the count, warnings, update path and publish action. |
| B | Keep the same order but make the pill a non-interactive status. Only “Review and publish” opens the dialog, giving one keyboard stop. |

In both flows hide empty controls, shorten the pill on narrow screens while
keeping the count and action accessible, and show a sidebar badge only when
Releases exists. The examples do not prescribe copy or pixel measurements.
