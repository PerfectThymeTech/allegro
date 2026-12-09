# Data model: Publish images under the PerfectThymeTech organization

No stored data changes. The only entities are registry references.

## Image path

| Field | Value | Rules |
| --- | --- | --- |
| registry | `ghcr.io` | fixed |
| owner | `perfectthymetech` | lowercase organization name (FR-001) |
| repository | `allegro` | fixed |
| image | `runtime` or `management` | nothing else is accepted (FR-004) |

Old path `ghcr.io/marvinbuss/caller-ai/<image>`: read-only history; never written or deleted (FR-008).

## Published image

| Field | Rules |
| --- | --- |
| path | an image path above |
| tag | `sha-<40 hex>` or `v<major>.<minor>.<patch>`; immutable (FR-002) |
| digest | `sha256:<64 hex>`; reported after publication (FR-003); equal under both paths for the copied int tag (FR-010) |
| visibility | public (FR-003) |

State: tag free → published (private package on first publication) → public → pinned by an environment.
