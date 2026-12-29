# Decisions

| Topic | Decision | Why | Rejected |
| --- | --- | --- | --- |
| How to know that an answer was heard | Words of the voice model after the first part | The maintainer's decision 1. The transcript is the only sign that the runtime gets | The `.appended` acknowledgement: it says only that the text arrived |
| When to send again | When neither side has said a word for 0.5 seconds | The voice model reacts to the caller first and drops what arrives while it starts to speak. The remarks use the same rule | At the caller's last word: the answer can be lost again |
| Late words of the request | Not an interruption when they end before the request's position in the audio | The transcript often arrives after the request | Counting them: the answer would be sent twice |
| A newer request | Ends the attempts at once | The agents see in the history that the answer wasn't heard, and answer both | Sending both answers |
| Time limit of the work | The 2 seconds for the first word may pass it, a second attempt may not start after it | Cutting the check short would record a heard answer as not delivered | Stopping at the limit |
| Wait before the answer | The voice model's own words count too | They would otherwise count as the answer | Only remarks and reports |
| Fixed text | Before the answer, in the same message | A message of its own could be spoken alone or lost | A quiet message, which has no fixed order with the answer |
| Unclear request | The same rules as for an answer | It is the answer to a vague request | Leaving it out: the same loss would stay |

## What the runtime can't know

- Words that follow the answer but belong to something else, for example a reaction to the
  caller, count as the answer.
- Whether GPT-Live follows the new texts. Only the check in `int` shows it.
