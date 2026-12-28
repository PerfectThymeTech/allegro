# Data model: The pages in the image match the running console

No stored field, format or allowed value changes. The image has one more set of
pages under `/app/frontends`:

| Selection | Chosen when | Build switch | Guard in the stub |
| --- | --- | --- | --- |
| `legacy` | v2 isn't selected; the drafts setting has no effect | `1` | `ReflexEventGuard` |
| `v2` | v2 is selected and drafts are off | `v2` | `ReflexEventGuard` |
| `v2-drafts` | v2 is selected and `CALLER_DRAFT_STORAGE` is `enabled` | `v2-drafts` | `DraftEventGuard` |

Each set has a list of its files with their SHA-256 values and its own name
(`<selection>.json`). The start compares the set with its list, copies it, and
passes the hash of the result to the server. The server refuses to start if the
hash or the name doesn't fit its own settings.
