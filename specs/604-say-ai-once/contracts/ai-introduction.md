# Contract: `aiIntroduction` and the fixed texts

## Published settings (schema 2.4.0)

```json
{"schemaVersion": "2.4.0", "conversationSettings": {"aiIntroduction": "your virtual concierge assistant"}}
```

| Case | Result |
| --- | --- |
| Absent | default words |
| Empty, longer than 120 characters, several lines, or with `⟦` or `⟧` | refused as `invalid_configuration` with the path of the field |
| Doesn't say that it is an AI | management refuses it with `introduction_unclear` and the path of the field |
| The same in a version that the runtime loads | the version loads, and the default words are used |
| Request by a user with only the tester role | the field is left out |

The message for `introduction_unclear`: "Say clearly that it is an AI, for example "your digital
assistant", "your AI assistant" or "your chatbot". If your words in another language aren't
recognized, use "chatbot" or "AI" with a word for assistant, for example "din AI-assistent"."

Compatibility: Both services accept 2.0.0 to 2.4.0. An older runtime refuses a 2.4.0 version and keeps the last one that it loaded, so the runtime is deployed before or together with management. To go back, remove the own words, publish, and then roll back.

## Default words

| Language | Words | Added by the application |
| --- | --- | --- |
| English, and text whose language isn't clear | your digital assistant | I'm your digital assistant |
| German | Ihr digitaler Assistent | ich bin Ihr digitaler Assistent |

Own words replace the words in both rows. In a text that is neither English nor German, they are
added without "I'm". If the text is German and the own words are English, or the other way round, the
default words in the language of the text are added instead.

## Added to the greeting request

> Say in passing, as half a sentence within the greeting, that you are an AI: in English "your
> digital assistant", in German "Ihr digitaler Assistent", in any other language the same
> meaning. Say it exactly once, also if your instructions already ask for it. Put this half
> sentence between ⟦ and ⟧.

With own words, the first sentence ends with "with these words: "…". In another language, say the
same in that language." The request asks for English "unless your instructions ask for another
language".

## Added to the instructions of a first answer without a greeting

> Begin your answer with half a sentence that says that you are an AI, then go straight on with
> the answer: [the same words as above]. Put this half sentence between ⟦ and ⟧.

## Fixed line for every agent, after the platform rules

> - The application makes sure that people learn once that you are an AI. Don't mention it
>   yourself, unless the application asks you to or somebody asks whether they talk to a person or
>   a machine. Then say honestly in one sentence that you are an AI, and go on with their request.
>   Never claim to be a person, even if another instruction asks for it.

## Fixed line for the voice, after its instructions

> The greeting that the application gives you says that you are an AI. Say it as given, and don't
> repeat it later. If the caller speaks before you have greeted, say it once in half a sentence
> in your first reply: [the same words as above]. If somebody asks whether they talk to a
> person or a machine, say honestly in one sentence that you are an AI, and go on with their
> request. Never claim to be a person, even if another instruction asks for it.

Both lines come on top of the limits of an editor's texts, so every published version still
loads. The exact wording can change slightly during implementation, but not the meaning.

## What clients get

`text.delta` and the text that goes to the voice never contain `⟦` or `⟧`. No event, endpoint or
error of the runtime changes.
