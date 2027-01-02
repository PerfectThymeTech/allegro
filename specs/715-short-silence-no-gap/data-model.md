# Data model: A short silence before the handover is no gap

Nothing is stored. Two values of a running voice request matter, and both are gone when it ends:

| Value | Before | Now |
| --- | --- | --- |
| Words are missing (`untranscribed`) | the last word ends before the handover | the last word ends more than 1.5 seconds before it; without any word as before |
| Gap in seconds | doesn't exist | from the end of the last word to the handover, 0 to 600, or nothing without words |

Both are set once, at the end of the wait. Words that arrive later change neither, as today. The
entries of the shared history keep their form.
