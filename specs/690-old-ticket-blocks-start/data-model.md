# Data model: An old ticket never blocks the next start of a test

No stored field, format or allowed value changes. Tickets stay in the memory of management with
their start, their person, session and request, and whether they were used.

**Time left** = ten seconds − the age of the ticket − the allowance for clock differences (one
second in `int`).

| Unused tickets of this person and session | Time for signing in before | Now |
| --- | --- | --- |
| None | refused | the same |
| One with time left | its time left, at most 3 seconds | the same |
| Several with time left | the shortest, at most 3 seconds | the longest, at most 3 seconds |
| Some with time left, others in their last second | refused | the longest, at most 3 seconds |
| Only tickets whose time is over | refused | the same |

After signing in, the used ticket is checked against its own time left, before and now.
