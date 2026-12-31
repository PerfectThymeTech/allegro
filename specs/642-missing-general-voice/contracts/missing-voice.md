# Contract: A voice that is no longer offered

The rules of each value are in the [data model](../data-model.md).

Compatibility: No field, route or schema version changes. Everything that is accepted today stays accepted, and a version whose voice is offered gives the same result. An older runtime still refuses a version whose voice it doesn't have, and an older console still can't read it, so both need this fix before the first voice leaves the list.

## Published version, management to runtime

| `conversationSettings.voice` | Runtime |
| --- | --- |
| offered | as today |
| right form, not offered | loads; text as today, calls as in the data model |
| wrong form | refused, as today |

## Console routes for the settings

| Request | Answer |
| --- | --- |
| `GET` of the active configuration, published voice missing | 200 with the unchanged settings (today 503) |
| Publishing another change, published voice missing | published, voice unchanged |
| Publishing a voice that isn't offered and isn't published | 422 with rule `conversation_voice`, as today |
| Opening a saved draft whose voices or language aren't in the list, or the list is unknown | the draft |
| Saving a draft with a voice that is new in the change and not offered | refused, as today |
| Loading an earlier version whose missing voice isn't the published one | refused, as today |
