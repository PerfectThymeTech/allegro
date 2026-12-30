# Decisions

## The start and the end of a request

- **Decision**: a new event `request.status` with `started` or `ended`, only for a client that sets
  `requestStatus`. Decided by @marvinbuss (Q1).
- **Rationale**: the page gets nothing today that says this. One event with one of two values is the
  smallest addition.
- **Alternatives**:
  - The caller's words: they often arrive after the agents have started, and not every sentence is a request.
  - `progress`: an agent may leave it out, it comes late, and #582 changes it.
  - `turn.timing`: it comes only when the turn is over.
  - Send it to everybody: today's console ends a test at an unknown event.
  - Use `turnTiming` as the switch: a console from before this feature sets it already and would get an
    event that it doesn't know.

## Where it is sent

- **Decision**: in `api/voice.py`, at the acceptance and in the loop that works on requests.
- **Rationale**: every request passes both places, whether it is answered, fails or is dropped.
  `services/conversation.py` stays free for #582.
- **Alternatives**: inside `process_next`: it has several exits, and #590 changes the same file.

## When the caller speaks

- **Decision**: the level of the microphone, 3 of 5 values of 20 ms, with 600 ms for pauses.
- **Rationale**: the page computes the level already. 60 to 100 ms leaves room within the 200 ms of FR-003.
- **Alternatives**:
  - The caller's words: too late.
  - One loud value: a click or a key press would count.
  - A speech detection library: a new dependency for a hint on a test page.

## When the voice sounds

- **Decision**: packets with sound, counted when they have been played.
- **Rationale**: the runtime sends silence as well, so arrival or playing alone would say "Speaking" for the
  whole call. The page also buffers up to 0.5 seconds, so arrival would be too early.
- **Alternatives**: the existing "Playing" and "Idle": true for silence too, and "Idle" waits a second.

## Announcements

- **Decision**: a second, invisible live region.
- **Rationale**: the visible text changes every second and with every sentence.
- **Alternatives**: a live region around the visible text: it would read the seconds and talk over the voice.

## Between the end of a request and the answer

- **Decision**: "Checking" stays for up to 1.5 seconds, or until someone speaks. Decided by @marvinbuss (Q8).
- **Rationale**: the runtime ends a request at the first words of the answer. The sound travels separately,
  and the page collects up to 200 ms before it plays. In the calls of run 20 and 21 the answer was heard
  0.4 to 1.3 seconds after the end.
- **Alternatives**: send the end later: the runtime doesn't know when the page plays, and that part of the
  code belongs to #582. Show "Listening" at once: it would flash before many answers.

## Motion

- **Decision**: the motion of the existing waves, three rounds.
- **Rationale**: motion of more than 5 seconds next to other content needs a way to stop it (WCAG 2.2.2) (Q7).
  The seconds show that the call goes on. The bars that follow the microphone are its display.
- **Alternatives**: endless motion: needs another control and is restless.
