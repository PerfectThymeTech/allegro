# Data model: A listening sound counts the same for Allegro and the caller

No stored field, format or allowed value changes.

Integrity: Stored calls, verdicts and response times stay as they are.

Transition: None. The slowest answer of a stored call is worked out when somebody opens
the conversation, so it can change.

## Listening sound

The definition of
[`specs/581-caller-talks-over`](../581-caller-talks-over/data-model.md#listening-sound),
with "the other side" in place of "the agent". One stretch of speech of either side that
fits all of these:

- It lasts at most 1 second.
- It has one or two words, and each is in the list of that document. The list doesn't
  change.
- It begins after the first and before the last sound of one part of the other side. A
  part ends after 1 second of silence. When the sound ends doesn't matter.

## What a stretch counts for

| Stretch | Talking at once, late stop, starting again | Answer | Turn that waits |
| --- | --- | --- | --- |
| Listening sound of Allegro | no | no | – |
| Listening sound of the caller | no | – | no |
| Anything else | as today | as today | as today |

A part without stretches counts as one stretch and is never a listening sound.
