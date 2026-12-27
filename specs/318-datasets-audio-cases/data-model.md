# Data: Console v2 · Datasets: audio cases

## Case.clip

A case of [#119](../119-evaluation-foundation/spec.md#key-entities) gets one optional field:

| Field | Value |
| --- | --- |
| `Clip.id` | `clip-` and 32 hexadecimal digits, made by the server at random |
| `Clip.durationMs` | Whole milliseconds, 1 to 600,000 |
| `Clip.digest` | SHA-256 of the file, 64 hexadecimal digits |

- A case without a clip has no `clip` field, so its stored form doesn't change.
- A case with a clip has the channel `voice`. Its `turns` are the transcript, with the same
  limits and secret check as today. The check for secrets skips the three fields above, because
  the server makes them.
- The browser sends only the id. The server reads duration and digest from the stored clip and
  keeps the whole reference in the page's state on the server. `save()` compares it with the
  stored clip and refuses one that differs.

## Stored clip

A blob `clips/<Clip.id>` in the `evaluation` container: the unchanged WAV file, with duration and
digest as metadata. It is written once and never changed. The storage records when.

| Rule for the file | Value |
| --- | --- |
| Format | WAV, format tag PCM, 16 bits, one channel, 8,000, 16,000 or 24,000 Hz |
| Length | More than 0, at most 10 minutes |
| Size | At most 30,000,000 bytes |
| Undamaged | The sizes in the file match its real size |

## Life of a clip

| State | Next |
| --- | --- |
| Uploaded, younger than 20 hours | Can be saved with a case |
| Uploaded, 20 hours or older, in no version | Can't be saved; the editor chooses the file again |
| Older than 22 hours, in no version | The next hourly pass deletes it |
| In any version, also of an archived dataset | Stays |

Integrity: A version is written only after its new clips were found in the storage. Clips that
the latest version already has aren't checked again, so saving works also while the storage is
away. The clean-up asks for the clips of all versions after it has listed the old ones and right
before it deletes. If a part of that answer is missing or damaged, it deletes nothing.

Transition: No migration. Stored versions stay valid and are read as before. An image from before
this change can't read a version with a clip ([limit](plan.md#risk)).

## Run

`Estimate.audioCases` is the number of audio cases left out, over all chosen datasets. A dataset
with only audio cases isn't part of the run, but its cases are counted. The remaining cases keep
their position in the full version, because results refer to it. The limit of 200 applies to the
remaining cases. If none is left, the run is refused with `audio_only` at each dataset that has
only audio cases. An empty dataset and a typed case for voice only are refused as in #126.
