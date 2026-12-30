# Data

No stored field, format or table changes. Published versions keep their texts.

| What | Before | After |
| --- | --- | --- |
| `progress` message in a voice call | State and words from the agent | Always `still_working`, with a fixed text of the runtime. Same fields |
| `progress` message in a text conversation | State and words from the agent | The same |
| Shared history of a voice call | Reports with a final or waiting state | No reports. The question or the answer is there, as before |
| Log event `test.progress` in a voice call | Reports and the failure sentence | Only the failure sentence |
| Log event `test.wait` | Remarks and the time of the first one | The same fields, with other normal values |

In memory only, per request: the last status line, how many there were, and how many
remarks the caller has got. They end with the request.
