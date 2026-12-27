# Decisions: Console v2 · Datasets: audio cases

Decisions of the issue and of the [answers](spec.md#clarifications) aren't repeated here.

## Where the storage address comes from

**Decision**: `CALLER_EVALUATION_STORAGE` accepts `enabled`, as today, or the address of the
evaluation storage, `https://<account>.blob.core.windows.net`. The address switches evaluation on
with audio clips; `enabled` switches it on without them.

**Why**: The app has no address of that account today. The setting already means "evaluation is
on", so one value covers both. If it's missing, the fingerprint of the settings stays the same.

**Rejected**: A second setting (the answers exclude it). Guessing the name from the environment
(breaks silently when Terraform changes the name). Only the name of the account as the value:
`disabled` or `true` are valid account names, so a typo would switch evaluation on.

## How the file reaches the server

**Decision**: One `POST` with the file as its body, sent when the editor chooses the file.

**Why**: The app can check session and role before it reads anything, and read in parts. The
editor learns about a wrong file before typing the transcript.

**Rejected**: Pieces over the page's connection as in #145 (30 MB would need more than a hundred
messages). Reflex's upload route (blocked on purpose, no role check). Sending the file straight
to the storage (shows the browser an address and a key).

## Check first, store afterwards

**Decision**: Keep the body in a temporary file, check it, then store it in one request.

**Why**: The installed storage library sends up to 64 MB in one request (`max_single_put_size`),
which never leaves a part of a clip. If the clip is stored but the answer is lost, the upload
counts as failed, and the clip is one that nobody uses. The clean-up deletes it.

**Rejected**: Sending parts to the storage while they arrive. Parts of an upload that breaks stay
there for up to a week, which misses the 24 hours.

## What the check compares

**Decision**: Python's `wave` reads the header. The app then compares format, channels, width,
rate and length with FR-002, and all sizes in the file with its real size.

**Why**: Tried with Python 3.15.2: `wave` reads a file that is cut off, one with extra bytes and
one with a made-up length without an error, and it also opens 16-bit files marked as floating
point. So its success alone proves nothing.

## When unused clips go

**Decision**: An hourly job of its own in the app, which also runs at the start. It deletes
unused clips older than 22 hours. A clip can be saved for the first time only within 20 hours.

**Why**: The two hours between the limits keep saving and deleting apart without a lock, also
while two copies of the app run during an update. An editor who leaves a dialog open for
20 hours chooses the file again.

**Rejected**: The job for test runs (busy for a whole run, and needs settings that audio doesn't).
The job for recordings (runs only with recordings on). A check only at the start and after
uploads (a last forgotten clip would stay for days). A lifecycle rule of the storage (can't know
which clips are used, and needs a Terraform change).

## How a clip plays

**Decision**: The browser's own player with a plain address of the app. The server answers
ranges, as for recordings, for at most four clips at a time.

**Why**: Jumping, keyboard use and screen readers come with the player. Recordings are cut into
windows of two tracks and write an audit entry for each playback. A clip is one plain made-up
file, so it needs neither.

## Not checked yet

The largest request that the Azure ingress lets through. Terraform sets no limit. #273 tries a
30 MB clip in `int` when it switches audio on.
