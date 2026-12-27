# Research: Console v2 · Simulated callers: try one text conversation

Checked in the code on 2026-12-27.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| A separate record type and ID (`try-<number>`) for tries, with the format, counter and storage code of runs | The queue, its limit of six and the list of runs select `evaluation-run-v1`, and a single run is read by the ID `run-<number>` without a look at its type. So they stay as they are, and an older app never reads a format it doesn't know | A normal run: the queue works off one run after the other, so a try would wait behind a dataset run |
| The run item names a caller instead of a case | #167 can use the same item for many callers | A document format of its own for tries |
| One document per message, written in one batch with its run | With the messages in the partition of the run document, unlike answers, the ETag of the run also stops a message after the ending. With the largest limit of turns that is about 100 messages for a try. An `Answer` is written once per turn, after the reply, so the caller's message couldn't appear before it | Changing `Answer`, which dataset runs and judges read |
| One object for the three places | Dataset runs and tries together never use more than three (Q1) | Counting running items in storage: more reads, and two starts could both see a free place |
| A task per try, owned by the service | It goes on without the page (Q3), and ending it by hand can cut a waiting call | Work inside the page's event: it stops with the page |
| The start waits until the runtime has accepted the conversation | Only then it is known whether a slot was free | Showing a conversation that ends at once |
| Ask every 2 seconds with `Interval` (agent decision Q10) | The console has it, it rests while the page is hidden, and #167 describes the same for runs | Push from the server: a second way to update a page |
| Only the channel `text` can be tried (agent decision Q11) | A caller from before #140 can have both; saving it once asks for one of them. No environment has any | Trying it as text without saying so |
| A second path with its own audience | A permit for judging can't write messages, and the other way round | One path with a `kind`: one missed check would mix them |
| No second request after an unusable message | "Nothing is repeated by itself" | One more request, as for judges, whose results are only stored |
| The first stored ending stays | Each ending has one cause | Several endings for one conversation |

## Findings

- The runtime frees a conversation slot after every turn. So a caller holds none while its next message
  is written, and the runtime's idle limit can't run out between turns.
- The greeting is always from the Welcome agent, and `agent.changed` to Routing follows it in the same
  answer. Text before and after a handover has the same message ID.
- The runtime also takes a completed answer of the Goodbye agent as the end by a goodbye.
- After a call is cut, the runtime still finishes the turn (`api/text.py` runs it in its own task): at
  most 20 seconds of work, then saving, then up to 10 seconds of cleanup. It refuses another turn of the same technical
  caller until then, so three callers never hold more than three slots.
- `simulated_caller` is already an allowed origin of conversation records and is kept apart from
  `production`. Only the start permit doesn't allow it yet, on both sides.
- A stored turn has at most 4,096 bytes. 1,000 characters take at most 4,000.
- `evaluation-records` has the standard index over all fields, so finding the newest try of a caller
  needs no change there.
- No infrastructure file names the path for judges, so a second one needs none either.
- No page for dataset runs exists on `main`.
