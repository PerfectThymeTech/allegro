# Decisions

## Where the volume changes

- **Decision**: a second gain node, only in Test Lab.
- **Rationale**: the existing node belongs to **Mute sound**, the start and the end, which write it directly.
  A separate one can't make a muted voice audible.
- **Alternatives**:
  - The existing node: each of its five direct writes would have to know about a running ramp.
  - The code that plays the packets: the previous test page shares it.
  - Pause the playback: the page may hold only 0.5 s of sound, then the test ends (Q3).

## How it changes

- **Decision**: `setTargetAtTime`, with 0.01 s down and 0.15 s up.
- **Rationale**: it starts at the present value, so it needs no reading and can turn around at any time.
  Tried once in Chromium with a constant signal: 0.23 after about 30 ms, 0.20 after 50 ms, and 0.96 about
  450 ms after the rise began. From one sample to the next it changed by at most 0.003, and a direct change
  by 0.8.
- **Alternatives**:
  - A direct change: a jump that can click.
  - A linear ramp: it first needs the present value as its start.
  - Small steps with a timer: they can be heard, and a hidden tab slows them down.

## When the caller counts

- **Decision**: a level of 0.1, in 3 of 5 pieces of 20 ms.
- **Rationale**: three times the level of "Hearing you" is "clearly louder" (Q4). The browser removes most of
  the echo before the page measures. 60 ms of sound leave enough of the 0.2 s, and one knock doesn't count.
  The value is a first estimate; the test with real loudspeakers decides.
- **Alternatives**:
  - 0.03 as for "Hearing you": rejected with Q4.
  - Compare with Allegro's own sound: rejected with Q4. It needs the delay of each device.
  - The caller's words from the service: too late.

## When Allegro has stopped

- **Decision**: no sound for 0.6 s (Q6).
- **Rationale**: the page gets silence and no message about a stop, and "Speaking" uses the same time.
- **Alternatives**: a message from the service: outside this feature. A shorter time: a pause between two
  sentences would count.

## Timers

- **Decision**: none. The rules run at each microphone piece and each played packet.
- **Rationale**: the volume matters only while packets are played, and then the rules run.
- **Alternatives**: one timer as in `LabStatus`: another thing to stop at every end.
