# Data model: An honest answer at once, and numbers that are said twice

No stored field or format changes, and nothing is converted.

## The fixed texts for the agents

| Text | Who gets it | Where it stands | What changes |
| --- | --- | --- | --- |
| Fixed line about being an AI | every agent, in calls and in text | after the platform rules | the answer comes in the same answer, also after a greeting that said it |
| Note for a running request in a call | every agent in a call except the goodbye | after all other texts of the agent | when the question about a person counts as answered; the rule for numbers |

- Both are added when an agent runs. No version, draft or conversation stores them.
- Neither counts toward the 36 KiB of a published version.
- The fixed line is the same, byte for byte, in both applications. Only the runtime has the note.

## What counts as the answer about a person

| The voice said before the agent answers | The agent |
| --- | --- |
| nothing, or only that it checks | says once that it is an AI, and answers the rest |
| only a greeting, such as "your digital assistant" | says once that it is an AI, and answers the rest |
| that it is an AI, in reply to this request | answers only the rest |

## How a number is read in a call

| The caller says | The agent uses |
| --- | --- |
| "fifty, five zero" or "fünfzig, fünf null" | 50 |
| "15? No, sorry, I mean fifty, five zero" | only 50 |
| "fifty, five one" | nothing yet: it asks once which number is meant |
| "orders fifty and fifty-one" | 50 and 51, as today |
