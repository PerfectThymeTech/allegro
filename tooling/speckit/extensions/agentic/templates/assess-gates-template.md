---
kind: assess
assessment: [FEATURE]
issue: none
awaiting: agent
intake: pending
research: pending
define: pending
shape: pending
decide: pending
verdict: pending
clarify_rounds: 0
approval: pending
approved_by:
updated:
---

# Assessment ledger: [FEATURE]

This file records the idea assessment for one issue. `/speckit-agentic-assess`
updates the front matter with
`.specify/extensions/agentic/scripts/python/gates.py`. The `SDD gates` check
reads it before merge, and the `Assessment outcome` workflow reads it after
merge. Set `approval: approved` only after a person explicitly accepts the
verdict. *Who decided* in `REVIEW.md` says what counts as that acceptance.

| Key | Meaning |
| --- | --- |
| `intake` … `decide` | Spec Kit `assess` stages: `pending`, `done`, or (`research`, `shape` only) `skipped` |
| `verdict` | The decision in `decision.md`: `go`, `needs-clarification`, `kill`, or `pending` |
| `clarify_rounds` | Rounds of human answers integrated into the artifacts |
| `approval` | A person accepted the verdict. On merge: `go` creates a linked SDD feature issue, `kill` closes the idea as not planned, and an approved `needs-clarification` parks it |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |

## History

