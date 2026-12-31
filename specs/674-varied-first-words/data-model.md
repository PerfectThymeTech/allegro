# Data model: Allegro's first words react to the caller

No stored field, format, limit or message changes. Nothing that is stored is rewritten.

## Which voice text a call gets

| Stored in the version | Text for the voice |
| --- | --- |
| Nothing | The new default |
| An exact copy of an earlier default | That copy, as before |
| An editor's own text | That text, as before |
| Nothing any more, after "Restore default" and publishing | The new default |

A call that is running keeps the text it started with.

## What an agent gets after its instructions

| Conversation | Notes for a step, in this order |
| --- | --- |
| Call | Request about being an AI (first answer only), `ALREADY_SAID`, then `PASSED_ON` or `ANSWER_NOW` as today |
| Call, Goodbye agent | As today |
| Text | As today |

These notes aren't stored and don't count toward the size limit of a published version.

## Written words of a call

| Arrives | Written |
| --- | --- |
| "[lip smack] Lemme check that." | "Lemme check that." |
| "[lip ", then "smack] Lemme" | Nothing, then "Lemme" |
| "Okay. [Sighs] Let's see." | "Okay. Let's see." |
| "[inaudible] order" | "[inaudible] order" |
| "[cough]" from the caller alone | Nothing. It isn't a request, and earlier words stay. |

Conversations that are already stored keep their marks.
