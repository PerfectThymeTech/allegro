# Research: A revision published from a draft names its publisher

## R1: Where the name comes from

- **Decision**: `draft_repository.publish` passes `view.scope.author` to
  `publish_reviewed`, which passes it to the existing `publish`.
- **Rationale**: The server builds the scope from the publisher's session,
  together with the account ID that the revision already records. So the name
  and the ID belong to the same person, also if somebody else approved the draft.
- **Alternatives considered**: A new parameter through the endpoint and
  `DraftService` repeats what the scope has. The name in the stored draft is the
  one of the last save, which can be from an earlier sign-in.

## R2: Keep the name in the revision

- **Decision**: Use the existing fields `publishedByName` and `changedByName` (Q1: A).
- **Rationale**: A publish without a draft fills them already, and all three
  places read them.
- **Alternatives considered**: Looking up the name when somebody opens the page
  needs a new permission on the directory. A separate record that can be deleted
  needs new storage and makes the two ways of publishing differ again.

## R3: Who can read the name

Checked in the code on 2026-12-30:

| Reader | Gets the name from a revision |
| --- | --- |
| Releases, history of an agent, "Last published", older editor page | Yes. All need the editor role |
| Testers | No. `revision_response` removes `publication`, and the revision list of Test Lab has no author |
| Call service | Not in its configuration. `runtime_projection` copies named fields only, without `publication` |
| Audit records, receipts, logs | No. They get the account ID at most |

In the database, an operator with a time-limited grant can read it too. The
identity of the call service has no role on this container.

One more place shows the name, but not from the revision: the notification
"published" goes to editors and testers and is deleted after 30 days. It already
has the name after a publish from a draft. `docs/security.md` describes it under
*Notifications*.
