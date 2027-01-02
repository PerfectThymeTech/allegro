# Data model: A caller who asks for a moment gets it, also when the voice stays quiet

No stored field, format or allowed value changes. `IdleQuestion` keeps two more things in memory,
for the call only:

| Kept | Content | Forgotten |
| --- | --- | --- |
| The caller's words | For each piece: the number of the GPT-Live connection, the start and end in milliseconds, and the words | At the end of the call |
| When Allegro spoke | For each piece: the number of the GPT-Live connection and the start in milliseconds, without words | At the end of the call |

The caller's last turn isn't kept. It is worked out from both when the silence is decided: the
caller's pieces in the order they were spoken, after the last moment at which Allegro began to speak
before one of them.

`moment` in the log event `test.idle.question` stays true or false. It is now also true when the
caller's last turn asks for a moment.
