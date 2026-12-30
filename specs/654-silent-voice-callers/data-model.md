# Data model: Simulated voice callers speak in every turn

One stored value is new: the `reason` of a failed call, in a run or a try, can be
`caller_silent`. No field or format changes.

Integrity: Stored calls keep their reason and ending. A call with the new reason has the state "failed" and no ending, as with every other reason, so it is never scored as passed or failed.

Transition: Nothing is converted. The new console reads all old calls. An older console refuses the unknown reason and can't read calls or runs that have it.

## A turn with words in the runtime

| State | Event | Result |
| --- | --- | --- |
| First attempt sent | sound | heard; silent turns in a row = 0 |
| First attempt sent | dropped | words taken back; the count stays |
| First attempt sent | 4 seconds without sound | second attempt, plain words |
| Second attempt sent | sound | heard; silent turns in a row = 0 |
| Second attempt sent | dropped | words taken back; the count stays |
| Second attempt sent | 4 seconds without sound | silent; silent turns in a row + 1; at 2, the call fails |
| Silent | sound before the next turn | words count as said; the count stays |
| Silent | dropped, or the next turn | words taken back once; the count stays |

## The log event `evaluation.caller_voice`

| Field | Value |
| --- | --- |
| `turns` | as today |
| `second_attempts` | turns that needed the second attempt |
| `silent_turns` | turns without sound after both attempts |
| `longest_start_seconds` | longest time from the words to the first sound; missing without sound |
