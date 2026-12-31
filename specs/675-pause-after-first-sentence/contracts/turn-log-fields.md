# Contract: times of an early answer in the log

Extends the [contract of feature 587](../../587-answer-sooner-voice/contracts/turn-log-fields.md) for
the log event `test.turn`.

Compatibility: All existing fields keep their names, units and meaning, and one is added. Present queries work unchanged. In lines from before the change the new field is missing, which means unknown and not zero. `turn.timing` keeps its fields and limits.

| Field | Values | Meaning |
| --- | --- | --- |
| `rest_wait_seconds` (new) | seconds, 0 to 600, voice only | From the finished answer until the voice got the rest of an early answer. Missing if there was no rest or it was never given |
| `pause_seconds` | seconds, only if `early` and there was a silence of at least 0.2 | The silence before the rest. It is the longest one between the moment the voice got the rest and the first sound after its words were noticed |

The rest is recognized by its words, so in doubt `pause_seconds` is too short rather than too long.
A second attempt doesn't change `rest_wait_seconds`. No field holds words of the call.

## How to read a long pause

`written_seconds` plus `rest_wait_seconds` is when the voice got the rest, counted from the caller's
last words like `turn_seconds`.

Compare that moment with `turn_seconds`, the first spoken word:

| When the voice got the rest | Who caused the pause |
| --- | --- |
| Before or soon after the first word | GPT-Live: it had the rest in time and went on late |
| Much later, and `rest_wait_seconds` is small | The agent wrote slowly |
| Much later, and `rest_wait_seconds` is large | Allegro's runtime held the finished rest back |

A rest that is finished before the first word waits for that word. That wait lies before the answer
starts, so it causes no pause.
