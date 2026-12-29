# Data model: A call stopped after a cancelled greeting ends cleanly

No stored field, format or allowed value changes. An attempt that was noted but
never sent already ends with a reference such as `model-unsent-…`. It now gets
there in two more cases:

| Case | Attempt before | Attempt now |
| --- | --- | --- |
| Cancelled while it is noted, confirmation arrives in time | settled as unsent | the same |
| Cancelled while it is noted, its own time ends before the confirmation (gap A) | open until the session is cleaned up | settled as unsent |
| Noted, not sent, and the stop cancels its settlement (gap B, model requests) | open until the session is cleaned up | settled as unsent |
| The note was never written | none | none; nothing is changed |
| The request may have been sent | open until it has finished | the same |
| The shared record can't be reached within the limit | open; the stop reports `pending` | the same |
| Voice connection | settled only with a receipt or the end of the session | the same |

An attempt is settled as unsent only if the slot belongs to this owner and still
holds the same attempt ID.
