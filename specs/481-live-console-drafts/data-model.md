# Data Model: Drafts in the live console

No new container. All items are in `configuration`, partition `default`. All but the marker end through their
own `ttl`. Their fields are those of the test host.

| Item | Content | Written | Ends |
| --- | --- | --- | --- |
| `draft-v1-<owner>` | graph, base version and its ETag, author's sign-in name, time of each change, `created`, `expires` | with each change | 30 days after the last change, or when it is published or discarded |
| `draft-owner-v1-<owner>` | nothing but its ETag | with each write of the owner | 30 days and 900 seconds after the last write |
| `draft-command-v1-<operation>` (receipt) | actor's ID, action, time, version IDs, code; no name, no content | with each action | with its audit record (`CALLER_AUDIT_RETENTION_SECONDS`) |
| `draft-publication-v1` (marker) | ID of the live version | with each save, discard and publish, and when it is repaired | never |
| `test-copy-<id>` | frozen copy of the draft | when a test session or a run starts | 900 seconds, or a day for a run; deleted earlier when it ends |

`<owner>` is the existing hash of environment, tenant and account.

## Rules

- **Fields**: exactly those of the test host. The store's own fields except `_etag` are removed when an item is read.
- **Expiry**: `expires` is the last change of the content plus 2 592 000 seconds. A stored draft is valid only if
  `created + lifetime <= expires <= now + lifetime`. `ttl` is at most the lifetime plus one second, because the
  store counts whole seconds. Every read refuses it from `expires` on, also if the
  store still returns it.
- **What counts as a change**: save, discard a part, update to a new live version, load a version. Opening,
  testing, checking and asking for approval don't.
- **Waiting receipts**: a receipt without `acknowledged`, which is set after the audit record is written.
- **Order of a draft's history**: newest time first. Among equal times the receipt that ended the draft comes
  first, then the store's own write time and the ID decide, so that the list is the same on each read.
- **Version of a view**: valid for 900 seconds, bound to the owner's marker and the draft. Its key is
  HMAC-SHA-256 of a fixed label with the console's signing key. A new signing key makes open pages load again
  once.

Integrity: every write is one batch in one partition with the ETags that were read. A publish has the new revision, the live pointer, the marker, the owner's marker, the deletion of the draft and the receipt in it, so all of them happen or none. An operation ID can be written once. If the answer of the store is lost, the receipt tells what happened.

Transition: nothing stored has to change. The marker is created at the first use. Without the setting the items stay unread and expire. If versions went live meanwhile, the marker is set to the live version at the next use, and the owner of a draft that is still there gets the message for a changed live version. An older console skips all of these items.

## States of a draft

```mermaid
stateDiagram-v2
    [*] --> open: first save
    open --> open: change (30 days from now)
    open --> behind: another version goes live
    behind --> open: update (30 days from now)
    open --> [*]: published, one transaction
    open --> [*]: discarded
    behind --> [*]: discarded
    open --> [*]: 30 days without a change
    behind --> [*]: 30 days without a change
```
