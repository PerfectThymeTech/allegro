# Contract: the cause of a failure on the caller's side

## `evaluation.caller_voice`

The runtime writes this entry once for each session of a simulated caller's voice, for calls of a
run and single tries. It gets one field:

| Field | Value |
| --- | --- |
| `cause` | Why this side failed. Left out if it was stopped or reached its time limit. |

| `cause` | Meaning |
| --- | --- |
| `caller_silent` | The caller's voice stayed without sound. |
| `caller_failed` | The text model gave no usable answer; `refusal` says why, as today. |
| `live_connection` | The connection to the voice service broke; `test.live.failure` names how. |
| `browser` | The app's own connection to the runtime ended. |
| `live_start`, `live_unconfirmed`, `model`, `state_store`, `restart`, `cleanup`, `other` | As for `failure` in `test.slot`. |

Only the simulated caller's side writes this entry, so it says whose side failed. Calls of a run
never overlap, so its time shows which `test.live.failure` belongs to it.

## `test.live.failure`

For a session that has begun, `error_code` can also be `send`, or `send_ws_<close code>` if the voice
service closed the connection. `read` and `read_ws_<close code>` stay. A session names a failed send
only once. A failed read is named as today, also after a failed send, so a broken connection can give
two entries. They can appear for every voice call.

Neither entry has words of a call, instructions or text from the voice service.

Compatibility: One optional field and two more codes are added. No existing field, code or alert changes, and a search for the entries of today still finds them.
