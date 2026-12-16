---
feature: 227-package-origin-guard
gate: clarify
round: 2
status: open
---

# Open questions: clarify round 2

[Round 1 (Q1–Q3)](https://github.com/PerfectThymeTech/allegro/pull/235#issuecomment-7777615611)
is [recorded in the spec](spec.md#clarifications). These questions do not
reopen those decisions or request implementation approval.

Reply on [PR #235](https://github.com/PerfectThymeTech/allegro/pull/235)
with `@copilot Q4: A, Q5: A` to accept both recommendations, or substitute
your choices. You can also answer in a live session.

## Q4: Reading the publication checks diagram

**Question:** How should the documentation diagram show where private downloads stop and which checks protect each step from staging to pull request review? (FR-013)

Why it matters: Contributors need to see at a glance why a clean working copy or final tree cannot prove that every commit is clean.

**Recommended:** Option A: Show the publication steps left to right, with private downloads ending in a separate disposable workspace. This makes both the isolation boundary and each blocking check visible together.

| Option | Description |
| --- | --- |
| A | One flow: staged content → commit hook → outgoing commits → push hook → PR history and candidate checks. Show isolated generation alongside it, with no write back to the tracked lock. |
| B | Two stacked views: private downloads and disposable generation above, then a timeline below showing where each check blocks a commit, push or merge. |

## Q5: History outside the pull request

**Question:** Should a private origin found only on an unrelated branch block an otherwise clean pull request? (FR-010)

Why it matters: The existing guard scans every branch and tag present in a checkout, so fetching other branches can make one incident block unrelated work.

**Recommended:** Option A: Check the full history of the base, PR head and merge candidate without fetching unrelated branches into that checkout. Keep the existing all-ref guard intact and attribute failures to the history that contains them.

| Option | Description |
| --- | --- |
| A | No. Run the unchanged all-ref guard on a full-depth candidate checkout. A repository-wide scan still fails wherever it sees the unrelated origin. |
| B | Yes. Fetch all branches and tags for the required check and block every PR until the unrelated history is clean. |

Both options fail drafts and ready PRs for any contaminated PR commit,
including an introduction followed by a revert. Neither permits missing
ancestry to count as a pass.
