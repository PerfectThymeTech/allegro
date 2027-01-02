# Data model: The voice no longer announces a check before its answers

No stored field, format or limit changes, and nothing stored is rewritten.

| Stored in the version | Text for the voice |
| --- | --- |
| Nothing | The new default |
| An earlier shipped text or an editor's own | That text, as before |

`SHIPPED_VOICE_HASHES` gets a seventh entry: the SHA-256 of the new text. The list is part of the
code and isn't stored with a version.
