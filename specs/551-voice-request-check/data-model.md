# Data model: In voice calls, every request with words reaches an agent

No stored field, format or allowed value changes. In the runtime's memory, a request
loses the field that asked for the check (`requires_clarity_check`).

| Voice request after the transcription wait | Before | Now | `test.delegation` |
| --- | --- | --- | --- |
| Has words, the check found them clear | agent runs | agent runs | `ready` |
| Has words, the check found them unclear | "Please clarify your request.", no agent | agent runs | `ready`, before `invalid_input` |
| Has words, transcript hasn't caught up | check, then maybe the agent | agent runs, the history marks the words as partial | `ready` |
| Has no words, or only spaces | "Please clarify your request.", no agent | the same | `invalid_input` |
| Fails before an agent starts, for example because the call ends | no agent | the same | `invalid_input` |

The shared history has the caller's words in every row that has words. The agent's
question or answer is added as the result given to the voice assistant, as today.
