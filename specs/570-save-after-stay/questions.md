---
feature: 570-save-after-stay
gate: clarify
round: 1
status: answered
presentation_id: C570-1
---

# Open questions: clarify round 1

**Presentation ID: C570-1.** Answer in one pull request comment, for example
`@copilot C570-1 Q1: A, Q2: A`. `Q1: recommended` accepts a recommendation. A
short answer of up to five words is possible too. Omitted questions stay open.

In short: the timeout of the merge queue run didn't come back in 171 tries.
The tries did show a real fault after "stay" that failed the same test one step
later. The [spec](spec.md#what-was-observed) has the counts.

## Ready

## Q1: What this pull request does

**Question:** Should this pull request repair the fault that was found, although the timeout from the merge queue run was not reproduced? (FR-001 to FR-005)

Why it matters: the issue says to stop if the failure can't be reproduced. The
fault that was found is real and can cost a user the page, but nothing proves
that it caused that timeout. After the repair, the timeout could come back.

**Recommended:** Option A: the fault is certain and small to repair, and it breaks the same test. If the timeout returns, a new issue can start from the counts here.

| Option | Description |
| --- | --- |
| A | Repair the fault and close #570. The pull request says that the timeout itself was not explained. |
| B | Change nothing. Keep only the findings and close this pull request. |
| Short | Provide a different short answer (up to 5 words) |

Depends on: none. Covers: FR-001, FR-002, FR-003, FR-004, FR-005.
Scope, premises and consequences: Judges and Simulated callers only. B leaves the
second question and the error page as they are.

**Answer:** A, repair it and close #570, and say in the pull request that the timeout wasn't reproduced and isn't explained. By @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/571#issuecomment-8199626216).

## Q2: What the test says when it fails

**Question:** Should the existing browser test also say which page it was on and what state the save button had, if saving fails again? (SC-002)

Why it matters: the log of the merge queue run showed neither, so the cause
couldn't be read from it. No time limit changes, and the test gets no extra tries.

**Recommended:** Option A: it's a few lines in one test, and the next failure would explain itself.

| Option | Description |
| --- | --- |
| A | Yes, name the page and the button's state in the failure. |
| B | No, leave the existing test as it is and only add the new one. |
| Short | Provide a different short answer (up to 5 words) |

Depends on: none (with Q1: B it no longer applies). Covers: SC-002.
Scope, premises and consequences: this one test only, no product code.

**Answer:** A, name the page and the state of the button. No time limit changes and no extra tries. By @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/571#issuecomment-8199626216).
