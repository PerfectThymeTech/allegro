# Data model: Answer sooner in voice

No stored field, message to a client or configuration format changes. Everything here lives in
the memory of a running conversation.

## Offered handover

| | Before | After |
| --- | --- | --- |
| Routing, for each routable community | the first agent | the first agent and every other enabled agent |
| Who may be left out | nobody | only the other agents, which come after today's list by name, from the end |
| Description of a first agent | the community's routing description | the same, plus one sentence if this step offers further agents of the community |
| Description of another agent | not offered | its description, or its name |
| Name of the community | not shown | in front of both descriptions if this step offers any further agent |
| All other agents | unchanged | unchanged |

`Destination` gets two fields. `optional` is true for the other agents of a community in
Routing's list and false for everything else. `community_name` is set for Routing's
destinations in a community and empty for everything else.

## First sentence of a step

A step is one run of one agent. Each step has at most one early sentence.

| State | Meaning | Next |
| --- | --- | --- |
| none | no complete first sentence yet | waiting, or the answer is spoken as today |
| waiting | the voice is still busy; the write hasn't begun | sent, or withdrawn |
| sent | the write to the voice has begun; it can't be withdrawn anymore | heard, or not delivered |
| heard | the voice spoke at least one word of it | the rest, a new wait, or the failure sentence |
| not delivered | nobody heard it, also after the second attempt | the whole answer counts as not delivered, as today |
| withdrawn | the answer was complete, or a tool, a handover, a failure or the end came first | as today without an early sentence |

Rules:

- What is given to the voice and what is dropped add up to the exact text of the answer.
- An interruption after the first sentence drops the rest, as it drops later parts today. A
  listening sound of the caller ("Okay", "Mm-hmm") is no interruption.
- The rest is given a second time only if the caller was heard before it began and then nobody
  spoke for 4 seconds. If it stays unheard, it is recorded as not delivered.
- No first sentence starts once a tool or a handover of the step was called.
- The turn time of a sentence that is followed by a tool or a handover is taken back. The turn
  goes on until the answer.
- A withdrawn sentence isn't waited for and isn't sent a second time.
- A sentence counts as the answer once the agent has finished writing and its first word was
  spoken. Until then an interruption, a failure or the end of the call ends the turn as one
  without an answer.

## History

The kinds of entries stay the same: a delivered result has the first sentence and all parts that
followed, and a dropped rest has its own entry marked as not delivered. If a request fails after
a heard sentence, the sentence is recorded before the failure.
