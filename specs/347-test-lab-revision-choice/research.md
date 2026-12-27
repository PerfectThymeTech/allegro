# Research: Test Lab revision choice

Findings come from the code on `main` at `5f1986f`.

## Who names the copy

**Decision**: nobody outside the server. The browser says "my draft", and the
ticket route makes the copy and puts its id into the signed permit.

**Why**: an id that a browser can send is an id that another browser can send. This
way there is no request in which a foreign copy or draft could be named.

**Rejected**: a separate "freeze" request that returns a copy id (needs an owner
check on every later use, and leaves copies without a session).

## Fingerprint

**Decision**: `policyHash` of the content the runtime receives, for revisions and
copies alike.

**Why**: management already computes it for the live configuration and the runtime
already recomputes it. It covers exactly what the session will use.

**Rejected**: `graphHash` (the runtime can't recompute it, because layout and
credential references aren't sent); a fingerprint for copies only (two rules where
one is enough).

## How the runtime gets the content

**Decision**: a second read in the existing client, with the same limits, then a
snapshot handed to the admission for this session.

**Why**: the shared cache refuses older revisions and serves all sessions, so it
must not be used. The admission already keeps one snapshot per session.

**Rejected**: the content inside the permit (far above its 6144 characters); a
parameter on the existing endpoint (the issue wants it unchanged).

## Reading in text sessions

**Decision**: every message reads the content again.

**Why**: the runtime treats each message as its own start, with its own permit. The
copy never changes, so each read gives the same content, and the fingerprint proves
it.

**Rejected**: keeping the content in the runtime between messages (a new cache that
could reach other sessions); a copy that can be read once (breaks text tests).

## Lifetime

**Decision**: delete at the end of the session, and expire 15 minutes after the copy
was made.

**Why**: a session lasts at most ten minutes after its start. The rest covers the
start and the cleanup. The reader checks the time itself, because stores clean up
late.

**Rejected**: a cleanup job (one more thing that can fail); no deletion at the end
(keeps drafts longer than needed).

## Audit before the copy

**Decision**: write the record first, then the copy, then sign.

**Why**: a failed write leaves nothing behind. If the copy fails after an "allowed"
record, the test doesn't start. Q4 asks whether it was allowed, not whether it ran.

**Rejected**: writing it afterwards (a test could run without a record).

## Tools that live doesn't allow

**Decision**: they stay refused in a test on a draft or an earlier revision (Q10).

**Why**: today a tool must be allowed in the pinned and in the live content. Lifting
that would let an unpublished draft call real services, which weakens a security
rule.

**Rejected**: allowing them for earlier revisions, or letting the tested revision alone
decide.

## Reasons for a refusal

**Decision**: the ticket answers with a code, and the page's server-side state works
out the reasons for editors.

**Why**: the ticket route never returns configuration text today, and the browser
would have to hand the text back to the page.

**Rejected**: a list of reasons in the ticket's answer.

## "The draft has changed since"

**Decision**: compare versions on the server every 15 seconds while a session on a
draft runs.

**Why**: the draft can change in another tab or window. No content needs to reach the
browser.

**Rejected**: only at the end of the session (too late to be useful).
