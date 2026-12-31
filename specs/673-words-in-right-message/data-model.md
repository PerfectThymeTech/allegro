# Data model: Every word stands in the message in which it is heard

No stored field or format changes, and nothing is converted. Only the text of new messages, and
`Stretch.words` with it, can differ from today.

| Stored value | Rule |
| --- | --- |
| `Message.text` | The words heard in the message. Messages without any words aren't stored, as today |
| `Stretch.words` | The number of words of `Message.text` before the stretch, never more than the text has |

## During a call, only in memory

| Value | Meaning |
| --- | --- |
| Piece: text, start, end | One `transcript.delta`; the times are seconds on the clock of the voice |
| Phrase: pieces, arrival of the first and of the newest, "next agent" | Pieces without a gap of 0.3 seconds |

## Where a phrase goes

| It is | Event | Result |
| --- | --- | --- |
| New | the current sound has no words yet | joins the open message |
| New | otherwise | waits |
| Waiting | sound starts after a pause of 0.3 seconds, and the words before were heard | joins the message of that sound |
| Waiting | sound goes on 0.5 seconds beyond the words before | joins the same message |
| Waiting, next agent, no pause | sound reaches its start | the message closes, and it starts the new agent's message |
| Waiting | the caller interrupts, and it arrived before the sound stopped | forgotten |
| Waiting | no sound within one second | dropped |
| In a message | the sound breaks off before some of its pieces start | those pieces are removed |
