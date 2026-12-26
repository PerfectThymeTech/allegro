# Data — #138

Nothing is stored or changed. The page reads the existing immutable
`ConfigurationRevision` and the `active` pointer.

## Row

| Field | Source and rule |
| --- | --- |
| `id`, `number` | The revision's identifier and number |
| `publishedAt` | `createdAt` |
| `author` | `publication.publishedByName`; empty when missing. Never an account ID |
| `title` | "First revision" for number 1. Otherwise the agents whose stamp has this revision's number: one name, two names, or the first and "2 more". Without any, "Configuration update" |
| `live` | Whether the live pointer names it |

## Change

| Field | Rule |
| --- | --- |
| `kind` | Agent, Community, Handover, Tool or Channel, in that order |
| `title` | What changed, such as "Billing Desk · Prompt" |
| `summary` | "Changed", "Added" or "Removed" |
| `added`, `removed` | Counts of lines |
| `lines` | Line, old number, new number, and added, removed, unchanged or gap |

- Objects match by identifier. A changed field is one change. An added or
  removed object is one change that lists its fields.
- Agents, communities and tools appear by name, not identifier.
- Handovers include community connections. Tools include their connections.
- Channel covers the conversation settings. A setting that is not stored reads
  "Default". Text that would read like an unset or empty value is quoted.
- `schemaVersion`, layout, hashes and stamps are not changes.
