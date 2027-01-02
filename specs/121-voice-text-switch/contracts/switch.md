# Contract: Switch between voice and text

Compatibility: Everything is an addition. A client that never sends `switch` and never names a conversation gets exactly the messages of today. An older runtime refuses `switch` as an unknown message, so the runtime is deployed before the console shows the button; an older console never sends it. The link of a record is sent only if the console asks for it.

## Voice socket (browser ↔ console ↔ runtime)

| Direction | Message | Fields | Meaning |
| --- | --- | --- | --- |
| to the runtime | `switch` | none | Save the conversation for text, then end the voice |
| to the browser | `ended` (exists) | new, optional: `conversationId` | Everything that was understood is stored under this id, and the voice has ended with `stopped` |
| to the browser | `switch.failed` | `mayBeKept` (true or false) | The voice goes on. `true`: a write was tried, so the words may be kept. `false`: nothing was written |

`switch` is allowed only for a test that a person runs in Test Lab, never for simulated calls. The
runtime refuses it for every other origin with `switch.failed`. It can't tell an application that
uses the test endpoint from a person, so the console refuses `switch` there. If the call is already
ending, for example after **End**, the switch is refused and nothing is stored.

The runtime saves and compares for at most 4 seconds for each `switch`, and each one has a new id. An id
is sent only on `ended`, never after a failure. Meanwhile the runtime handles every other message as
today, and another `switch` is ignored. If the call ends by itself or with `stop` while it is being saved,
`ended` has no id, or the connection closes without `ended`. The page starts text only after `ended`
with an id, and not if the person chose **End**, left the page or hid it meanwhile, even if the person is
back by then. In every other case it shows the end of today.

The id travels on `ended`, because messages that wait in the queue are dropped when a call ends. The
trial showed this: a separate message before `ended` never arrived.

## Ticket (browser → console)

`POST /v1/console/tickets` takes an optional `conversationId`. It is valid only with `mode: "text"`
and with a `revision`, because the conversation must keep its version. A repeated request with another
`conversationId` is a conflict, as for every other field.

## Who may go on

1. The console takes the person from the signed-in session, never from the request, and signs tenant
   and actor into the permit, as today.
2. The runtime reads the conversation with the key of that person **and** the id. An id of somebody
   else reads exactly like an id that doesn't exist: `conversation_not_found`.
3. The id is random (122 bits). It isn't a secret that gives access; it only names the conversation.
4. One slot for each person: while the voice is open, a text turn gets `manager_busy`.
5. The version is bound to the conversation: the runtime compares the fingerprint of the ticket with
   `policyHash` and refuses another one. The ticket is made as today, so the editor check for a draft
   also runs. No copy of a draft is kept. If a draft was changed during the call, its fingerprint
   differs and text can't go on. The voice has ended by then, and the page says why.

## Link of a record (console → runtime)

`GET /v1/conversation-records/{id}` sends `linkedId` only if the request has the preference
`linked-record` in `Prefer` and the entry has a link. Without the preference the answer is the one of
today, because an older console refuses unknown fields. The list never sends it. The published schema
is [version 1.4.0](conversation-records.openapi.json).

## Log events

`test.switch`, `success` or `failure`, with `text` as mode and the time in
`switch_seconds`. No words, no id of a conversation.
