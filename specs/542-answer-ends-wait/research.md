# Decisions

| Topic | Decision | Why | Rejected |
| --- | --- | --- | --- |
| How to know that an answer was heard | Words of the voice model after the first part | The maintainer's decision 1. The transcript is the only sign that the runtime gets | The `.appended` acknowledgement: it says only that the text arrived |
| Time for the first word of an answer | 4 seconds | In 15 spoken answers in the logs of `int`, the first word came after 0.02 to 1.1 seconds in 13 and after 1.87 and 2.35 seconds in two. 4 seconds leave room above the slowest one | 2 seconds, as for a remark: the answer is sent again just when the voice model starts to speak it |
| Words after these 4 seconds | They count until the second attempt, if the caller hasn't spoken since the answer was sent | The voice model was only slow. After words of the caller, its words are a reaction to the caller | Sending the answer again all the same: the caller hears it twice |
| When to send again | When neither side has said a word for 0.5 seconds | The voice model reacts to the caller first and drops what arrives while it starts to speak. The remarks use the same rule | At the caller's last word: the answer can be lost again |
| Late words of the request | Not an interruption when they end before the request's position in the audio, for the first part and for the later ones | The transcript often arrives after the request | Counting them: the answer would be sent twice, or lose its later parts |
| Who spoke first | Remembered for each attempt where the transcript arrives | Both can speak between two looks of the waiting loop | Comparing the times of the latest words |
| A newer request | Ends the attempts at once | The agents see in the history that the answer wasn't heard, and answer both | Sending both answers |
| Time limit of the work | The 4 seconds for the first word may pass it, a second attempt may not start after it | Cutting the check short would record a heard answer as not delivered | Stopping at the limit, or no limit during the check |
| Wait before the answer | The voice model's own words count too | They would otherwise count as the answer | Only remarks and reports |
| Fixed text | Before the answer, in the same message | A message of its own could be spoken alone or lost | A quiet message, which has no fixed order with the answer |
| Unclear request | The same rules as for an answer | It is the answer to a vague request | Leaving it out: the same loss would stay |

## What the runtime can't know

- Whether a first word is still coming when the 4 seconds are over. Nobody has spoken by then,
  so the second attempt normally follows at once, and only a short moment is left for late
  words. The 4 seconds are the main protection against an answer that is spoken twice.
- Words that follow the answer but belong to something else, for example a reaction to the
  caller, count as the answer.
- Whether GPT-Live follows the new texts. Only the check in `int` shows it.
