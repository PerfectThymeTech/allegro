# Data

No stored field, format or table changes. The meaning of one existing value grows:

| Record of an answer in a voice call | Before | After |
| --- | --- | --- |
| Delivered | Every part that was sent | Every part that was sent, if words of the voice model followed the first one |
| `not_delivered` | The parts that an interruption dropped | Also the whole answer, if nobody heard its first part |

Records from before stay as they are.

In memory only, per call: the time of the last line of the application and how many lines are
unspoken, the time of the caller's last words, who spoke first after an answer was sent, and
the newest request. They end with the call.

The log event `test.delivery` has an outcome and a reason from a closed list, and no words.
