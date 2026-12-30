# Contract: times of a turn in the log

The event `test.turn` is written once for each turn. #602 can read all values from it.

Compatibility: The existing fields keep their names, units and meaning, and the new ones are only added. Queries that exist today work unchanged. In lines from before the change the new fields are missing, which means unknown and not zero.

## Existing fields

| Field | Meaning |
| --- | --- |
| `turn_seconds` | From the caller's last words to the first spoken word of the answer |
| `start_seconds` | From the caller's last words until the runtime has the request |
| `agents_seconds` | From there until the voice gets the beginning of the answer |
| `answer_seconds` | From there to the first spoken word |
| `delegated`, `estimated` | Whether agents worked on it, and whether the start is an estimate |

`start_seconds` plus `agents_seconds` is the time at which the voice got the first sentence.

## New fields

| Field | Values | Meaning |
| --- | --- | --- |
| `handover` | yes or no | At least one handover was applied in this turn |
| `early` | yes or no, voice only | The voice got the first sentence before the agent had finished |
| `written_seconds` | seconds, voice only | From the caller's last words until the agent had finished the answer. Missing if it never finished |
| `pause_seconds` | seconds, only if `early` and the rest was spoken | The silence between the last sound before the rest and its first sound |

## What counts as the answer

- The answer begins with its first spoken word.
- Greetings, remarks during a wait, progress updates and lines that say something failed aren't
  answers.
- A sentence that was spoken before a tool or a handover isn't the answer. The time runs on.
- If the caller interrupts, or the request fails, after the answer has begun, the turn stays
  `completed`, as today. A missing `written_seconds` or `pause_seconds` shows how far it got.

## Agents left out

The event `test.routing.offer` has the outcome `success`, the reason `limited` and the
measurement `agents_left_out`, a whole number from 1 to 200. It is written when Routing can't be
offered all agents, and again in the same conversation only if the number changes. It names no
agent and no community.

No event holds words of the call.
