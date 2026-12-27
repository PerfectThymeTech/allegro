# Page state: Simulated callers

No stored format changes. #119 defines `Caller`, its limits and its versions in
`models/evaluation.py`. The values below live in the user's page state on the server.

| Entity.field | Value |
| --- | --- |
| `Page.status` | `loading`, `ready`, `missing` (no evaluation setting) or `failed` |
| `Page.can_edit` | From the role, set on every load. It only shapes the page; the server decides |
| `Page.rows` | ID, name, channel and summary of each caller that isn't archived, sorted by name, then ID |
| `Page.judges` | ID, name, gate, use and channels of each judge that isn't archived. A chosen judge that isn't among them is read once by its ID for its name; if that fails, it is "Unknown judge" |
| `Page.selected` | ID and version the editor shows; version 0 for an unsaved caller; empty for an unknown or archived link |
| `Page.saved`, `Page.draft` | Stored content and typed content. Unsaved means that they differ |
| `Page.problems` | Field and problem for each broken rule in `Page.draft`; saving needs none |
| `Page.question` | What waits for an answer: select, new caller, load current version or archive |
| `Page.live` | Text of the live step: revision, nothing live yet, or can't be read |
| `Count.last_read` | Number of rows at the last read in this process; none after a restart |

## Values of a caller

| Field | New caller | Rule |
| --- | --- | --- |
| `Caller.name` | Empty | 1 to 128 characters |
| `Caller.summary` | Empty | 1 to 200 characters |
| `Caller.channel` | `text` | `voice` or `text`; `both` is refused on save |
| `Caller.instructions` | Empty | 1 to 4,096 bytes |
| `Caller.persona` | Defaults in [research.md](research.md#suggestions) | Four texts of 1 to 200 characters |
| `Caller.limits` | 5 minutes, 20 turns | 1 to 10 minutes, 1 to 50 turns |
| `Caller.successCriteria` | One empty criterion | 1 to 10 of 1 to 200 characters |
| `Caller.judges` | Fitting judges whose gate is on, or none | At least one; each exists, isn't archived and fits |

A judge **fits** when it applies to callers or both, and its channels are both or the
caller's channel.

## Results of a change

| Service answer | Page |
| --- | --- |
| Stored | Next version, message that names it |
| Stored, `audit_pending` in the result | Same, plus "The record of this change is still pending" |
| `conflict` | Asks `wrote` once. This person's own save: stored, record pending. Otherwise nothing stored, text stays, **Load current version** |
| `archived`, `not_found` | Nothing stored, text stays, says that the caller was archived or doesn't exist. **Load current version** then goes back to the list |
| `invalid` | Nothing stored, text stays, the field and its problem are named without the text. For a judge, the judges are read again and the one to remove is marked |
| `limit_reached` | Nothing stored, names the limit of 200 |
| `audit_pending` as a refusal | Nothing stored, text stays; asks to try again |
| `unavailable` or timeout of a save | Asks `wrote` once. Stored: as above. Otherwise couldn't be confirmed, text stays, **Load current version**. Never sent again automatically; for a new caller, **Save** uses the same ID |
| `unavailable` or timeout of an archive | Reads the caller once more. Archived: as stored. Otherwise couldn't be confirmed |
| `forbidden` | Nothing stored, says that only editors can change callers |
