# Page state: Judges

No stored format changes. #119 defines `Judge`, its limits and its versions in
`models/evaluation.py`. The values below live in the user's page state on the server.

| Entity.field | Value |
| --- | --- |
| `Page.status` | `loading`, `ready`, `missing` (no evaluation setting) or `failed` |
| `Page.can_edit` | From the role, set on every load. It only shapes the page; the server decides |
| `Page.rows` | ID, name, type, scale and gate of each judge that isn't archived, sorted by name, then ID |
| `Page.selected` | ID and version the editor shows; empty for an unknown or archived link |
| `Page.saved`, `Page.draft` | Stored content and typed content. Unsaved means that they differ |
| `Page.question` | What waits for an answer: select, new judge, load current version or archive |
| `Page.missing` | Starter judges that still have to be added, each with its ID |
| `Count.last_read` | Number of rows at the last read in this process; none after a restart |

## Values for a new judge

| Field | Asks a model | Correct handover | Tool use |
| --- | --- | --- | --- |
| `Judge.name` | Typed, 1 to 128 characters | Typed, 1 to 128 characters | Typed, 1 to 128 characters |
| `Judge.scale` | `pass_fail`, editable | `pass_fail`, fixed | `pass_fail`, fixed |
| `Judge.reads` | `transcript`, editable, at least one | `trace`, fixed | `trace`, fixed |
| `Judge.rubric` | Text from FR-012, 1 to 8192 bytes | — | — |
| `Judge.model` | Text model from the status answer | — | — |
| `Judge.maxHandovers` | — | 2, from 0 to 10 | — |
| `Judge.appliesTo`, `Judge.channels` | `both`, editable | `both`, editable | `both`, editable |
| `Judge.gate` | `false`; `true` is refused | `false`, editable | `false`, editable |
| `Judge.gateThreshold` | 95 | 95, from 80 to 100 | 95, from 80 to 100 |
| `Judge.unsureToPeople` | `true`, not shown | `true`, not shown | `true`, not shown |

The starter set uses the table in the [spec](spec.md#starter-set) on top of these values.

## Results of a change

| Service answer | Page |
| --- | --- |
| Stored | Next version, message that names it |
| Stored, `audit_pending` in the result | Same, plus "The record of this change is still pending" |
| `conflict` | Nothing stored, text stays, **Load current version** |
| `archived`, `not_found` | Nothing stored, text stays, says that the judge was archived or doesn't exist. **Load current version** then goes back to the list |
| `invalid` | Nothing stored, text stays, the field and its problem are named without the text |
| `limit_reached` | Nothing stored, names the limit of 50 |
| `audit_pending` as a refusal | Nothing stored, text stays; asks to try again |
| `unavailable` or timeout of a save or an archive | Reads the judge once more. The change is there: same as stored, with the record pending. Otherwise: couldn't be confirmed, text stays, **Load current version**. Never sent again automatically |
| `unavailable` or timeout of a new judge | Says that it wasn't added; a retry uses the same ID |
| `forbidden` | Nothing stored, says that only editors can change judges |
