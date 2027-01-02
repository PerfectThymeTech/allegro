# Contract: the load of the runtime in the log

The runtime writes `runtime.load` every 30 seconds while at least one of its five places is in use.

| Field | Value |
| --- | --- |
| `conversations` | Places in use when the line is written. A simulated call has two. |
| `processor_percent` | The app's processor time in the last 30 seconds. 100 is all that it may use, or one whole processor if the limit is unknown. At most 600. |
| `processor_limit_known` | Whether the app could read its limit. |
| `memory_mib` | The app's memory in MiB. Left out if the system doesn't tell it. |
| `longest_delay_seconds` | How late the event loop was at most in the last 30 seconds. At most 600. |

The shared fields of every log entry stay, such as the time and the service. The line has no content
and no ID of a person, conversation, run or technical caller. A short conversation between two lines
leaves none.

Compatibility: A new entry. No existing entry, field or alert changes, and nothing in the app reads it.
