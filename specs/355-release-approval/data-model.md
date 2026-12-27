# Data — #355

Integrity: Request and decision are part of the stored draft and are written only if the draft is unchanged. The same batch writes the audit work. A decision, a save and a publish of one draft therefore exclude each other, and the first one counts.

Transition: Nothing is migrated. A draft without the new part has never been sent for review. Drafts exist only in the disposable host, so no older console meets the new part. Absent settings keep today's reviewed fingerprint.

## `StoredDraft.approval` (optional)

| Field | Rule |
| --- | --- |
| `state` | `requested`, `approved`, `rejected` or `ended` |
| `request` | Operation ID of the request. A new request replaces the whole part |
| `requestedAt` | Time of the request |
| `content` | SHA-256 over the draft's ID, base revision, base version and graph |
| `decidedBy`, `decidedAt` | Approver's display name and time; only after a decision |
| `reason` | Only if rejected and given: 1–500 characters, checked for secrets |
| `ended` | Only if `ended`: whether a request or an approval ended, and whether an edit or **Update draft** ended it |

The part is deleted with the draft. Writing it doesn't extend the draft's lifetime.

## States

| From | Event | To |
| --- | --- | --- |
| none, `rejected`, `ended` | Owner requests a review | `requested` |
| `requested` | Approver decides | `approved` or `rejected` |
| `requested`, `approved` | Content or base changes | `ended` |
| `rejected`, `ended` | Content or base changes | unchanged |
| any | Draft published, discarded or expired | deleted |

A save that changes nothing ends nothing. A request is possible if the draft has
changes and no validation errors and its base is live.

## Audit records

Draft records gain the actions `draft.request`, `draft.approve`, `draft.reject` and
`draft.approval_ended`, and the draft's ID. The person is the one who acted; for an
ended request or approval that is the owner who changed the draft. A repeated change
writes that record once. The publish record names the draft if it came from one.
Fields that don't apply are left out, so other records stay as they are. No record
holds the reason, a name or content.

## Notification events

| Type | Audience | Address |
| --- | --- | --- |
| `review-requested` | `approver` | `exceptFor` the owner |
| `draft-approved`, `draft-rejected` | `editor` | `onlyFor` the owner |

New events have the draft's ID instead of `revision`, and the acting person's name.
`exceptFor` and `onlyFor` hold an account ID, as the reading records do, and never
leave the server. The role `approver` counts only together with `editor`. Events are
kept for 30 days. `revision-published` events don't change.
