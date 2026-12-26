# Research: Test Lab voice choice and Session tab

Findings come from the code on `main` at `fc0670d`.

## How the voice travels

**Decision**: an optional `voice` in the signed start permit.

**Why**: the issue decided it, and the code supports it. `recording` already
travels this way, the socket already compares the whole permit with the issued
one, and the runtime already picks the voice in one place.

**Rejected**: the `settings` field of the conversation endpoints (public, stays
reserved); a field in the browser's first socket message (not signed); saving a
voice per tester (new storage).

## Where management gets the catalog

**Decision**: from the runtime's status, read at the time of the ticket and only
when a voice was picked. The page's list comes from the same source.

**Why**: the runtime owns the catalog, so both checks use the same list, and
management needs no copy that could get out of date. A failed read refuses the
voice instead of guessing.

**Rejected**: a second copy of the catalog in management; the list remembered from
the last status call (empty after a restart, so a valid voice could be refused).

## How the page learns the conversation id of a text session

**Decision**: one new message from the relay, `conversation.started`.

**Why**: the id exists only after the first turn, and today the relay keeps it to
itself. The page can't get it in any other way. For voice nothing is needed: the
stored record uses the session id.

**Rejected**: a new field on an existing message (the page checks exact fields, so
it is the same change but less clear); a request to the conversation list (another
endpoint, and it can't tell two tests apart).

## Who works out names and settings

**Decision**: the page's server-side state, from the revision the session runs on.

**Why**: the server knows the role and can read any revision. The runtime's
`ready` message stays unchanged, so there is no coordinated release and nothing
to hide in the browser.

**Rejected**: names in the runtime's `ready` message (testers without the editor
role would receive them); hiding them in the browser (not a protection).

## Restart

**Decision**: reuse the engine's replacement path and wait for the microphone
([Q4](questions.md)).

**Why**: it already waits for confirmed cleanup, starts nothing if cleanup is
missing, and never carries the recording choice over.
