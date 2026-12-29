# Data model: A voice request with missing words is always marked as partial

No stored field, format or allowed value changes. `delivery` of a caller entry already
allows `transcribed` and `partial`. In the runtime's memory, a voice call also lists the
recorded caller entries that no handled request has taken yet. Each handled request takes its
entries out of the list, and the end of the call empties it.

| When the wait ends | Before | Now |
| --- | --- | --- |
| Transcript has caught up | no mark | the same |
| Not caught up, the caller's words are still open | those words are partial | the same |
| Not caught up, the words were recorded because the voice model spoke | no mark | the last entry of the request is partial |
| Not caught up, some words recorded and the last ones still open | the open words are partial | the same |
| Not caught up, no word since the words of the last handled request | no mark | the same |
| Not caught up, the entry was condensed | no mark | the same |
