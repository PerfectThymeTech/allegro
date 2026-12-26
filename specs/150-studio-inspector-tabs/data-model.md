# Data — #150

Nothing is stored or changed. The history reads the immutable
`ConfigurationRevision` and its `publication.agentStamps`.

## History entry

| Field | Source and rule |
| --- | --- |
| `number` | `revisionNumber` of the agent's stamp, or of the revision that first contains the agent when it has no stamp |
| `publishedAt` | The stamp's `changedAt`, or that revision's `createdAt` |
| `author` | The stamp's `changedByName`, or `publication.publishedByName`; empty when missing. Never `changedBy`, which is an account ID |
| `created` | Whether the previous revision doesn't contain the agent |

The walk starts at the live revision, or below `before`:

1. The agent isn't in the revision: stop.
2. It has a stamp: add an entry, then continue below the stamp's revision.
3. It has no stamp: continue with the previous revision, without an entry. These
   revisions are read fifty at a time.
4. The previous revision doesn't contain it, or there is none: that entry is the
   creation, and the walk ends.

An agent deleted and published again under a new identifier has a new history.

## Inspector state

| Field | Rule |
| --- | --- |
| Open tab | One for agents and one for communities; kept when the selection changes, not stored |
| Changed | The agent's or community's own record differs from the loaded one, or the saved draft lists it. Stored defaults count as equal |
| Handover count | The rows on the Handovers tab |
| Last published | The first history entry |
