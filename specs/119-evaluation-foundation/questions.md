---
feature: 119-evaluation-foundation
gate: analyze
round: 4
status: answered
---

# Open questions: implementation approval

Answer with one pull request comment that starts with `@copilot`, for example
`@copilot Q9: A`, or in a live session. Only @marvinbuss's own answer counts, because it
defers an independent review. It replaces Q7, which was approved for `65bed3d5` and is superseded.

## Q9: Implementation approval

**Question:** Do you approve the corrected spec, plan and tasks at `73c05ebc` for implementation, and defer the independent privacy review of the editor's name and ID to #273? Approving also confirms these decisions that Copilot made under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685): Q1: three judge types, one that asks a model and two that follow a rule (#131 needs them); Q2: a change stays when its audit record can't be written, is marked as pending, and the record is written before the next change (as publishing does today); Q3: a caller needs judges that exist and aren't archived (otherwise conversations have no score); Q4: archived items can't be restored (no page asks for it); Q5: a test covers the new storage failure metric (new behavior needs a test); Q6: the documentation gets a small diagram (constitution III); Q8: the spec now says that personal data is stored, versions keep the author's name (#130 shows it), and the audit expiry is left to #273 (one Terraform value); Q10: undoing it also restores the earlier reviewed fingerprint (the setting changes it).

Why it matters: the first plan wrongly said that no personal data is stored. Every version keeps the name and ID of the editor, also after they have left, and the app can't remove them. Until the review is done under #273, nobody may switch this on, grant access to the evaluation containers or store data there. Implementation starts automatically once you approve.

**Recommended:** Option A: it stays off in every environment, stores nothing there and can be undone. The privacy review must be done before it is switched on.

| Option | Description |
| --- | --- |
| A | Approve the corrected plan and defer the privacy review to #273 |
| B | Privacy review first: implementation waits for an independent reviewer |
| C | Request changes (describe them, or name a decision to overturn) |

**Answer:** Option A, by @marvinbuss personally in the Copilot app on 2026-12-25. Copilot posted the
[record](https://github.com/PerfectThymeTech/allegro/pull/335#issuecomment-8078356339).
