# Research: Simulated voice callers speak in every turn

Read in the code, the issue and the specs 363 and 581 on 2026-12-30. Nothing was run
against the real voice model, so SC-005 stays a check in `int`.

## How to ask the voice to speak

- **Decision**: `session.commentary.append` with the words between the `<say>` marks.
- **Rationale**: the issue reports that callers spoke with this event on 30 December and
  went silent when only the event and the marks changed. The runtime's greeting uses the
  same event. The marks keep the words exact, which #581 needs.
- **Alternatives considered**: other instructions for the voice with today's event (it
  still only influences behavior); the plain words at once (#581 showed that the voice then
  adds words); a separate speech service (no longer the voice under test).

## When words count as unheard

- **Decision**: no audible sound within 4 seconds after an attempt began.
- **Rationale**: the issue names this time. The runtime already tells audible sound from
  silence. The logged longest start shows whether 4 seconds fit.
- **Alternatives considered**: the confirmation of the voice (it also confirms words that it
  doesn't say); the transcript (it can come without sound that a caller hears).

## Where to repeat and count

- **Decision**: in the runtime.
- **Rationale**: the console would need new messages for it, and learns of sound later.
- **Alternatives considered**: the console sends the turn again (the text model would write
  other words).

## The longest start

- **Decision**: from the first attempt to the first audible sound, the longest of the call,
  in seconds with one decimal (Q5).
- **Rationale**: measured from the second attempt, a voice that starts after 5 seconds would
  look like one that starts after 1 second, and the 4 seconds could never be corrected.
- **Alternatives considered**: one number for each turn (more than was asked for).

## The reason of its own

- **Decision**: a new reason `caller_silent` on the existing error.
- **Rationale**: `caller_failed` means that the text model's answer couldn't be used, so
  sharing it would hide which part of the caller failed.
- **Alternatives considered**: a new ending beside "Ended by Allegro" (endings are regular
  ends and get scores; this one is a failure).
