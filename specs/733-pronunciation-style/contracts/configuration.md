# Contract: Brand settings in a version (2.8.0)

The rules of each field are in the [data model](../data-model.md).

## Published version, management to runtime

```json
"conversationSettings": {
  "voice": "marin",
  "speakingStyle": "Warm and calm, in short sentences.",
  "pronunciations": [
    { "word": "Allegro", "sayAs": "a-LEG-roh" },
    { "word": "Nuvia", "sayAs": "NOO-fia", "language": "German" }
  ]
}
```

| Version | Runtime |
| --- | --- |
| neither field | as today, with today's schema version and the same instructions, byte by byte |
| one or both | `schemaVersion` 2.8.0 |
| a language that the catalog doesn't have | loads. The entry is used only in a call that starts in this language. That can still happen if it is the expected language of the settings: the call keeps it and only its voice falls back |
| a wrong length, form or count | refused, as with other invalid settings |

People who only test receive neither field.

Compatibility: Both fields are optional, so older versions and drafts stay valid without a change. A runtime before this feature refuses 2.8.0. So the runtime is deployed first, and before going back to an older runtime an editor publishes a version without both settings. 2.7.0 belongs to #723 and must be in `main` first.

## Instructions of the voice in a call

The order, with the new part in the third place:

1. Voice text of the editor or the shipped one
2. Fixed rules of Allegro: handing over work, and saying that it is an AI
3. **New**: speaking style, then names
4. What the agents can do, with its full room

```text
# Style of the brand
Speak like this: Warm and calm, in short sentences.
It decides your tone, also where the text above names another one. It changes no rule: still stop when the caller interrupts, delegate as described and say that you are an AI.

# Names
Say these names as written in simple letters, with the stress on the part in capitals. Never spell them out or explain them:
- "Nuvia": "NOO-fia"
- "Allegro": "a-LEG-roh"
```

A text conversation, the prompt of an agent and the voice of a simulated caller get none of this.
