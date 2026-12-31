# Data model: Settings stay usable when the chosen voice is no longer offered

No field, type or schema version changes, and nothing stored is rewritten. Only the rules for
existing values change.

## `conversationSettings.voice` (general voice)

| Rule | Today | New |
| --- | --- | --- |
| Form (`VoiceId`) | checked by both applications | unchanged |
| Runtime loads a version whose voice isn't in the list | refused | accepted |
| Console reads or publishes the voice that is already published | refused if it isn't in the list | accepted |
| Console opens, saves or tests a draft whose stored voice isn't in the list | refused | accepted |
| Publishing a voice that isn't in the list and isn't published | refused | unchanged |

The rows for drafts also apply to `languageVoices` and `expectedLanguage`. Their other rules stay
as in feature 606.

## Voice of a call

The first one that applies:

1. the voice picked for this call,
2. the voice in `languageVoices` for the language of the call, if it is offered,
3. `voice`, if it is offered,
4. the default voice of the environment.

The conversation record stores the result, as today.

## States of the general voice on Channels

| State | Card | Notice |
| --- | --- | --- |
| offered | chosen | none |
| not offered, list known | none chosen | names the voice and the default voice |
| list can't be read | read-only, the voice by its id | none |

The state follows from the settings and the list. A voice that returns to the list needs no change.
