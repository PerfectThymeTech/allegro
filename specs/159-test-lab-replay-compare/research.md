# Research: Test Lab replay and compare

Findings come from the code on `main` at `5185769`, read but not run.

## A second connection for the replay

**Decision**: the replay opens its own text test beside the session.

**Why**: an open text session must stay open (Q1). A text session needs the test slot only
while an answer is written, so both can exist as long as one turn runs at a time.

**Rejected**: replaying inside the original connection (it is pinned to its version);
ending the session first (contradicts Q1).

## Reusing the engine

**Decision**: a small subclass of `CallerTestEngine` with its own elements and turns.

**Why**: tickets, limits, control messages, formatting and cleanup are already handled
there. All access to the page goes through one method, so a subclass can keep the replay
away from the original conversation.

**Rejected**: a second `CallerLabEngine` (it owns the composer, microphone and session
bar); a new client for the protocol (would repeat its checks).

## Where the comparison lives

**Decision**: in the browser. The page's server-side state knows only the number of turns,
the version and the names.

**Why**: conversation text stays out of server-side state today, and a reload has to
clear the comparison.

**Rejected**: reading the stored conversation of the replay (a voice original isn't
stored, and it would need another read path).

## Stopping in the middle of an answer

**Decision**: use the existing `stop` and drop the answer on the page at once.

**Why**: on `stop`, and also when the browser disconnects, `adapters/text_relay.py` lets
the running turn end within 30 seconds, so that the slot is free before the end is
confirmed. Closing the connection harder wouldn't free the slot sooner.

**Rejected**: cancelling the turn in the relay (changes every text test for a gain of
seconds); a longer wait in the page (blocks **Back to session**).

## Knowing that a turn failed

**Decision**: `LabTurns` records it when the turn ends with an error.

**Why**: today a reply and an error end a turn in the same way, so the pairing couldn't
tell a failed turn from an empty one.

**Rejected**: guessing from a missing answer (a stopped turn has none either).

## The same version

**Decision**: a published version is named by its id, also when it is live. The draft is
the same version while its saved version is unchanged.

**Why**: another revision can be published at any time, and the frozen copy of a draft is
deleted when its session ends. A copy of an unchanged draft has the same content.

**Rejected**: starting without a choice for live (could silently test another revision);
keeping the copy longer (changes the lifetime decided in #347).

## Switching off the header

**Decision**: one disabled group around **New session**, **Revision** and **Voice**.

**Why**: the browser switches off every button inside it, so `lab_voice.py`, which #436
is changing, stays as it is.

**Rejected**: a new reason in each picker.
