# Data model: Allegro says once at the start that it is an AI

## Setting `conversationSettings.aiIntroduction`

| Rule | Value |
| --- | --- |
| Meaning | An editor's own words, for example "your digital assistant" |
| Type | Optional text of one line, 1 to 120 characters, without `⟦`, `⟧` or control characters |
| Absent | The default words apply. Channels never stores an empty text or the default words |
| Content | It has to say it by the word check (FR-002, FR-008) |
| Version | A version with this field has schema `2.4.0`. Without it, the schema stays as it would be today |
| Who gets it | Editors and the runtime. Users with only the tester role don't, as with `announceAgentChanges` |

Integrity: the field is part of the policy hash of a version, like every other setting. Versions without it keep their content, their schema and their hash. Both services refuse a text that breaks the type rules. Management also refuses words that don't say it, and the runtime uses the default words for them.

Transition: nothing is migrated. Existing versions, drafts and stored conversations stay as they are and use the default words. A text conversation that started before the update counts as told, because it already has an answer.

## Whether a conversation has said it

| Channel | Said when | Kept in |
| --- | --- | --- |
| Text | the conversation has a greeting or an answer of an agent, or an agent's words already went out in this request | the stored history, as today, and the running request |
| Voice | sound of the greeting was sent, or a first answer reached the voice, or the transcript of the voice says it | the memory of the call |

| State | Event | Next |
| --- | --- | --- |
| Not said | greeting or first answer with the half sentence goes out | said |
| Not said | wait remark, the fixed line for an unclear request, handover without words, words that never reached the voice | not said |
| Said | interruption, another agent, another language, a new request | said |

A voice call lives in one replica from start to end, so its state needs no storage.
