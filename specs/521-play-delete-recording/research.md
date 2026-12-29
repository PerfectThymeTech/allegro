# Decisions: Play and delete a recorded session

## R1: Right of the runtime

Decision: Remove `write`; the runtime keeps only `add/action`.

Rationale: The runtime's storage code makes two calls. `create_append_blob` sends the
metadata at creation and only if no blob exists, and `append_block` adds data. The last
append marks a recording as finished, so nothing writes metadata later.
Microsoft documents `write` as needed to create **or replace** a blob and `add/action`
as enough to create a new one ([Put Blob](https://learn.microsoft.com/rest/api/storageservices/put-blob#permissions)),
and either of the two for an append ([Append Block](https://learn.microsoft.com/rest/api/storageservices/append-block#permissions)).

Remaining doubt: Put Blob describes the case of `add/action` with a new *block* blob.
Recordings are append blobs. The first real recording in `int`, with one person, settles it
([#267](https://github.com/PerfectThymeTech/allegro/issues/267)). That overwriting is refused
is checked before other people get access.

Alternatives considered: Keep `write` until it is tried. Rejected: the documentation
covers both calls, and with recording off an error costs one more reviewed change.

## R2: How the page learns that a recording is ready

Decision: Ask `peaks` for the first 10 ms. The answer holds the length and the state.

Alternatives considered: The first bytes of `audio` need headers and arithmetic for the
length and occupy a stream until they are read. An event from the runtime needs a new
interface. A new status address contradicts the issue.

## R3: Player

Decision: The browser's own `audio` element, as for the clips of datasets, without its
download entry.

Rationale: It brings play, pause, a position to jump to, keyboard use and range
requests. Hiding the download entry isn't protection: someone who may listen can
always keep a copy, which `docs/security.md` accepts already.

Alternatives considered: Own controls or a waveform. More code to keep accessible, and
the issue asks for a small part.

## R4: What a 404 means

Decision: A 404 hides a recording but never removes it from the browser's memory, also not
after **Delete**. There only 204 counts as deleted; after a 404 the page says that the
recording couldn't be found.

Rationale: The server gives the same answer for not ready, not stored, deleted,
somebody else's and a missing sign-in. Removing entries on a 404 would empty the list of
a tester whose session has expired. The session can also end between its check and the
deletion.

Alternatives considered: Forget an entry at the first 404. Rejected for this reason.

## R5: Where the browser remembers

Decision: `localStorage`, with one key for each user, like the view of Agent Studio.

Alternatives considered: `sessionStorage` ends with the browser tab. Reflex state or a list on the
server would store the relation between a tester and recordings a second time.
