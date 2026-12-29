# Data Model: Console v2 · Record and play the voice calls of simulated callers

All new values are optional and left out when missing.

| Record | Field | Meaning |
| --- | --- | --- |
| Run (`evaluation-records`) | `Run.recordings` | 32 hexadecimal digits. The starter chose to record, and the recordings of the run share this ID |
| Call of one caller (`evaluation-records`) | `CallerTry.recordings` | the same for a single call |
| Conversation of a simulated caller in a run, and of a single call | `CallerItem.recording`, `TryItem.recording` | ID of the recording, `r_<recordings>_<32 hexadecimal digits>`. Missing: the call wasn't recorded |
| Recording (Blob storage) | existing metadata | `source` is `simulated_caller` for one call and `quality_run` for a run. `run_id` is `recordings`. `owner_key` belongs to the starter |

The signed claim is in the [contract](contracts/recording-claim.md). In memory, the talk of a call holds the
ID of its recording until it is stored.

What pages get: every reader of a result gets `recording`. Only the starter gets `recordings` as a value of
its own, and only once deleting is possible. The starter's ID is never sent to a page.

Integrity: `recordings` is set only at the start, only for a single voice call or a run on Quality with at least one voice caller, and never changes. `recording` exists only on a spoken conversation, only if its call or run has `recordings`, and contains exactly that ID. The model refuses anything else. `recording` is stored in the same write as the ID of its conversation. The scores, the summary and the verdict never read these fields.

Transition: nothing is migrated. Stored calls and runs stay valid and unchanged; without `recording` they say that the call wasn't recorded. An older console can't read a call or run that has the new values, as described under *Recovery* in the [plan](plan.md). It reads all others.

| State of a call | Recording |
| --- | --- |
| waiting | none |
| running | starts with the answering side. Its ID is stored with the ID of the conversation |
| waiting again, before anyone spoke | `recording` is cleared. The next start gets a new one |
| finished, failed, cancelled | closed by the runtime: complete, incomplete, failed, or never stored |

## Kept and deleted

A recording is deleted 30 days after its start, or earlier by the starter with all others of the call or run.
The result keeps the ID and then says that the recording can no longer be played. The call or run and its
results expire as today and never extend a recording. Playing and deleting are audited as today.
