# Data — #720

Integrity: The origin is part of the stored draft and is written in the same conditional batch as the content, with the receipt for the audit. The publish reads origin and content from the same draft version. `changed` is computed by the server from what is published, never taken from a file or page. A published version never changes later.

Transition: Nothing is migrated. Drafts and versions without the new parts have no origin, and both parts are left out when there is none, so an older console still reads them. An older console can't read a draft or version that has one: see *Recovery* in the [plan](plan.md#impact-rollout-and-recovery). Hashes of versions don't change, because the publication record isn't part of them.

## Exported file

Fields, order and rules are in the [format](contracts/version-file.md). It isn't stored.

| Field | Rule |
| --- | --- |
| `VersionFile.formatVersion` | Whole number. 1 is read; a higher one is "newer"; anything else is damaged |
| `VersionFile.environment` | `DEV`, `TST`, `INT` or `PRD`, the codes that the console's settings allow |
| `VersionFile.revisionNumber` | Whole number from 1 to 1,000,000,000 |
| `VersionFile.releaseNote` | Left out if there is none; otherwise the rules of a release note |
| `VersionFile.configuration` | The fields of `ConfigurationGraph` without `schemaVersion` and `layout`; no unknown field, except in an item of `mcpConnections`: such a server isn't available here |
| `VersionFile.environmentValues` | Exactly the tools and servers of `configuration`, with the fingerprints that the format names: 16 small hexadecimal digits each |
| `VersionFile.checksum` | 64 small hexadecimal digits |

## `StoredDraft.origin` (optional)

| Field | Rule |
| --- | --- |
| `DraftOrigin.environment`, `DraftOrigin.revisionNumber` | As in the file |
| `DraftOrigin.content` | Digest of the file's content; left out if the file was changed by hand |
| `DraftOrigin.note` | Note of the file, only as a suggestion; left out if there is none |

| Event | Origin |
| --- | --- |
| **Use as my draft** | Set, and an earlier one is replaced |
| Save, **Update draft**, discard of one item, request or decision of an approval | Kept |
| Load of another version, whole discard, last change gone, draft expired | Gone |

## `PublicationRecord.origin` (optional)

| Field | Rule |
| --- | --- |
| `VersionOrigin.environment`, `VersionOrigin.revisionNumber` | From the draft |
| `VersionOrigin.changed` | True if `DraftOrigin.content` is missing or differs from the digest of the published content |

Only editors can read it, as the rest of the record. The backend never gets it.

**Digest**: SHA-256 over `configuration` as the file would have it, each collection sorted by
identity, in the form of the checksum. Layout, schema version, addresses and sign-ins are therefore no change.

## Audit

- `configuration.export` with the reason `version_exported` and the version, written
  before the file is returned.
- `draft.import`, as the other draft actions: person, time, version that is live, result.
  It is stored in one batch with the draft and delivered to the log afterwards. An approval
  that ends gets its own record, as today, also if the imported content is the same.

Neither has content, note, file name or origin.
