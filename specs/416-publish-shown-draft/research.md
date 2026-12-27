# Decisions: Publish only the draft that the page shows

## The server compares, not the page

The page could compare the ID in the answer with the one it shows. But an older
version of the same draft would pass, and the page would still have to be trusted.
The server compares ID and version in the same read. A version is already bound to
the owner, the draft and its content, so the version of A never fits B. The ID is
sent too, as the issue asks, and makes the request say which draft it means.

## The existing request, not a new one

`GET /draft/v1/review` gets two query fields. Rejected: a path with the draft's ID (a
new endpoint) and a header (the other fields are in the body or path).

## The Overview keeps its request

Two pages read this check: Releases, and since #443 the Overview, which shows how far
the editor's own draft is. The Overview has shown no draft that a new one could
replace, and it publishes nothing. So the two fields go together: with both, the server
compares them; with neither, it checks the open draft as before; with only one it
refuses the request, so a mistake can't skip the comparison unnoticed. **Publish** always
needs the ID, so nothing can be published without the comparison.

Rejected: both fields required for everyone. The Overview would then have to read the
draft first only to send its version back, with one more request within the same time
limit, and would say that the draft can't be read whenever it changes in between.

## One more try, then stop

After a refusal the page loads the draft and checks once more. A loop could run for as
long as a second tab keeps saving. After the second refusal the editor decides, with
**Retry**.

## The new draft isn't opened by itself

Spec 154 already says that the card tells how a draft ended and offers no action for
it. The new draft is in the list, one selection away. Opening it by itself would show
other content under the same button.

## Names only from the refused configuration

For an update the card stops using its older graph. The server adds only the item's
name, so a sentence about two agents with the same name, or about a tool, is general,
as for a refused load. Rejected: sending the whole refused configuration to the page.
