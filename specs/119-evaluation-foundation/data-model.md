# Data Model: Store callers, datasets and judges

The fields and limits of callers, datasets, cases and judges are in the [spec](spec.md#key-entities).
Documents use camel case. Kinds are `caller`, `dataset` and `judge`.

## Container `evaluation-control`, partition `/organizationId` = `default`

| Document | ID | Fields |
| --- | --- | --- |
| Item | `<itemId>` | `recordType` = `evaluation-item-v1`, `kind`, `latestVersion`, `archived`, `changedAt`, `changedBy`, `changedByName`, `cases` (number), `summary` (the latest content without instructions, rubric and cases) |
| Version | `<itemId>-v<n>` | `recordType` = `evaluation-version-v1`, `kind`, `itemId`, `version`, `createdAt`, `createdBy`, `createdByName`, `cases` (number), `content` |

An item ID is `<kind>-<32 hex digits>`.

## Container `evaluation-audit`, partition `/dayBucket`

ID `<itemId>-v<n>` for a create or save, `<itemId>-archived` for an archive. Fields:
`recordType` = `evaluation-audit-v1`, `dayBucket`, `action` (`create`, `save` or `archive`), `kind`, `itemId`,
`version`, `actorId`, `timestamp`. No name and no content.

Integrity: a version document is only ever created, in the same batch that creates the item or replaces it on condition of its ETag. A failed batch leaves both as they were. Stored documents are validated again when read, and an invalid one gives `unavailable`.

Transition: the containers are empty, so nothing is migrated. Version numbers grow by one from 1. An archived item accepts no further version. Reverting the code leaves the containers unused; the `-v1` record types allow a later format next to this one.
