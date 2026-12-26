# Decisions — #154

Baseline: `49f19de2`; [answers and agent decisions](spec.md#clarifications).

| Decision | Evidence and trade-off |
| --- | --- |
| Loading is a new action on `PUT /draft/v1`. | [The draft service](../../code/management/management_app/services/drafts.py) already checks version, live revision and validation, then writes draft and receipt in one batch. A separate endpoint would repeat this. |
| The caller states `replace`, and it must match whether a draft exists. | Otherwise a draft saved in another tab after the dialog opened would be replaced without a question. |
| A revision equal to live is refused. | Saving a draft without differences deletes it, so loading the live content would silently delete the editor's draft. |
| A loaded draft starts from the current live revision. | The changes then read as "what publishing would change", and today's publish check applies unchanged. |
| Read other drafts through a separate reader. | `load()` also deletes an expired draft. A read of a colleague's draft must never write. |
| Give a draft a random ID. | The row needs an identifier. The stored owner value is derived from the account, so it must not reach the browser. |
| Mark the command that ended a draft. | It tells "published" from "discarded" after the draft is gone, without a new store. Once that record expires, the card says that the draft is no longer available. |
| Show one row per changed item. | #129 discards whole items. #138's comparison gives one row per field, so its rows for one item are joined, with each field named above its lines. |
| Compare only the draft's own changes with live now (Q6). | `reconcile` already separates own from published changes. Comparing the whole draft with live would show a colleague's publication as undone. |
| Scan the store with #129's existing limits. | The synthetic store is in memory and small. If a limit is hit, the drafts show a failure with **Retry**; revisions still work. A real query belongs to #298. |
| No polling (Q8). | 129 FR-006. Notices refresh on selection, after actions and with **Refresh**. |
