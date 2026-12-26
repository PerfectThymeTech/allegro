---
feature: 144-datasets-coverage
gate: analyze
round: 5
status: answered
---

# Implementation approval: #144

Analyze pass 4 found nothing at design revision `4059af1`, also in an independent review.
Answer with one pull request comment: `@copilot approve`, or `@copilot` and the changes
you want.

## Q16: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Q6: suggest up to 50 scenarios that contain the typed text (typing reaches every one and the list stays short); Q7: save the scenario as typed while the existing ones can't be read (adding a case keeps working, and the card still counts both spellings as one); Q8: name the existing tests that prove the page stays off instead of writing new ones (they already cover it); Q9: select the latest versions by document ID (Cosmos can use its index for it); Q10: cover slow and failed reads with unit tests only (one browser test is enough); Q11: keep using the known scenario names while the card reloads (otherwise a second spelling could be saved right after a change); Q12: show no card when the list of datasets fails to load (the page's own message is enough); Q13: remove surrounding spaces before looking up the known spelling (a stray space would bring back a second spelling); Q14: test which spelling is shown, also for a tie (the first one found would pass otherwise); Q15: check the wide layout in the same browser test (it proves the answer to Q1).

Why it matters: implementation starts automatically once you approve.

**Read cost:** with the maximum of 100 datasets, the card adds one query to the one the
page makes today. It runs in the background with a limit of 2 seconds. Its cost in request
units isn't measured. With 100 versions of 1 MB each it may reach the limit; the card then
shows an error with **Retry**, and the table keeps working.

Review the [design at 4059af1](https://github.com/PerfectThymeTech/allegro/tree/4059af19366540768ee0977eb0e0c51ef29fd29b/specs/144-datasets-coverage).
Earlier answers and all agent decisions are in the [ledger](gates.md#history).

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**Answer:** A, for the design at `4059af1`, in
[this reply](https://github.com/PerfectThymeTech/allegro/pull/412#issuecomment-8106197687). Decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
posted from the account of @marvinbuss as principle XI allows since version 8.1.0, and not a
personal decision of his. It includes agent decisions Q6 to Q15. It covers neither merging nor
switching evaluation storage or v2 on.
