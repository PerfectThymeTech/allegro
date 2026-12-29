# Data Model: Console v2 · Judges: speech and tone

## Stored

| Record | Field | Meaning |
| --- | --- | --- |
| Judge | `type: speech_tone` | new kind |
| | `name`, `rubric` | as for a judge that asks a model |
| | `scale: one_to_five`, `appliesTo: callers`, `channels: voice`, `gate: false` | fixed. The server refuses every other value |
| Result of a judge | `Finding.cause` | new with `not_applicable`: `call_too_long`, `agent_silent`. New with `error`: `sound_gone` |

The judge stores no name of a model, because the environment decides it. Its result names the model that
answered.

## Only in memory

| What | Until |
| --- | --- |
| Sound of the call that is going on, at most 10 minutes | the call ends |
| Sound of at most three ended calls | all results of the call are stored, or 10 minutes after its end |
| A mark that a call was too long or silent, without sound | the same |

Integrity: a result has a score only with the outcome `score`, and each cause belongs to exactly one outcome. A score is stored once for a call and judge. The mark or sound belongs to one run and one position, so it can't reach another call.

Transition: nothing is migrated. Judges, runs and results from before stay valid and unchanged. A console from before this feature can't read a judge of this kind or a result with a new cause, as described under *Recovery* in the [plan](plan.md).

Results expire with their run, as before. Sound never expires, because it is never stored.
