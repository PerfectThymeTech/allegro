# Contract: who may speak for a simulated caller

`/v1/evaluation/caller-voice` accepts a permit only for one of these technical identities:

| `actorId` | Used by |
| --- | --- |
| `evaluation-voice-caller` | single tries and the first call of a run, as today |
| `evaluation-voice-caller-2` | the second call of a run that holds two at the same time |

Every other check stays: the workload identity of the management app, the signed permit that works
once, and the hash of the caller's text. Each identity has one conversation at a time. Any other
identity is refused with `invalid_test_permit`. Both apps have the same fixed list, and a test
compares them.

Messages, closing codes and the other addresses don't change.

Compatibility: The old identity works as before with every version. A runtime from before this change refuses the second one, so a run with two calls needs the updated runtime. A newer runtime accepts an older management app without any change.
