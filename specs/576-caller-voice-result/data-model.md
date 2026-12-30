# Data model: The log keeps the result of a simulated caller's side

No stored field, format or allowed value changes. The event `evaluation.caller_voice` keeps
its outcome, reason, number of turns and duration.

| How the call ended | Before | Now |
| --- | --- | --- |
| `stop` or time limit, goodbye arrived | `success`, `stopped` or `time_limit` | the same |
| `stop` or time limit, connection gone or goodbye too slow | `failure`, `failed` | `success`, `stopped` or `time_limit` |
| `stop` or time limit, runtime shut down during the goodbye | `failure`, `disconnected` | `success`, `stopped` or `time_limit` |
| Connection broke without `stop` | `failure`, `disconnected` | the same |
| Voice model or another part failed | `failure`, `failed` | the same |
| Refused before the voice session opened | `failure`, `refused` | the same |
