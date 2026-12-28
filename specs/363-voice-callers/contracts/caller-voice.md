# Contract: the caller's voice, its permit and Listen in

## Start permit

- `origin: simulated_caller` is also allowed for `mode: speech`, without `recording`. A permit with
  `callerSha256` and `recording`, also a malformed one, is refused where the permit is verified.
- New optional field `callerSha256`: the SHA-256 of the exact text of `caller` in the first message
  below. Only with `mode: speech` and `origin: simulated_caller`.
- Every start checks it: the new path needs it, and all other paths refuse a permit that has it.
- The caller's side has the actor `evaluation-voice-caller`. Allegro's side has one of the three
  places, as text tries have. The call holds a second place, so that two conversations stay free.

## `WS /v1/evaluation/caller-voice` (runtime)

Only for the management app: `wss`, sub-protocol `caller.simulated.v1`, sign-in as for
`/v1/conversations/voice`. The first message and `turn` have at most 64 KiB and all others at
most 8 KiB. Unknown fields are refused.

| From | Message | Meaning |
| --- | --- | --- |
| App | `start` with `permit`, `caller` | `caller` is a JSON text with `instructions` (1 to 4,096 bytes), `mood`, `language` and `interruptions` (1 to 200 characters each) |
| Runtime | `ready` with `sessionId`, `expiresAt` | the voice session is open |
| App | `turn` with `id`, `heard`, `interrupting` | `heard` is what Allegro said since the last turn: up to 64 texts, together at most 48,000 bytes, more than Allegro can say in ten minutes. It can be empty after silence. One turn at a time |
| Runtime | `turn` with `id`, `next`, `interruptNext` | `next` is `go_on`, `goal_reached`, `gave_up` or `wait`. `interruptNext` is true or false. The sound of the words follows, except for `wait` |
| Runtime | binary sound, `transcript.delta` | frames and fields as in `/v1/conversations/voice`; the speaker is always `assistant`. The voice model sends sound for the whole call, silence included. Only sound with a peak of 256 or more is sent, and at most two seconds of the silence after it, so that a pause in the words keeps its length |
| App | `audio.played`, `ping`, `pong`, `stop` | as in `/v1/conversations/voice` |
| Runtime | `ping`, `pong`, `error`, `ended` | as there. An unusable answer of the model is the error `caller_failed` |

Refusals at the start are those of `/v1/conversations/voice`. A full runtime and a running voice call
both give the busy answer. This side has no limit of silence and never says goodbye. It ends with
`stop`, 10 seconds after the last message from the app, or 10 minutes after its start with the `ended`
code `time_limit`. So the app sends `ping` every 3 seconds. All other conversations keep their limits.
The caller's side does no agent work: its session has no capability client, no delegation update and
no work loop. It ignores a delegation event of the voice model, which causes no model request, no tool
call and no change of agent.
Before a voice session opens, it refuses instructions that don't match `callerSha256`, a permit that was
used or has expired, and a missing or wrong sign-in of the app. The wait for `start` and the number of
open connections are limited, as on the voice path.
The path takes no sound: what the caller hears is only text. Success criteria, background and limits are never sent.
Every log line has codes, counts and durations only.

## `WS /v1/console/caller-calls/{number}/audio` (management app)

Sub-protocol `caller.listen.v1`. The server checks in this order, all before it looks up the number:

1. `wss`, no query and no `Authorization` header
2. exactly one `Origin`, which is the app's own
3. exactly one cookie header with a valid session
4. the editor role or the tester role; one of them is enough

The sign-in is checked again every 5 seconds. That notices a sign-out or an ended session, but not a
withdrawn role.

| Close code | Meaning |
| --- | --- |
| 1000 | the call is over |
| 1008 | one of the checks failed; also later, after a sign-out or when the session has ended |
| 1011 | an error; the call goes on |
| 1013 | five people listen already |
| 4404 | no such running call on this instance |

It sends only binary frames: 20 ms of both sides mixed, PCM 16 bit, 24 kHz, mono. Every message from
the browser closes it.

Compatibility: both paths and the permit field are new. No existing request, answer or permit changes. An older runtime refuses the new permits, so a voice call can't start there. The runtime is deployed first.
