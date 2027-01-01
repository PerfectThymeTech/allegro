# Data model: After the greeting, the voice waits for the caller

No stored field or format changes, and nothing is converted.

## The greeting on its way to the voice

| Item | Value |
| --- | --- |
| Event | `session.commentary.append` with `delegation_id: null`, as today |
| Each part | the words to read exactly, then the part between `<say>` and `</say>` |
| Last part | also the request to stop and listen, after `</say>` |
| Size | at most 500 bytes for each message, with all words around the part |
| Content | all parts together are the greeting, in order and once, without marks, `<` and `>` |
| History and records | the plain greeting, as today |

## Shipped voice texts

| Text | Counts as shipped | What a session gets |
| --- | --- | --- |
| New shipped text | yes | the text with the words for the voice model in use |
| Replaced text (`2027-01-01.txt`) and earlier ones | yes | the stored text with these words, as today |
| Own text | no | the stored text as it is |

The hashes of all shipped texts are in `SHIPPED_VOICE_HASHES`, the newest last. Runtime and
console have the same newest text.
