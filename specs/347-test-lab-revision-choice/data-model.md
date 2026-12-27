# Data model: Test Lab revision choice

## Revision choice (page only, never saved)

| State | Sent with the ticket | Changes when |
| --- | --- | --- |
| Live | Nothing | Another one is picked |
| Earlier revision | Its id | Another one is picked, or the page is left or reloaded |
| Own draft | "My draft" | As above, or the draft is published, discarded or expired: back to live, with a notice |
| Waiting for the dialog | Nothing yet | Confirm applies the new pick; cancel keeps the old one |

## Frozen copy (`FrozenCopy`)

| Field | Rule |
| --- | --- |
| id | `test-copy-` and 32 random hex characters |
| kind | Its own kind, so that no draft or revision reader accepts it |
| owner, namespace | The same digests as the draft's |
| source | The draft's version when it was frozen, to detect later changes |
| revision | The draft's content in the shape of a revision, nested in the item. Its number is the next one, its id the copy's id |
| expiresAt | 15 minutes after it was made |

Integrity: the copy is written once and never updated. The permit's fingerprint is
computed from it before signing, and the runtime recomputes it from what it read. A
wrong kind, shape, id, hash or an expired time makes it unreadable.

Transition: made → read by its session only → deleted when the session ends, or
expired. There is no way back and no way to a published revision. Existing drafts
and revisions aren't changed, and nothing is migrated. An older version ignores the
new kind.

## Changed fields

| Model | Field | Rule |
| --- | --- | --- |
| `TicketRequest` | `revision` | Optional; `draft`, or `published` with an id |
| `StartPermit`, both sides | `revision` | Optional; left out when unset; `id` and `fingerprint` (64 hex characters); never together with `origin` |
| `AuditRecord` | `action` | New value `test.revision` |
| `AuditRecord` | `reason_code` | New values `test_allowed`, `test_not_permitted`, `test_not_found`, `test_content_rejected` |

## Test audit record

One for each request that names a choice and comes from a signed-in tester: person,
revision or copy id, time, `success` or `denied`, and the reason code. If the content
can't be read, the outcome is `error` with `dependency_unavailable`. A refused draft
has no copy, so its record has no revision id. Repeating the same request returns the
same ticket and writes no second record.

Two refusals get a `denied` record too: another choice under a used request id
(`request_rejected`, an existing value), and any choice from an application token
(`test_not_permitted`, with the application as the actor). A request without a valid
sign-in or test role, or with a malformed choice, is refused as today without a
record, because it comes without a known tester or without a valid choice.

## What each role receives

| | Editor | Tester without the editor role |
| --- | --- | --- |
| Own draft and its number of changes | Yes, if there is one | No |
| Earlier revisions | Number, date, title, author | Number, date |
| Reasons for a refused test | Yes | Short message |
| Names, tools, idle time of the tested content | As in #142 and #409 | As in #142 and #409 |
| Tools that can't run in the test, because live doesn't allow them | Name | Name |
