# Research: The log keeps the result of a simulated caller's side

The numbers about `int` in the spec come from the issue. The results below come from a
scratch copy outside the repository, with the synthetic models of the tests. Nothing was
measured in `int`.

## Trial of the design

| Case | Before | With the planned fix |
| --- | --- | --- |
| `stop`, connection gone before `ended` | `failure`, `failed` | `success`, `stopped` |
| Time limit, connection gone before `ended` | `failure`, `failed` | `success`, `time_limit` |
| Runtime stops the handler during the goodbye | `failure`, `disconnected` | `success`, `stopped` |
| Goodbye takes longer than one second, after `stop` or the time limit | close code 4502 | close code 1000, `success` |
| Connection breaks without `stop` | not run with this check | `failure`, `disconnected` |
| Closing the voice session fails after `stop` | `failure`, `failed` | `failure`, `failed` |
| Voice model fails, unusable answer, silent console, wrong message | not run with this check | `failure`, `failed` |

With the fix, all 23 tests of the changed test file passed. Without it, the five cases in the first
four rows failed and the other 18 passed.

**Not covered**: the repository check, the other backend tests and a real server. T002 and CI
run the first two. The error while the voice session is closed was only tried here. The
tasks add no test for it, because its handling doesn't change.

## Decisions

**D1: Guard only the goodbye.** Errors before it keep their handling, so real failures
can't be hidden.

Rejected: keeping the result in every `except` branch. That would also log `success` when
the runtime fails to close the voice session.

Rejected: skipping the goodbye if the connection is gone. The connection can break
between the check and the sending.

**D2: Don't change the console.** Waiting for `ended` there would delay the end of each
call, and the runtime would still log a false failure whenever the connection breaks
during the goodbye.

**D3: Close normally after a slow goodbye.** The call ended regularly. Today the console
would get an error for it.
