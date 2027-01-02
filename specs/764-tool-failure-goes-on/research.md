# Research: A tool that fails doesn't end the conversation

## Trial of the design

The results come from a scratch copy outside the repository, with the real conversation code and
client, a test clock, and doubles for the model and the console. Nothing was measured in `int`, except
the times that the maintainer named for Q1.

| Case | Result with the planned fix |
| --- | --- |
| Time limit, error, unknown outcome, unexpected error, by text and by voice | The agent gets the fixed text and answers. No word of the error reaches it |
| Two calls that never answer, by text and by voice | They get 10 and 5 seconds, then the agent answers without tools |
| The same failing call three times | Made twice |
| Up to six different failing calls in one answer | Text makes three, voice after a handover two. The last step answers |
| A tool that only reads fails three times in a row | Each call is sent, and each attempt is closed as no answer |
| A changing tool fails, then two more calls | One call is sent, the later two are refused |
| A call is interrupted, then the same tool is called twice | Tool that only reads: both calls work. Without closing the interrupted call, both were refused. Changing tool: both are refused |

In `test_conversation.py` and `test_console_tools.py`, 188 tests passed and 13 failed, all of them
cases that the plan changes on purpose. In `test_tool_status.py`, 4 passed and 2 failed, also planned.

**Not covered**: the whole of `test_voice_endpoint.py`, which is too slow in the trial environment, also
without the change; a failing store while an attempt is closed; the end of a session in that moment.
The tasks cover the last two with tests, and CI runs everything.

## Decisions

**D1: All tools, not only those of the console.** The fault is the same for every tool, and Q2 asks for
it. One way for all is also less code.

**D2: The client decides about closing, by the published version.** Only it knows whether a request was
sent. The model and the console can't change the answer to whether a tool only reads.

**D3: Closing runs beside the answer.** Rejected: waiting for the store before the agent goes on. If the
store is slow, that takes the seconds that Q1 keeps free.

**D4: No tools in the last step.** Rejected: withholding them only after a failure. A tool could then
fail for the first time in the last step and still end the conversation. A call there never led to
an answer, so nothing that worked is lost.

**D5: Fixed limits in the code.** The issue names them and asks for no setting.

**D6: The time of a call goes through the existing deadline.** Rejected: a second timer around the call.
Client and console already respect the deadline, and two timers could disagree about the outcome.

**D7: The regression gets a new test file.** Its evidence holds only while the file stays as it was when
it failed, and the fix changes the existing files. It uses the real client, because a double for the
client couldn't show that a later call is refused.
