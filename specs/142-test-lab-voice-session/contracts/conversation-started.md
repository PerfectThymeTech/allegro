# Contract: `conversation.started`

From the text relay in management to the test page, once per text session, after
the runtime names the conversation and before that turn's first text. The server
sends it only with Console v2 on. With v2 off, the stream is what it was before.

```json
{"type": "conversation.started", "sessionId": "console-…", "sequence": 2,
 "generation": 1, "conversationId": "…"}
```

- `conversationId` has the format of the other ids. It is an id, not content.
- The page refuses the message in a voice session, or a second one with another
  id, like any invalid control message.
- Voice sessions don't get it: their conversation id is the `sessionId` in `ready`.

Compatibility: the relay and the page's script ship in the same package. With v2
on, a page that was loaded before the release refuses the unknown message and ends its text
test; a reload fixes it. The runtime's own events don't change.
