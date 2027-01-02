# Data model: One slow read of the stored state doesn't end a running call

Nothing stored changes. In the memory of the runtime, the state that the sound checks already keep
for half a second becomes the **last confirmed state**:

| Field | Content |
| --- | --- |
| State | the newest successful read or own write |
| Time | when that read or write began, on the runtime's monotonic clock |
| Count of own writes | as today: tells whether a write has begun since |

It counts for 5 seconds and is replaced by the next success. The check once per second also knows, for
its own call only, the time of its last success and the cause and start of a disturbance.
