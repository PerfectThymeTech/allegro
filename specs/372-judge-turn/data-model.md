# Data model: Judge a turn in Test Lab

Nothing here is stored. Everything ends with the page or the process.

## OwnSession

In the memory of the management app, written by the server when a test is ready.

| Field | Meaning |
| --- | --- |
| `sessionId` | as the server got it, never as the page names it |
| `person` | the key of the signed-in person |
| `channel` | text or voice |

The newest 20 per person and 1,000 in total are kept; the oldest go first. A session that isn't there
and one of another person give the same refusal.

## JudgedTurn

In the page state of one editor, by turn number of the current session.

| Field | Meaning |
| --- | --- |
| `turn` | number of the caller turn, 1 to 50 |
| `rows` | one per asked judge, at most ten: its ID, name, state, result in words, sentence and cause |

States of a row: running → result or error. **Retry** takes an error back to running. A result is
final. Leaving the page, a reload or a new session removes all rows, and answers that still arrive
are dropped.

A turn counts toward the 20 when its first click was accepted. A click that is refused because of the
role, the session or the 10 tries a minute doesn't count, and neither does **Retry**.

Summary: "2 of 3 passed", counted over the rows with a result. Pass and a score of 4 or 5 are passed.
Errors are named separately, for example "1 error".

## Which judges are asked

In this order: not archived, can block a release, fits the channel, needs no case, then the first ten
in the order of the Judges page. The current version of each is used.

## What a judge gets

| Part | Content | Only for |
| --- | --- | --- |
| transcript | caller texts and answers up to this turn; turn 0 is the greeting | judges that read it |
| agents | ID and name of each agent with its assigned read-only tools | judges that read the trace |
| steps | see below | judges that read the trace |

## Step

Made from the checked timing of this turn, in its order, at most 64.

| Field | Meaning |
| --- | --- |
| `kind` | `tool` or `handover` |
| `agentId`, `tool`, `failed` | only `tool`: the agent, the tool as `tool_` and a hash, whether the call failed |
| `from`, `to`, `applied` | only `handover`: the agents, and whether it took place |

The timing has no actions and no results of tools, so only the assignment of a tool can be checked.

A judge that reads the trace ends with an error, without a call, when the timing is missing or was cut
off, or when the agents of the tested version couldn't be read. **Retry** helps if they arrive later.
A turn after number 50, or a request over 1 MiB, ends with the error for a conversation that is too
long. The page holds at most 256 KiB of conversation text, so an event stays below the 1 MB that
Reflex accepts.
