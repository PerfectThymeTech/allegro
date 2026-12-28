# Data

The file is described in its [contract](contracts/export-file.md). The console stores only
the audit record.

## ExportAudit

An `AuditRecord` in the existing audit store with its existing retention.

| Field | Content |
| --- | --- |
| `id` | `audit-export-` and a new random id for each export |
| `timestamp` | The export time, the same as in the file |
| `action` | `conversations.export` |
| `outcome` | `success` |
| `reason_code` | `conversations_exported` |
| `actor_ref` | Who exported, as in the other audit records |
| `revision_id` | Empty: an export has no single revision |
| `correlation_id` | The random part of `id` |
| `filter_names` | New. Any of `channel`, `outcome`, `community`, `revision`, `agent`, `tool`, `time`, never their values. `time` only if it isn't the default of 24 hours. May be empty |
| `conversation_count` | New. 1 to 1,000, the same as in the file |

Integrity: both new fields are required for `conversations.export` and refused for every
other action. The record accepts no other field, so ids, names and content can't enter it. It
is written once, before the file is sent. An export that ends earlier, because of too many
or too large matches, a failed read or a refusal, writes none. If the editor loses the role or leaves the
page right after the record was stored, or the storing takes too long, a record can exist
without a file.

Transition: nothing is migrated. The new fields are left out of every other record, so stored
records and their duplicate check stay the same. After a revert, older code never reads an
export record, because it only reads back the record it is writing.

## ExportEvent

The log event `conversations.export`.

| Field | Content |
| --- | --- |
| `outcome` | `success` or `failure` |
| `duration_ms` | From the click to the end, including the wait |
| `count` | Conversations in the file. Only if a file was sent |

Too many or too large matches, none, and an editor who left the page count as `success` without a count.
Refused requests write no event.
