# Data model: Pronunciation list and speaking style of the brand

Both are optional fields of `conversationSettings` in a draft and in a version.

| Field | Type | Rules |
| --- | --- | --- |
| `pronunciations` | list of entries, or absent | 1 to 50 entries, and only as many as fit (below). The order is that of the page. |
| `pronunciations[].word` | text | 1 to 40 characters, one line, no space at the start or end, no secret |
| `pronunciations[].sayAs` | text | 1 to 60 characters, the same rules |
| `pronunciations[].language` | name of a language, or absent | the same form as `expectedLanguage`. Absent means all languages. |
| `speakingStyle` | text, or absent | 1 to 300 characters, the same rules |

An empty list or text isn't stored: the field is absent. The page removes spaces at the start and end, and
rows in which nothing is written.

## Rules across fields

- A word is listed once for each language and once without one. Capital letters make no difference.
- **Room**: 16,384 − 4,098 (list of the agents) − 1,400 (fixed rules) − 700 (sentences) = 10,186 bytes, less the
  voice text (the editor's or the shipped one) and the style. Each entry takes 112 bytes, or its real size
  plus 12 if that is more. The number of entries that fit is never above 50 or below 0.
- The room is checked only if one of the two fields is set.
- A language that left the catalog stays valid, as with `languageVoices`.

## Refusals

The server sends a code and the place, never the text. The page shows one sentence for it.

| Code | When | Says |
| --- | --- | --- |
| `brand_entry` | a text of an entry is missing, too long or has a line break | which entry, and both lengths |
| `brand_twice` | the same word twice for the same language | which entry |
| `brand_count` | more than 50 entries | the limit |
| `brand_style` | the style is too long or has a line break | the limit |
| `brand_room` | the entries or the style don't fit | that the voice text and both settings share the room |
| the code for a secret that exists | a text looks like a secret | the sentence that exists, without the text |

The number of an entry counts the rows in which something is written.

## What a call uses

`brand_block(settings, language)` returns the text for one call: the style, then the entries of this language
and those without one. If a word has both, the entry of the language wins. If nothing is left, it returns
an empty text.

Integrity: The server checks every rule above before it saves a draft and again before it publishes, also for requests that don't come from the page. The runtime checks form, lengths and count when it loads a version. A version never changes after publishing, so a running call keeps its list and style.

Transition: No stored document changes. A version without the two fields keeps its content, its hash and its schema version. Only a version with at least one of them is written as 2.8.0. The runtime that accepts 2.8.0 is deployed before the console that can write it.
