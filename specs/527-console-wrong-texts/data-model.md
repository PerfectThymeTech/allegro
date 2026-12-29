# Data model: Try a new simulated caller, and correct six wrong texts in Console v2

No stored field, format, period or request changes. The console uses existing values
differently:

| Value | From | Used for |
| --- | --- | --- |
| Caller of the panel | The selected caller, sent with the event | What "Last conversation" is about |
| Number of text callers | The stored callers, read after each save and archive | The card **Run** |
| Tree of an answer | The message, made on each read and never stored | Formatted text of an agent in a text conversation |
| Passed and counted | The results of a run, without conversations that have no verdict | "N of M passed" and the pass rate, everywhere |
| Advisory failure | The first advisory judge that failed the conversation, with its reason | Rows marked "advisory" |
| Names for a tested draft | The live version at the time of the read | Agents, communities and tools on Conversations |

## Rules

- Counted is the number of conversations that ended and have a judge that can block a
  release. An error counts there, and as not passed. When the number is 0, no percentage and no "0 of N passed" shows.
- An advisory failure never changes the standing of a conversation, a count or the verdict.
- The limits of a tree are those of `services/formatted_text.py` today. Beyond them there is
  no tree and the plain text stays.
