# Data model: Calls and their sound stay on time when the database is slower

The stored record keeps its form. In the memory of a copy, the admission service keeps:

| Field | Content | Ends |
| --- | --- | --- |
| Known state | the newest confirmed state, when the store was asked, and when a write ended or a read began | replaced by a newer state; unusable after 5 seconds |
| Read next to the sound | the one running or last read, and when it began | replaced by the next |
| Turn | one lock for all changes of the copy | with the copy |
| Last activity | for each call, when the caller was last active | when the call is forgotten |
| Write of the silence clock | for each call, the running or last write, and when it began | when the call is forgotten |

Integrity: The store stays the only authority. Every write names the version of the record that it
started from, and the store refuses it if the record has changed. A remembered activity only moves the
silence clock later, never a limit of the call, the sign-in or the work. It never changes a call that is
closing or fenced.

Transition: None. Old and new copies read and write the same record side by side.
