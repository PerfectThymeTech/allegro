# Research: Simulated callers don't talk over the agent

Read in the code, the specs 155 and 363 and the issue on 2026-12-30. Nothing was run.

## How a drop reaches the runtime

- **Decision**: a new message `drop` with the ID of the turn, sent at once.
- **Rationale**: the runtime notes words as said when it gives them to the voice. If it
  learns of the drop at once, most words never reach the voice.
- **Alternatives considered**: a field on the next `turn` (too late: the voice speaks
  already); only not playing the sound (the text model would believe that the words were
  said); keeping the words back until the console asks for them (a gap between asking
  and the first sound stays, and every answer gets slower).

## Words that the voice already has

- **Decision**: play nothing of them, and give the voice its next words only when it has
  finished: at least 3 seconds after it got them and 1 second after its last sound.
- **Rationale**: the voice can't be stopped. It stops when it hears someone, and this
  one hears only silence.
- **Alternatives considered**: a new voice session after each drop (slow, and one more
  session to manage); letting it hear noise so that it stops (not exact).
- **Limit**: if the voice begins later than 3 seconds after it got the words, they can
  still be heard with the next ones. An interruption on purpose directly after a drop
  can start later.

## Exact words

- **Decision**: `session.instructions.append` with the words between `<say>` marks.
- **Rationale**: the issue names this form of the provider's guide. Context, as used
  today, only informs the voice, which then speaks freely.
- **Alternatives considered**: stricter instructions with context as today (the voice
  already has "word for word" and adds words all the same); a separate speech service
  (a new service, and no longer the voice under test).
- **Limit**: reading stays a request to a model. SC-004 checks it in `int`.

## What is a listening sound

- **Decision**: length, number of words and one fixed list, for each stretch of speech.
- **Rationale**: the answer to Q1. The stored times and words are enough, so old
  calls can be judged too.
- **Alternatives considered**: only the length (a short "Stop" would be left out); a
  text model (slow, and not the same each time); a list for each language (the language
  of a call isn't always the one of its sounds).
- **Not in the list**: sounds that also mean yes or no, such as "uh-uh", Japanese
  "un", Korean "eung", German "ja" and French "d'accord".
