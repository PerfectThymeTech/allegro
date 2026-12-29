# Data model: generated speech and variants

## Case (existing, one new field)

| Field | Rule |
| --- | --- |
| `variant` | Optional, only `true`. Only with a clip. Left out for every other case, also for speech from a text case |

A new case copies scenario, turns, expected outcome and expected agent. Its channel is `voice`. It gets its own clip.
Editing a variant keeps the mark. The import of cases refuses the field, as it refuses clips.

## SpeechJob (new record in the container of the runs)

| Field | Rule |
| --- | --- |
| `id`, `number`, `recordType` | `speech-<number>` from the counter of the runs, `evaluation-speech-v1` |
| `kind` | `speech` or `variants` |
| `dataset` | ID and version at the start |
| `voices`, `speeds`, `noises` | Each a list of different fixed values. `speech` has only voices |
| `accent` | Optional, 1 to 200 characters, checked like a simulated caller's |
| `perCase`, `total` | Variants per case, and the number the editor saw: 1 to 200 |
| `clips` | ID, length and digest of the clips made so far, in the order of the new cases |
| `state`, `reason` | See below. A reason is a fixed code and never quotes text |
| who and when | Starter and canceler with ID and name; start, begin and end |
| `settled` | The clips are dealt with and the audit records are written |

The new cases aren't stored in the job. They follow from the dataset version, the choices and their position.
The record expires after 30 days, like a run. Audit records (`evaluation-speech-audit-v1`) hold the action, the ID of
the person, the job, the dataset's ID, the total and the result. They hold no name of a dataset or case, no accent and
no text.

## States

```text
waiting → active → finished            all cases are in one new version
waiting → cancelled                    nothing was made
active  → cancelled or failed          no version, clips deleted at once or by the clean-up
cancelled or failed → finished         another instance was already saving the version
```

Reasons of `failed`: `unusable_answer`, `refused`, `unavailable`, `too_long`, `too_large`, `archived`, `conflict`,
`time_limit` (18 hours), `interrupted`. `refused` means that the runtime didn't accept the request itself.

Integrity: The job changes only on condition of its ETag and under the lock of the runs. The new version is written by one existing batch, so all cases are in it or none. Clips are deleted at once only if the job ended before all of them were made, because then no instance can save the version. If all exist, they stay for the hourly clean-up, which deletes them unless a version uses them. A saved version always wins: the instance that saved it sets the job to finished, keeps who canceled it and writes the audit record of the finish, too. A dataset has at most one open job, checked under the same lock.

Transition: No migration. Cases without `variant` stay valid and keep their form, and the counter goes on. An older image refuses a dataset version with a variant as `unavailable`; other datasets and versions work as before, and its clean-up keeps the clips. It ignores speech jobs, because it reads its own record types only. So once variants are saved, don't go back to an older image, as with the clips of #318.
