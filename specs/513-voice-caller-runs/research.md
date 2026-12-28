# Research: Console v2 · Quality: calls of voice callers in a run

Checked in the code on 2026-12-28.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| Move the opening and holding of a call out of `CallerTries` into one function | The issue asks for one way to make a call, and a try and a run differ only in what they store | A copy in the run's task, or a run that starts tries: tries have their own numbers, records and audit |
| Leave `voice_conversation.py` and the voice client as they are | #492 changes the caller's sound at the same time. `VoiceCall` already takes the check of every second as a parameter | A cancel signal inside `VoiceCall` |
| Calls are items behind all text items of the run | The queue takes the first waiting item, so the order follows from the position | A second queue for calls |
| One worker makes all calls and keeps its place while it waits | Three workers with one place each would block each other, and a place that was given back could go to a text conversation | Taking two places at once and giving up otherwise: a call could wait for ever |
| A call waits until every text conversation has begun, not only been taken | A conversation is put back when the runtime is full. It would then start after the call | Looking only at waiting items |
| Cancel is read from the stored run every half second, for at most half a second | It works from every instance, and with 0.8 seconds for closing a call ends within two seconds | Only a signal inside one instance |
| Both permits of a call on a draft name the copy | The runtime gives the caller the first voice that the named version doesn't use | Naming it only for Allegro's side: the caller could get the draft's own voice |
| `channel` on the item, only for calls | The same field as for a try. Runs stored before keep their exact form | Reading the caller's version for each row |
| "Not applicable" for judges that read the trace | See the first finding | An error for each call, or storing the trace of calls in the runtime |

## Findings

- **The trace of a call isn't stored.** The runtime's judge reads it from the history of written
  conversations (`services/judging.py`, `_entries`). Only the text service writes that history, so a
  call gives `trace_gone`. "Tool use" judges and model judges that read the trace need it. An error
  of a judge that can block a release counts as not passed. So each call with such a judge would fail
  the gate. Two of the five judges of the starter set are concerned: "Tool use" and "Grounded answer".
- The runtime needs no change: a permit may be spoken, simulated and name a draft at the same time, and
  the caller's side is opened by the same start as Allegro's side.
- The voice client already separates "full or away" (try again) from "refused" (an error).
- `CallerTries` turns every unexpected error into a failed try. The run's task doesn't: such an error
  ends its workers. So the call needs its own handling, or one broken call would interrupt the others.
- `misfit` says "channel" for every judge for voice only. Today that is right, because runs only write.
- Messages are stored when a part is finished, so their position isn't the order in which the sides
  began. A try sorts by the start time, and a run must do the same for judges and the dialog.
- `ABANDONED_TIME` is 12 minutes and a call lasts at most 10, so a running call isn't taken for abandoned.
- The runtime allows one spoken simulated call in the whole app. So a try and a call of a run exclude
  each other, also between two instances.
- #492 has only its specification so far. Its requirement that times, turns and endings don't
  depend on the noise fits this plan.
