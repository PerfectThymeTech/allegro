# Research: Console v2 · Quality: calls of voice callers in a run

Checked in the code on 2026-12-28, and again on 2026-12-29 for the answers on the pull request.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| Move the opening and holding of a call out of `CallerTries` into one function | The issue asks for one way to make a call, and a try and a run differ only in what they store | A copy in the run's task, or a run that starts tries: tries have their own numbers, records and audit |
| Leave `voice_conversation.py` and the voice client as they are | #492 changes the caller's sound at the same time. `VoiceCall` already takes the check of every second as a parameter | A cancel signal inside `VoiceCall` |
| Calls are items behind all text items of the run | The queue takes the first waiting item, so the order follows from the position | A second queue for calls |
| One worker makes all calls and keeps its place while it waits | Three workers with one place each would block each other, and a place that was given back could go to a text conversation | Taking two places at once and giving up otherwise: a call could wait for ever |
| A call waits until every text conversation has begun, not only been taken | A conversation is put back when the runtime is full. It would then start after the call | Looking only at waiting items |
| A cancel ends the call directly inside the app, before the storage is read. The stored run, read every half second, stays the way for another instance (Q7) | The app runs with one worker process and at most one instance outside a deployment, so the direct way is the normal one and doesn't wait for the storage | Only the stored run: a slow read hides a cancel. Only the direct way: it misses another instance and another live version |
| The direct way comes before the first read of the run | `QualityRuns.cancel` reads the run first, and `EvaluationRuns.cancel` then waits for other changes and writes. A signal after that would be as late as the storage | A signal once the cancel is stored |
| One lock that a cancel holds until it is stored, has failed or was given up. The task of the run takes it before a call opens and before it stores the end of a cancelled call (Q13) | It releases itself in every case, also when the page breaks the request off, so no call can wait for ever | A list of runs that are being cancelled plus an event: two things to keep in step. Storing the cancel later: the page would need a new text |
| Both permits of a call on a draft name the copy | The runtime gives the caller the first voice that the named version doesn't use | Naming it only for Allegro's side: the caller could get the draft's own voice |
| `channel` on the item, only for calls | The same field as for a try. Runs stored before keep their exact form | Reading the caller's version for each row |
| "Not applicable" for judges that read the trace (Q3) | See the first finding | An error for each call, or storing the trace of calls in the runtime |
| The question before the start names voice callers without a verdict because of the trace | Otherwise an editor learns only after the run that a call decided nothing | A new part on the page, or a refused start |
| The minutes of calls come from the callers' limits | They are certain, as "at most" has to be. The first real call took about 100 seconds, but one call says little about the next | A guess from earlier calls |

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
- The first real call of a voice caller in `int`, on 28 December, took about 100 seconds, with a greeting after 6
  seconds, one interruption and "Gave up" at the end (reported by @marvinbuss). The start time of a try
  is 60 seconds, so it fits for calls in a run too.
- The stored summary of a judge holds what it reads and whether it can block a release. So the page can
  tell before the start which calls get no verdict.
- #492 has only its specification so far. Its requirement that times, turns and endings don't
  depend on the noise fits this plan.
