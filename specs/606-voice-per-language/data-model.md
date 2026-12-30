# Data model: A fitting voice for each language

## ConversationSettings (published version and draft)

| Field | Form | Absent |
| --- | --- | --- |
| `expectedLanguage` | name of a language, such as `"German"` | English |
| `languageVoices` | object from language to voice id, such as `{"German": "nuri"}`, 1 to 20 entries | no voice for a single language |

- The name of a language matches `^[A-Z][a-z]{1,31}$`; a voice id has today's form.
- `voice` stays the voice that is used otherwise.
- An empty choice isn't stored: the page leaves out `languageVoices` without an entry, and
  `expectedLanguage` if it is English.

| Management, on publishing | Result |
| --- | --- |
| New or changed entry whose voice isn't in the catalog, or has another language there | refused at `conversationSettings.languageVoices.<language>` |
| New or changed expected language without a voice in the catalog | refused at `conversationSettings.expectedLanguage` |
| Entry or language that the previous version already has | accepted |
| The catalog can't be read | only unchanged entries are accepted |

The runtime checks only the form.

## StartPermit (start of a call)

The permit of a voice call gets an optional `language` with the same form. With text it is refused.

| Language of the call | Voice of the call |
| --- | --- |
| permit, otherwise `expectedLanguage`, otherwise English | permit, otherwise `languageVoices[language]` if the catalog has it, otherwise today's voice |

## Persona (simulated caller)

`language`: optional, the same form. Absent means the expected language of the workflow. The form
offers the languages of the catalog. Stored callers and their versions don't change.

## Record (conversation)

`voice`: optional, the id of the voice that answered. Set when the record of a voice conversation is
created and never changed. Text conversations, older ones and the voice of a simulated caller itself
have none.

Integrity: Management checks every new choice against the catalog before it stores it, and publishes it together with the other settings in one version. A version, a version of a caller and the voice in a record are never changed afterwards. The names have a strict form, so no free text reaches a model or a log.

Transition: Nothing is migrated. Every field is optional and is only written when it has a value, so today's versions, callers and records stay byte for byte the same. The next free schema version is written only with one of the two new settings: 2.4.0 on today's main, or 2.5.0 if #613 merges first. The way back is in the plan under Release and rollback.
