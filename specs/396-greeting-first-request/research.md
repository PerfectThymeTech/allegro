# Research: A request during the greeting is answered

## Cause

- `begin_attempt` in `services/admission.py` refuses a second model attempt with
  `work_busy` until the first one is settled.
- Speech or a delegation cancels the greeting task in `api/voice.py`. A request
  that was already sent runs on in the background and is settled when it ends, or
  60 seconds after its start.
- The caller's request asks for the place at once. `work_busy` ends only that
  work item, so the caller hears the failure line and the call goes on.

A throwaway test outside the repository held the greeting's request, sent speech
and a delegation, and recorded `work_busy` after 8 ms and the failure line.

## Can the greeting's request be cancelled safely?

No, once it was sent.

- Microsoft documents that
  [only responses created with `background` set to true can be cancelled](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/cancel-response).
  The greeting's request doesn't set it, and the runtime gets the response's ID
  only with the finished reply.
- Closing the connection isn't a confirmation. The runtime therefore already
  counts such a request until its 60-second limit.

Before it was sent, nothing runs at the provider. `_settle_unsent` already gives
the place back at once.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Start the greeting in background mode to make it cancellable | Changes the greeting, which the decisions in the issue rule out, and [background mode requires `store=true`](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/responses), while the greeting's request uses `store=False` |
| Close the connection and give the place back | Two requests could run at once |
| Retry on `work_busy` | Would also wait for other work of the caller (FR-005), and needs a retry interval |
| Wait in `services/admission.py` | It serves every kind of request and doesn't know which one is the greeting's |
| Wait for all background requests (`drained()`) | Would also wait for the caller's own earlier requests (FR-005) |
| Hold back the delegation in `api/voice.py` | The remarks and the budget start when the delegation is accepted |

## Trial of the design

A throwaway copy outside the repository had the event and the wait. The same
script ran on the current code and on the copy:

| Scenario | Current code | With the wait |
| --- | --- | --- |
| 1, the greeting's request ends in time | `work_busy`, failure line | remark, then the answer |
| 2, it doesn't end, budget shortened to 1 second | `work_busy`, failure line | remark, then one failure line with `work_deadline_exceeded` |
| 3, it wasn't sent yet | answer | answer |

Scenario 4 wasn't part of the script. The trial isn't the test of T001 and
nothing of it is in this branch. With the wait in place, the voice contract
tests, all integration tests and the conversation unit tests also passed
(886 passed). The limit to voice sessions was added after that run; the three
scenarios passed again with it.

## Limits that stay

- Text conversations: when the greeting misses its deadline, its request may
  still run, and the first text request can still get `work_busy`. That is out
  of scope here.
- A greeting's request without a clear result can hold its place for up to 60
  seconds, longer than the caller's 30-second budget.
- How often the fault happens on `int` is unknown.
