# Data — #166

Integrity: The note is part of the revision that the existing conditional batch writes, together with the live pointer, the audit work and the removal of the draft. All are written or none. `graphHash` and the runtime's hash don't include it.

Transition: Nothing is migrated. Revisions without a note stay as they are. A note exists from its publish on and never changes. An older console can't read a revision that has one; see [the plan](plan.md#design) for the step before going back.

## Stored field

| Field | Rule |
| --- | --- |
| `PublicationRecord.releaseNote` | Optional text, 1–1,000 characters. Absent, not empty or null, when there is no note |

Before the check, line breaks become line feeds, and spaces and blank lines at
both ends are removed. Nothing left means no note. Characters are Unicode code
points, on the card and on the server. A NUL character is refused, as in other
texts. The note isn't stored in the draft, the command, the receipt or the audit
record.

## Revision answers

| Field | Rule |
| --- | --- |
| `Revision.title` | The note's first line if there is a note, also for R1; otherwise the automatic title |
| `Revision.note` | The whole note, only in the detail and only when there is one |

## Check result

Kept in the page's state while the draft is selected, never stored.

| Field | Rule |
| --- | --- |
| `Check.result` | "Passed", or the number of problems or warnings |
| `Check.problems` | Sentences for the blockers, in the order of the validator |
| `Check.warnings` | Unreachable communities, overlapping items, or that overlaps couldn't be checked |
| `Check.passed` | The named checks that hold, in the order below |
| `Check.confirmations` | Voice instructions or platform rules, if they changed |
| `Check.versions` | Draft version, operation and live ETag; on the server only |

Problems decide the result before warnings. An outdated draft shows the update
instead of a result. A new check clears the confirmation and keeps the note.

| Passed check | Holds when |
| --- | --- |
| Every community has a routing description | No `community_description_required` problem |
| Only reviewed tools are used | No `unreviewed_action`, `reviewed_actions`, `capability_review` or `approved_destination` problem |
| Every community can be reached | No unreachable community |

If the validator stopped before it ran all rules (`schema`, `document_depth`), no
passed check is listed.
