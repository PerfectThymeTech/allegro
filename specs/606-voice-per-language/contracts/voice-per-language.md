# Contract: A voice for each language

The rules of each field are in the [data model](../data-model.md).

## Published version, management to runtime

```json
"conversationSettings": {
  "voice": "marin",
  "expectedLanguage": "German",
  "languageVoices": { "German": "nuri" }
}
```

| Version | Runtime |
| --- | --- |
| neither field | as today, with today's schema version |
| one or both | the next free schema version |
| a voice or language that the catalog doesn't have | loads, and calls fall back |
| a name or id with a wrong form | refused, as with other invalid settings |

People who only test don't receive either field.

## Start of a voice call

`language` is an optional claim of the start permit and an optional field of the request for a test
ticket.

| Case | Answer |
| --- | --- |
| absent | the expected language of the version |
| valid name in a voice permit | wins over the setting, for this call |
| wrong form, or a text permit | the permit is refused, as with an invalid `voice` |
| ticket request with a language that the catalog doesn't have | 422 `invalid_test_request` |
| ticket request, and the catalog can't be read | 503 `test_unavailable` |
| the same request id with another language | refused, as with another voice |

## Instructions for a call that isn't expected in English

| Text | Change |
| --- | --- |
| Voice instructions that a release shipped | "Start in English." becomes "Start in German." |
| Voice rules of the agents that a release shipped | the same |
| Greeting request of the runtime | "in English" becomes "in German" |
| Any text of an author, and everything in a text conversation | none |

For English, all of them are identical to today's.

## Conversation record

The runtime sends `voice` only with `Prefer: call-voice`. It can stand next to the existing value:
`Prefer: turn-latency, call-voice`. Totals and live conversations don't change. The whole contract is
[version 1.3.0](conversation-records.openapi.json); only this field is new.

```json
{"channels": ["voice"], "voice": "nuri"}
```

A missing field means that the voice isn't known, or that it is a text conversation.

Compatibility: Only optional additions, so without a choice every version, permit, instruction and answer stays as it is today, and only the new record has a voice. An older runtime refuses the new schema version (2.6.0): running conversations go on, but every new call and text conversation is refused, because a start needs the live version. It also refuses a permit with a language, ignores the new preference, and can't read records with a voice; so it is updated first, as in the [runbook](../../../docs/runbooks/configuration.md#schema-260-rollout-and-rollback-order). An older console never asks for the voice and never sends a language, but refuses a version or a caller that has one; so the choices are removed before going back.
