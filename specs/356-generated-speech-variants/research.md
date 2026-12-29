# Research: generated speech and variants

## Decisions

| Decision | Rationale | Alternatives |
| --- | --- | --- |
| Ask `gpt-audio-1.5` through chat completions, with text and audio as answer | Decided in the issue. One answer has the sound and the spoken words | Azure Speech: another service and role |
| Ask for raw sound (24 kHz, mono, 16 bits) | Parts can be joined and noise mixed in without a new library. #318 accepts this format | WAV for each part: headers to take apart |
| Voices: Alloy, Ash, Ballad, Coral, Echo, Sage, Shimmer, Verse, Marin, Cedar | The list in Microsoft's quickstart for the audio models | Free text: a typo fails only in the job |
| Three speeds as words | The model has no field for a rate | A percentage that the model can't keep |
| The queue, counter and task of the runs | #126 already handles restarts, lost answers and cancels | A new worker, ruled out by the answer |
| One case at a time, after the runs | Keeps the capacity of people and judges | Parallel requests |

## Read in the code

- The judge operation shows the pattern: workload identity, one-time permit bound to the request, fixed refusal codes and no content in telemetry.
- The run store already takes a second kind of record: the tries of simulated callers. Its queries name their record type, so an older image ignores a new one.
- The save of a dataset checks role, archive, newer version, size and the clips. The job needs no second check.
- A clip can be saved for 20 hours after its upload, and the clean-up deletes unused ones within 24 hours.
- Models refuse unknown fields, so an older image can't read a version with the new mark.

## Not confirmed

No environment has the model yet, so these are assumptions. The runbook lists them for the first use:

- Chat completions with sound work for `gpt-audio-1.5` in Azure as in the quickstart for `gpt-audio`. The quickstart doesn't name 1.5.
- One request of 3,000 characters is answered within 180 seconds. If not, the job fails, and the length per request is a constant that can be lowered.
- The model keeps to speed and accent, and writes numbers in the transcript as in the text.
- The ingress ends a call after 240 seconds. This comes from answers in Microsoft's forum.
