# Data

Nothing is stored. All values live in the open page and end with the text test.

## Cue (browser)

| Value | Meaning | Reset |
| --- | --- | --- |
| Waiting messages | For each message without an answer: when it was sent, and whether it was announced | its answer is complete or failed, end |
| Greeting awaited | A text test started and its greeting isn't complete yet | greeting complete or failed, end |
| Counting since | When the oldest waiting message was sent or, if later, when the answer to the message before it ended | next message, end |
| Handover | The agent before and after the newest change in this turn, or none | next message, end |
| Agent | The agent that answers now | end |
| Running tools | IDs of the tools that started and haven't ended, in order | `ended` removes the last one with this ID; next message, end |
| Words shown | The answer has begun, and no tool or handover came after it | a tool starts, another agent takes over, next message, end |
| Announced at | When "Checking" was written for screen readers, or none | 1 second later, end |

"End" is every end of the text test, also when the conversation stays on the page.

The cue shows while a message or the greeting waits and no words are shown. It shows the last running tool,
otherwise the handover, otherwise only dots. A message that waits while another one is answered has no
cue of its own yet. While only the greeting is awaited, there are no seconds.

## Tool running (runtime)

No value is kept. The runtime sends `started` before a call and `ended` after it. If the turn itself ends
during a call, no `ended` follows, and the page resets the running tools.

## Stored conversations

Unchanged. New conversations get no status entries of agents in text. Entries from before stay valid.
