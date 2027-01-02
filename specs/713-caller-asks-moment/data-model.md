# Data model: A caller who asks for a moment gets it, also when the voice stays quiet

No stored field, format or allowed value changes. `IdleQuestion` keeps two more things in memory,
for the call only:

| Kept | Content | Starts afresh | Forgotten |
| --- | --- | --- | --- |
| The caller's last turn | The pieces of the caller's words, in the order they arrived | With words that the caller began after Allegro began to speak | At the end of the call |
| When Allegro spoke | For each piece: the number of the GPT-Live connection and the start in milliseconds, without words | With a new turn, for everything before it | At the end of the call |

`moment` in the log event `test.idle.question` stays true or false. It is now also true when the
caller's last turn asks for a moment.
