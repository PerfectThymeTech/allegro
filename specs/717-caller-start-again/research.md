# Research: A test run starts a call once more when the simulated caller breaks first

## What the code does today

- The app opens the caller's side and Allegro's side of a call as two connections to the runtime.
  Any failure of either one ends the call, and a call that has begun is never repeated.
- A call that finds the runtime full or away goes back to `waiting`. The run takes it again later.
- The runtime logs `test.live.failure` with a cause only if **reading** from the voice service
  fails. If **sending** fails, no entry names the cause; for sound, `test.session` only says
  `unavailable`. This is a probable reason for the missing cause in run 137, but it isn't proven,
  because its log can't show it.

## Trial of the design

The results come from a scratch copy of the code outside the repository, with the stand-ins of the
existing tests. Nothing was measured in `int`.

| Case | With the planned change |
| --- | --- |
| The caller's side breaks at the start, before the greeting | second start, the call finishes, one line in the result |
| It breaks twice | two starts, then an error with `conversation_broke` |
| It breaks after the greeting began | one start, an error |
| Allegro's side breaks, or both in either order | one start, an error |
| The run is cancelled after the first failure | one start, cancelled |
| Sending to the voice service fails twice in one session | one entry, `send` or `send_ws_1011`, without the text of the error |
| Reading fails after a failed send | the entry of today, `read_ws_1011`, follows |
| The app stops after the first failure, and the second start fails too | two starts in all, then an error |
| The app stops while the call runs | one start, `interrupted`, as today |
| The text model ends the call | `cause` is `caller_failed`; a stopped call has no `cause` |

- **Size**: 80 added and 34 removed lines of production code.
- **Existing tests**: those of voice calls, caller runs, single tries, the voice conversation, the
  admission and the caller's side of the runtime passed, and so did mypy and ruff.
- **Found by the trial**: the first idea was to wait one second for a failure or a word of Allegro's
  side. The greeting often begins in that second, and the call then got no second start although
  nobody had spoken when it broke. The confirmed stop replaced it.
- **Found by the analysis**: with one entry per session for sends and reads together, a failed send
  hid the later entry of the failed read with its close code. Now only sends are limited to one.

**Not covered**: a real broken connection, the browser tests and the whole suites. CI runs the
suites.

## Decisions

- **Decision**: put the call back to `waiting`. **Rationale**: the run already handles this state,
  also for a cancel and a restart. **Alternative**: a loop inside the call, rejected, because it
  would need its own rules for both and for the time limit.
- **Decision**: a confirmed stop shows that Allegro's side was healthy. **Rationale**: it uses an
  existing message and its existing time limit. **Alternative**: a fixed waiting time, rejected as
  above.
- **Decision**: store one optional fact. **Rationale**: the limit of two starts must survive a
  restart, and the result must name the call later. **Alternative**: only keep it in memory,
  rejected for both reasons.
- **Decision**: one more field in `evaluation.caller_voice`. **Rationale**: this entry exists only
  for the caller's side, so it says whose side failed. **Alternative**: a new event, rejected, because
  it would repeat the same session.
- **Decision**: name a failed send where every message to the voice service is sent. **Rationale**:
  one place covers sound and text. **Consequence**: the entry can also appear for calls of real
  callers, whose handling doesn't change. **Alternative**: only for simulated callers, rejected,
  because it needs more code and hides the same gap elsewhere.
