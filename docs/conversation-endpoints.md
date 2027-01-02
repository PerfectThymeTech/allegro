# Conversation endpoints

The backend runtime serves two conversation endpoints, management-only status, record reads,
judging, messages and speech of simulated callers, speech for test cases, and two operational
probes. The conversation endpoints
share one connection contract, so a caller handles errors, limits and settings the same way for
text and voice. Everything else a caller might try (the retired call, provider-callback, drain and
development routes, and the earlier `/v1/internal/test-sessions` WebSocket) is not found.

| Purpose | Method and path | Transport |
|---------|-----------------|-----------|
| Text turn | `POST /v1/conversations/text` | HTTP request, `text/event-stream` response |
| Voice session | `GET /v1/conversations/voice` (upgrade) | WebSocket, subprotocol `caller.voice.v1` |
| Service status | `GET /v1/status` | HTTP JSON, management workload only |
| [Conversation records](#conversation-record-reads) | `GET /v1/conversation-records`, `/{id}`, `/aggregates`, `/live` under that base | HTTP JSON, management workload only |
| [Judge a test conversation](#judge-a-test-conversation) | `POST /v1/evaluation/judge` | HTTP JSON, management workload and a permit for judging |
| [Judge how the agent sounds](#judge-how-the-agent-sounds) | `POST /v1/evaluation/listen` | HTTP, JSON and sound, management workload and a permit for listening; only with a speech model |
| [Write a caller's message](#write-the-next-message-of-a-simulated-caller) | `POST /v1/evaluation/caller-turn` | HTTP JSON, management workload and a permit for callers |
| [Write a caller](#write-a-simulated-caller-from-a-conversation) | `POST /v1/evaluation/written-caller` | HTTP JSON, management workload and a permit for callers |
| [Review a prompt](#review-a-prompt) | `POST /v1/evaluation/prompt-review` | HTTP JSON, management workload and a permit for callers |
| [Speak as a caller](#speak-as-a-simulated-caller) | `GET /v1/evaluation/caller-voice` (upgrade) | WebSocket, subprotocol `caller.simulated.v1`, management workload and a permit for the caller's side |
| [Speak a test case](#speak-a-test-case) | `POST /v1/evaluation/speech` | HTTP JSON request, `audio/pcm` response, management workload and a permit for speech. Only with the speech model |
| Liveness and readiness | `GET /healthz`, `GET /readyz` | HTTP, operational only |

Both conversation endpoints require TLS, accept no query string and are reached by the
management console, which relays the browser session; browsers never hold the workload credential
or call the backend directly.

```mermaid
sequenceDiagram
    participant B as Browser
    participant M as Management console
    participant R as Backend runtime
    participant H as History store
    participant P as Model provider

    Note over B,P: Text turn (one request is one turn and one slot)
    B->>M: message
    M->>M: sign single-use start permit (text)
    M->>R: POST /v1/conversations/text (Authorization, permit in body)
    R->>R: verify workload and permit, take one slot
    R->>H: load owner's conversation when conversationId is set
    R->>P: stream model steps (agents hand over within the turn)
    R-->>M: event conversation, agent.changed*, text.delta, text.completed
    R->>H: save the shared history (etag-conditioned, item expiry)
    R->>R: verified cleanup, release slot
    M-->>B: streamed reply

    Note over B,P: Voice session (speech only, nothing stored)
    B->>M: open voice session
    M->>R: upgrade /v1/conversations/voice (Authorization, caller.voice.v1)
    M->>R: authenticate (signed permit, optional settings)
    R->>R: verify, take one slot
    R-->>M: ready, audio.credit
    M->>R: audio frames
    R->>P: one live audio session for the whole call
    R-->>M: audio frames, transcript.delta
    M->>R: stop
    R->>R: closure confirmed, release slot
    R-->>M: ended, close 1000
```

## Shared connection contract

- **Workload credential.** The caller sends its Entra workload token in `Authorization: Bearer
  ...`. The backend verifies it before reading the body or accepting a WebSocket.
- **Start permit.** The management console signs a short-lived, single-use RS256 permit per turn
  or per voice session. It carries the manager identity, the mode (`text` or `speech`) and the
  admission deadline, and is valid for at most 30 seconds. A text request carries it in the JSON
  body; a voice session sends it in the first WebSocket message. A permit of the other mode is
  refused with `forbidden` and reason `mode_mismatch`. A text permit of an evaluation run also
  carries `origin: "quality_run"`, and one of a simulated caller `origin: "simulated_caller"`.
  The origin marks the conversation record and gives no rights. A voice permit may only carry
  `simulated_caller`, for the live version's side of a spoken simulated call. This side may ask for
  a [recording](#test-recordings-v1). Any other value or `null` makes the permit invalid. A voice permit of
  Test Lab may carry `voice`, a voice of the catalog, which this one session uses instead of the
  voice of the published revision. An unknown voice, `null` or the field in a text permit makes the
  permit invalid. `settings` stays reserved and doesn't accept a voice.
- **Language of the call.** A voice permit may carry `language`, the English name of a language such
  as `German`, which this one call starts in instead of the expected language of the published
  revision (`expectedLanguage`, otherwise English). It chooses the voice for that language and the
  language of the greeting; `voice` still wins. The runtime checks only the form of the name
  (`^[A-Z][a-z]{1,31}$`). Another form, `null` or the field in a text permit makes the permit
  invalid.
- **Tested revision.** A permit of Test Lab, or a text permit of an evaluation run on a draft, may carry
  `revision: {"id", "fingerprint"}`, the content that this one session uses instead of the live
  revision. The runtime reads it from management with its own identity
  (`GET /v2/runtime/test-revisions/{id}`) within the ten-second start limit and compares the id and
  the `policyHash` with the permit. If the content can't be read or differs, the start fails with
  `upstream_unavailable`; the live revision never takes its place. The session's content isn't
  cached, so other sessions keep the live revision. A permit of a run carries `origin` and `revision`
  together and is always a text permit. `null` or another shape makes the permit invalid, and a
  request that carries `revision` itself is refused.
  The management endpoint exists only with Console v2. It accepts only the runtime's identity,
  takes no parameters or body, and answers like `GET /v2/runtime/configuration` but with
  `Cache-Control: no-store`. The id names a published revision or the
  [frozen copy of a draft](architecture.md#test-of-a-draft). Any other id and an expired copy are
  `404 test_revision_not_found`; an unreadable or invalid revision is 503 and a slow store 504.
  Traces name the route, never the id.
- **Slots.** Each text request and each voice session takes one admission slot, and a manager has
  at most one in flight. The slot is released only after cleanup has been verified, so a refused
  or failed request never leaves capacity occupied. When all slots are in use the next request
  fails with `capacity_unavailable` and active sessions are untouched.
- **Settings.** The optional `settings` field may be absent, `null` or `{}`. Its settings are
  the booleans `turnTiming` (see [turn timing](#turn-timing)), `requestStatus` (see
  [request status](#request-status)) and `toolStatus` (see [tool status](#tool-status)). Any other
  key or value is refused with `settings_not_supported` before a slot is taken.
- **Limits.** Control messages and the text request body are bounded (8 KiB control frames, a
  16 KiB text request, 4 KiB of user text), a reply is at most 64 KiB, and a conversation's
  retained context is at most 256 KiB. Voice audio frames are at most 1,920 bytes of PCM and flow
  under credits. Violations fail with `limit_exceeded`.
- **Errors.** One vocabulary of eight public codes, each with a fixed `reason` from a closed list.
  Details (store errors, provider bodies, verification details) are never returned. A voice session
  that ended because it expired closes with `session_expired`, whichever part of the runtime notices
  the expiry first.

| Code | HTTP | WebSocket close | Reasons |
|------|------|-----------------|---------|
| `unauthorized` | 401 | 4401 | `permit_invalid`, `permit_expired`, `permit_replayed`, `session_expired` |
| `forbidden` | 403 | 4403 | `mode_mismatch`, `insecure_transport`, `session_terminal`, `session_stale`, `handover_not_allowed` |
| `settings_not_supported` | 422 | 4422 | none |
| `limit_exceeded` | 413 | 4413 | `control_limit`, `frame_limit`, `text_reply_limit`, `conversation_context_limit`, `transcript_limit`, `audio_credit_exhausted`, `sequence_exhausted`, `work_deadline_exceeded`, `work_limit` |
| `capacity_unavailable` | 503 | 4503 | `capacity_unavailable`, `manager_busy`, `work_busy` |
| `invalid_request` | 400 | 4400 | `invalid_message`, `invalid_audio`, `conversation_not_found`, `not_ready` |
| `upstream_unavailable` | 502 | 4502 | `authority_unavailable`, `configuration_unavailable`, `clock_unavailable`, `model_unavailable`, `capability_unavailable`, `history_unavailable`, `runtime_unavailable` |
| `internal_error` | 500 | 4500 | none |

HTTP errors are `{"error": {"code": "...", "reason": "..."}}` (`reason` is omitted when the code
has none). Authentication failures expose only the four `unauthorized` reasons, so a caller
cannot learn why a credential or permit was rejected. The mapping from the backend's internal
codes to these public values is one table in `code/backend/src/caller_runtime/api/connection.py`;
an internal code missing from the table becomes `internal_error` with no reason, and a test fails
when a live code is unmapped.

## Text endpoint

```json
{
  "permit": "<signed start permit>",
  "requestId": "request-1",
  "conversationId": "optional id returned by an earlier turn",
  "text": "user message",
  "settings": {}
}
```

The caller never sends history. A request with a `history` field or any other unknown field fails
with `invalid_request`. `text` must be non-blank and at most 4,096 bytes.

**Open request (greeting).** A request without `text` and without `conversationId` starts a new
conversation whose first reply is the Welcome agent's greeting. The greeting has 4 seconds; if it
is not ready by then, the fixed fallback "Hello and welcome, I'm your digital assistant! How can I
help you today?" is sent instead. The greeting [says once that it is an AI](#introduction-as-an-ai).
It is stored as the conversation's first assistant turn, so a follow-up with
the returned `conversationId` continues after it. A `conversationId` without `text` is
`invalid_request`. A request with `text` and no `conversationId` still starts a conversation
without a greeting, for backward compatibility. The management relay sends the open request
first, so a message typed before the greeting appears is answered right after it.

```mermaid
sequenceDiagram
    participant B as Browser
    participant M as Management relay
    participant R as Runtime
    participant W as Welcome agent (text model)
    B->>M: start (text)
    M->>R: POST open request (no text)
    R->>W: greeting request (4 s)
    W-->>R: greeting text, or timeout
    R->>R: check that the greeting says it is an AI, or add the words
    R-->>M: conversation, text.delta (greeting or fallback), text.completed
    M-->>B: conversation.started (Console v2 only), text.delta, text.completed
    B->>M: text.submit
    M->>R: POST text + conversationId
    R->>R: first answer without a greeting: check it or add the words
    R-->>M: agent.changed*, text.delta*, text.completed
```

A failure before the first event is a plain JSON error with the HTTP status above. Otherwise the
response is `200` with `Content-Type: text/event-stream` and `Cache-Control: no-store`:

```text
event: conversation
data: {"conversationId": "c1"}

event: text.delta
data: {"messageId": "m1", "text": "partial reply"}

event: text.completed
data: {"messageId": "m1", "text": ""}
```

`text.delta` events carry the reply in order; `text.completed` ends the turn and carries an empty
`text`. A failure after the stream has started is one final `event: error` with
`data: {"code": "...", "reason": "..."}`, then the stream ends. One request is one turn.

If no text model answered a message, the stream ends with that `error`, and the person can ask again.
If no model answered the next message either, the conversation ends, and the last event is:

```text
event: ended
data: {"code": "service_unavailable"}
```

An answer starts this count again. Faults of the store, the sign-in or the configuration don't count.
Each replica of the runtime keeps the count in memory, for at most 1000 conversations. If the two
messages reach different replicas, or the runtime restarts in between, the second one gets an `error`
too. Management passes the end on with this code, and Test Lab shows the same sentence as for a call
(see [No model works](#no-model-works)).

Agents write no status lines, because each one would take a request to the model of its own and
delay the answer (feature 660). They don't have the tool `report_progress`, in text as in voice, and
the stream carries no `progress` event. An agent says in its answer what it needs and what failed. If
a stored text of the agent still asks for reports, the runtime adds one line to its platform rules
that there are none. If an agent calls the missing tool anyway, only that turn ends with `error`, and
the conversation goes on with the next message. A turn without tools asks the model once for each
handover and once for the answer.

The stream may also carry `event: agent.changed` (`agentId`, `communityId`) when an agent hands
the request over, and `event: history.condensed` (no fields) when older parts of the conversation
were condensed before the answer. Neither adds a reply; the Test page shows the agent in its
metadata and "Older parts of this conversation were condensed." as a status row. A client that asks
also gets `event: tool.status` while an agent uses a tool (see [tool status](#tool-status)).

The management relay also sends the browser a `text.formatted` message after `text.completed`
when the reply contains Markdown structure: an allowlisted node tree (paragraphs, headings,
lists, quotes, code, tables, emphasis, line breaks and links) that the Test page renders with
`createElement` and `textContent` only. An image arrives as a link with its description, or with its
address if there is none; inside a link it only adds its description to the link's text. A link
keeps its URL only when it is `https:` and shows only its text otherwise. A tree with anything else
keeps the plain-text row.

### Stored history

The backend stores each text conversation under the manager's owner key (see
[text history](runbooks/text-history.md)). Without `conversationId` a new conversation starts and
its id is the first event; with it the turn continues from the stored conversation. This can also be
a call that went on by text (`switch` at the [voice endpoint](#voice-endpoint)): no greeting follows, and a
revision or draft that isn't the one of the call fails like an unknown id.

- An unknown, expired or another manager's `conversationId` fails identically with
  `invalid_request` and reason `conversation_not_found`.
- The stored document holds the conversation's shared history (`historyVersion: 2`, see
  [Shared history](#shared-history)): its entries, the active agent and community, and a pending
  Routing destination. With recording enabled the same save also carries content-free ordering
  and the first successful goodbye. Neither is sent to the caller or model. Later turns still
  chat normally; they cannot mutate the goodbye record even before its final write is visible.
  A completed turn writes history with an etag-conditioned update; a failed turn
  leaves it unchanged. A concurrent update fails with `capacity_unavailable` and reason
  `work_busy`.
- A conversation stored before history version 2 is not read again: the request starts a new
  conversation, whose first event carries the new `conversationId`, with the greeting and then
  the answer.
- The resumed position is checked against the current revision; an agent that is no longer
  allowed starts over at Welcome, which hands over to Routing, with every entry kept.
- If the stored conversation or the new text would exceed the 256 KiB context limit, the request
  fails with `limit_exceeded` and reason `conversation_context_limit`. A document that would
  exceed 512 KiB is condensed before it is saved.
- If the history store cannot be read, the request fails closed with `upstream_unavailable` and
  reason `history_unavailable` and no reply is generated. If it cannot be written after the reply
  streamed, nothing is stored and the stream ends with the same error as its final event.
- Each stored conversation expires 1 day after its last turn in every deployed environment
  (`text_history_ttl` in Terraform); without that setting the runtime's own default is 30 days.
  Expiry is the only deletion path.
- `/readyz` reports `not_ready` with the reason `history_store_unavailable` when the background
  check of the store (about every 10 seconds) is failing or older than 30 seconds.

## Shared history

Every agent of a conversation continues from the same history (feature 007). It holds what
happened, in both modalities, as typed entries, and every model step is built from it; no model
state is stored with the provider. Each entry's content is untrusted and is rendered as
conversation, never as instructions:

| Entry | Model input |
|-------|-------------|
| User text | user message |
| Caller speech | user message `[Caller, spoken] ...` (`[rest not transcribed]` when words were still missing at the end of the transcription wait) |
| Voice assistant speech | assistant message `[Voice assistant, spoken] ...` |
| Agent answer, in text also what it wrote before a tool call or handover | assistant message |
| Voice delegation result | assistant message `[Result given to the voice assistant] ...`, or `[Not delivered] ...` for parts never passed on |
| Tool call and result | function call and its output |
| Handover | the handoff call and its output, `applied` or `refused: <reason>` |
| Progress (final or waiting), only in text conversations stored before feature 660 | assistant message `Status (<state>): ...` |
| Condensed account | user message `[Condensed earlier conversation, untrusted]` and the account |

The history never holds agent instructions, platform rules, global prompts, additions, voice
conversation instructions, delegation updates, tool definitions, credentials or configuration.
In voice it lives for the session and is ordered by session time; in text it is stored as
described above.

**Condensing.** Before each model step, a history above 192 KiB, or one a step could take past
2,048 entries, is condensed: one bounded, tool-free request (at most 2,048 output tokens)
replaces the oldest entries with an account until the history is below 128 KiB. Every handover,
every progress entry and the user's reply to a question or to a waiting update stay verbatim.
In a voice call, words recorded during that request stay verbatim too, in the order of the call.
The client gets `history.condensed`. If condensing fails or cannot get below the limits, the
text conversation ends with `limit_exceeded` and reason `conversation_context_limit`. A voice
call ends with a goodbye instead (`ended_by_server`, see
[Server-side end](#server-side-end)); it also ends that way when the caller's speech brings the
history within 16 KiB of its 256 KiB limit.

## Handovers

Agents hand a request over to each other with SDK handoffs, inside the same work item. The
active agent is offered one handoff per destination the published graph allows, named
`handover_<n>` in the order of the destination names (Routing's further agents and the way back to
the entry agent come after the others):

| Path | From | To | Handoff description |
|------|------|----|---------------------|
| `peer` | An ordinary agent | A colleague it links to in its community, and always the entry agent of its community, also without a link | The colleague's description, or its name; for the entry agent also that it is the choice for a request that fits no other handover |
| `direct` | An ordinary agent | The entry agent of a community its community connects to | What that community does (see below) |
| `routing` | An ordinary agent | Routing, naming a routable community that is neither its own nor connected, or `not sure` (`community_id`) | `Routing can reach:`, and what each of these communities does (see below) |
| `routing` | Routing | The entry agent of an enabled, routable community | That community's routing description; if other agents of it are offered, also that the entry agent is the choice when none of them fits better |
| `routing` | Routing | Any other enabled agent of such a community, also without a link | The agent's description, or its name |
| `lifecycle` | Every ordinary agent and Routing | Goodbye | `Published-policy goodbye` |

When Routing is offered a further agent, the name of the community comes in front of the
description of each agent (`Billing: Refunds and payment plans`), so that it can tell two agents
with the same name apart. The whole description has at most 1,000 characters.

An ordinary agent is told what other communities do in one line for each community (feature 672):

```text
Routing can reach:
Billing: Bills, refunds, orders and deliveries. Agents: Billing Desk: Invoices and payments; Order Status: Where an order is
```

The line has the first 200 characters of the routing description, and the name and the first 100
characters of the description of each enabled agent. If the text would have more than 1,000 characters,
it has 50 characters for each agent, then no agents, and then only 100 or 50 characters of the routing
descriptions. If that is still too long, the text is the one from before the feature:
`Routing can reach: <names>`, or the routing description of the connected community. It ends at 1,000
characters. A community that isn't named there can still be chosen.

The agent chooses `not sure` for a request that it can't handle if it isn't sure which of these
communities can. Routing then chooses among the same communities. The handover is recorded without a
target community.

If the model request would be larger than `CALLER_MAX_INPUT_TOKENS` allows, what other communities do
and the choice `not sure` are left out first: the agent gets the handovers and texts from before feature
672. Routing's further agents are left out from the end of the list while the model request would be
larger than `CALLER_MAX_INPUT_TOKENS` allows; the entry agents and Goodbye always stay. The event
`test.routing.offer` counts the agents left out (see
[monitoring](runbooks/monitoring.md)). Such an agent can be reached only through a link from an
agent of its community. The way back to the entry agent is left out in the same way if no link leads
there; all other handovers of an ordinary agent stay.

Welcome runs no request: it hands over to Routing after the greeting, or as soon as a request
comes first (`lifecycle`). Every handoff the model chooses is checked again when it is applied:
the graph, the agent epoch, the work budget and the step limit. A refused handoff is recorded
with its reason (`refused_graph`, `refused_stale`, `refused_budget`, `refused_step_limit`) and
the requesting agent continues with the output `refused: <reason>`. An applied one ends the
step; the destination runs the next step with the whole history. A chain counts against the
work budget (20 s text, 30 s speech) and the 8-step limit.

Two rules keep agents from passing a request back and forth (feature 659):

- Once an ordinary agent has handed a request over, each further step except Goodbye's is told that
  another agent already had it, not to hand the same part of it back, and to say what it can't do and
  what it can if no other agent clearly fits. Another part of the request may still go back.
- Steps 7 and 8 are kept for the answer. They offer no handover, because the next agent would have no
  step left, and the agent is told to answer now. If the request was handed over before, they offer no
  tool either, and the agent says what it can't do and what it can. If Routing answers there, a
  transfer that isn't finished ends.

So a loop ends with an answer and not with an error. `refused_step_limit` stays as a safety net. There
is no rule about the time: if a model or a tool is so slow that the work budget runs out first, the
caller still gets the error message for failed work.

During a transfer through Routing,
Routing is offered only the enabled agents of the named community. After `not sure` it is offered the
agents of all communities that the agent could have named, but not the agent's own community, a connected
one or Goodbye. In text this pending destination is stored between requests; the conversation's own
community stands for `not sure`. Handovers are quiet unless "Announce agent changes" is
on; the client gets `agent.changed` only.

A handover within a community:

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Runtime
    participant A as First agent
    participant C as Colleague
    B->>R: message
    R->>A: model step (history, A's tools and handoffs)
    A-->>R: handover_0 (colleague)
    R->>R: check graph, epoch, budget and steps, record the handover
    R-->>B: agent.changed
    R->>C: model step (same history, C's tools and handoffs)
    C-->>R: answer
    R-->>B: text.delta, text.completed
```

A direct handover to a connected community:

```mermaid
sequenceDiagram
    participant R as Runtime
    participant A as Billing agent
    participant E as Technical Support entry agent
    R->>A: model step
    A-->>R: handoff to the entry agent (path direct)
    R->>R: check and record
    R->>E: model step with the whole history
    E-->>R: answer, or a handover to a colleague without a reply
```

A transfer through Routing:

```mermaid
sequenceDiagram
    participant R as Runtime
    participant T as Technical Support agent
    participant G as Routing
    participant E as Billing entry agent
    R->>T: model step
    T-->>R: handoff to Routing, community_id billing
    R->>R: check, record, store the pending destination
    R->>G: model step: only Billing's agents are enabled
    G-->>R: handoff to Billing's entry agent
    R->>R: check, record, clear the pending destination
    R->>E: model step with the whole history
    E-->>R: answer
```

## Voice endpoint

The client connects with the subprotocol `caller.voice.v1` (exactly once) and the workload
credential. A refusal before the upgrade is an HTTP denial. After the upgrade, the first message
must arrive within 3 seconds:

```json
{ "type": "authenticate", "permit": "<signed start permit>", "requestId": "request-1", "settings": {} }
```

Admission then has at most 10 seconds. The server answers `ready` (revision, agent, expiry,
bounds and the audio format `pcm16le`, 24 kHz, mono) and starts sending `audio.credit` messages.

| Direction | Messages |
|-----------|----------|
| Client to server (text frames, each with `sequence` and `sessionId`) | `audio.played`, `ping`, `pong`, `stop`, `switch` |
| Client to server (binary frames) | 9-byte header (version, generation, sequence) plus up to 1,920 bytes of PCM |
| Server to client (text frames) | `ready`, `audio.credit`, `transcript.delta`, `agent.changed`, `history.condensed`, `progress`, `command.ack`, `ping`, `pong`, `error`, `ended`, `switch.failed`, and only when asked `turn.timing` and `request.status` |
| Server to client (binary frames) | the same 9-byte header plus up to 960 bytes of PCM |

`switch` asks the runtime to store the call as a text conversation and then to end it. The reason of
the end is `stopped`, as after `stop`, and `ended` then also carries `conversationId`. The same person goes
on with it at the text endpoint, with the same revision. If that fails, `switch.failed` says with
`mayBeKept` whether the words may be stored, and the call goes on. Another `switch` is then possible.
Only one runs at a time. An end that comes first, such as `stop`, a lost connection or the idle limit, wins: the
call ends without `conversationId`. Directly before `ended`, `agent.changed` names the agent that goes on. A
simulated caller can't switch, and the console passes a switch on only with Console v2. See
[From a call to text](architecture.md#from-a-call-to-text).

A call has one GPT-Live session from `ready` to `ended`. An agent change keeps it and its
generation: the runtime sends `agent.changed` with the current generation, and nothing on the
audio path resets. Capture frames and `audio.played` of an older generation that were still on
the wire are dropped; a newer generation than the server's is refused as `stale_generation`.
The management relay applies the same rule. The browser's "Mute input" stops sending capture and
"Mute output" silences playback locally; neither sends a message. There is no interrupt message:
the caller interrupts the voice assistant by speaking.

GPT-Live can write a sound as a mark, such as `[lip smack]` or `[cough]`. The runtime removes these
marks from the words of both speakers, also when one arrives in two pieces, so neither
`transcript.delta` nor the shared history has them. The fixed list is `SOUNDS` in
`domain/sound_marks.py`: English names of mouth, breath and throat sounds, laughter and noise. Any
other text in brackets stays, such as `[inaudible]`. A piece with only a mark counts as no words: it
isn't sent, doesn't interrupt and isn't a request.

Text submission is not part of the voice protocol. Any failure sends one `error` message
(`{"type": "error", "code": "...", "reason": "..."}`) and closes with the matching 4xxx code. A
normal end sends `ended` (`cleanupStatus` is `complete` once the slot is released) and closes
with code 1000. Its `code` says why: `stopped` (the tester stopped), or `inactivity`,
`time_limit` or `ended_by_server` when the service ended the call after a goodbye (see
[Server-side end](#server-side-end)), or `service_unavailable` when
[no model works](#no-model-works). A handled `stop` always gives `stopped`, even if something
else ends or fails at the same moment. Dispose of session audio, transcripts and provider
bodies on close. Only [explicitly requested test audio](#test-recordings-v1) can survive
as a separate recording. It does not persist voice history or resume a session.

The client must send a frame at least every 10 seconds (capture audio, `audio.played`, `ping` or
another control). After 10 seconds without one, the runtime ends the call as a lost browser
connection. The Test page sends capture frames continuously and pings while muted.

### Speaking model and working agents

The model that speaks with the caller (GPT-Live) gets the **voice conversation instructions**
(`conversationSettings.voiceInstructions`, or the shipped default) plus a fixed delegation
suffix and the fixed line about being an AI. It never receives an agent's prompt, platform rules, global prompt or addition; the
working agents get those (see [configuration guide](configuration-guide.md#settings-page)).

- **Greeting.** After `ready` the Welcome agent writes the greeting text (low reasoning effort,
  at most 256 output tokens, no tools). The runtime sends it as `session.commentary.append` with
  `delegation_id: null`, in parts of at most 500 bytes. Each part asks the voice to read the text
  between `<say>` and `</say>` exactly, and the last one then to stop and listen, because the
  caller has the next turn. Such marks, `<` and `>` inside the greeting are removed on the way;
  the history and the records keep the plain text. If no text arrives within 5 seconds the
  runtime stops waiting for it and nothing is spoken late; `session.input` stays empty. If the
  caller speaks or a delegation arrives first, the greeting is skipped. The greeting says once
  that it is an AI ([below](#introduction-as-an-ai)). In both cases a request
  that was already sent keeps the session's one place for model requests until it ends, and the
  caller's request [waits for it](#waits).
- **Delegation scope.** The speaking model only decides whether to delegate. It is told what the
  backend can do: one line per community it may delegate for (its routing description, which
  management requires, cut to 160 characters). With `CALLER_VOICE_DELEGATION_UPDATES=false`
  (the default) this list (at most 4 KiB, headed `Delegation scope for this call:`) follows the
  voice instructions in `session.start`, within the 16 KiB the start allows. With `true`, a
  `Delegation update. This replaces all earlier delegation updates.` text of at most 2,000 bytes
  is sent as `session.instructions.append` (parts of at most 500 bytes) right after
  `session.started` and again after a handover that changes the reachable communities. A list
  that does not fit ends with `- …and more capabilities`, and the model is told to delegate
  other requests too. No agent prompt or user content is included.
- **Quiet update on delegation.** On each `session.delegation.created` the runtime sends a fixed
  instruction as `session.thinking.append` with that delegation id, before backend work starts:
  never read it aloud, don't answer the request, don't guess its result. It has no sentence for
  the caller, because GPT-Live can repeat one. `conversationSettings.quietHandover: false`
  switches it off; a missing value means on.
- **Transcription wait.** A delegation can arrive before the caller's transcript has caught up.
  GPT-Live also hands over only after a short silence, and that silence is no gap: words are
  missing only if the last transcribed word ends more than 1.5 seconds before the delegation's
  offset. A request without any transcribed word misses words until the transcript reaches the
  offset. While words are missing, the runtime waits up to `CALLER_TRANSCRIPTION_WAIT_SECONDS`
  (default 0.5 s, 0 to 2) before the work starts. If they still are, the work starts with what
  is there; the caller's turn is marked `[rest not transcribed]` and the delegation as
  untranscribed. A complete request neither waits nor gets the mark.
- **Spoken parts.** A spoken reply is sent in parts of at most 500 bytes, each after the
  previous part's `.appended` acknowledgement or 2 seconds. Only the rest after a first sentence
  starts without that wait (see below). When the caller speaks (late words of
  the request itself don't count) or a new delegation arrives, the parts not yet sent are dropped
  and summarized in one quiet note (at most 1,500 bytes, at most three parts). A sound of a caller
  who only listens, such as "okay" or "mm-hmm", drops nothing: one or two words from the
  [shared list](../code/contracts/listening_vectors.py) within one second. The first part
  starts with a fixed text: this is the complete answer, so waiting must not be mentioned
  afterwards. Both together stay within 500 bytes. The history, the transcript and the records
  hold the answer without that text.
- **The first sentence at once.** As soon as the first sentence of an answer is complete, the
  runtime gives it to GPT-Live while the agent writes the rest (feature 587). It starts with its
  own fixed text: this is the beginning of the answer and more follows. The rest comes in one go
  when the agent has finished, with a fixed text that says it continues the answer. It waits only
  for GPT-Live's first word, which keeps the order, and not for the acknowledgement of the first
  sentence (issue 675): that one only says that GPT-Live got the text, and it can come late. So
  GPT-Live usually has the rest while it still says the first sentence. An answer
  without a second sentence, or whose first sentence still waits for GPT-Live's own words when the
  agent has finished, is given as a whole, as above. No sentence that was heard is given again;
  only a first part or a rest that nobody heard is sent once more (see below).
  - **A tool or a handover after the first sentence.** A sentence that isn't on its way yet is
    withdrawn. One that is on its way is sent to its end before the tool or the handover starts.
    The history keeps it as the result the caller heard, and a new [wait](#waits) begins. The next
    step gets the sentence as an `assistant` item, followed by a `developer` message with fixed
    text: the caller has heard it, so don't repeat it, and correct it if it turns out to be wrong.
  - **An interruption.** When the caller speaks or a newer request arrives, the rest is dropped and
    summarized in the quiet note, as for spoken parts. The runtime looks for it once more right
    before it writes the rest. After "okay" or "mm-hmm" the rest still
    comes; "stop", "no" and every other word drop it.
  - **A rest that nobody heard.** GPT-Live can drop the rest when the caller makes a sound just as
    it arrives. The runtime therefore watches its words, without holding anything up. If the
    caller was heard after the rest was sent and GPT-Live then says nothing of it for 4 seconds,
    the rest is sent once more, as described below. It isn't after "stop" or another real word, a
    newer request or the end of the call. A rest that stays unheard is recorded as
    `not_delivered`; the first sentence stays in the history as heard. GPT-Live has begun the rest
    when it says more words than the first sentence has, or the first words of the rest, or when it
    speaks again after the end of a sentence and a pause of 0.5 seconds. A pause inside a sentence
    is a breath and doesn't count (issue 675). In doubt the rest counts as heard, so that nothing
    is said twice. When another request already waits as the rest is sent, the runtime doesn't
    watch: that request starts at once.
  - **A failure, the work budget or the end of the call.** Nothing more of the answer is sent. What
    was heard stays in the history, and the failure line follows as usual.

  Conversations by text aren't affected: they still show the answer while it is written.
- **An answer that nobody heard.** GPT-Live drops an answer when the caller speaks just as it
  arrives. The first part therefore counts as spoken only when words of GPT-Live follow it. When
  the caller speaks first (late words of the request itself don't count) or no word comes within
  4 seconds, the runtime sends the part once more, as soon as nobody has said a word for 0.5
  seconds. Words of GPT-Live that come after the 4 seconds but before the second attempt still
  count, unless the caller has spoken since the part was sent: then they are a reaction to the
  caller. These 4 seconds may last past the work budget, so a spoken answer isn't followed by
  the failure line; nothing else gets more time. The part isn't sent again after a newer
  delegation, once the call is ending or at the work budget. An answer that stays unheard is
  recorded as `not_delivered`, so the agents see `[Not delivered]` in the shared history. When the
  first sentence stays unheard, the whole answer isn't given. Each
  case is reported as
  [`test.delivery`](runbooks/monitoring.md#greeting-spoken-parts-and-progress-events).
- **Progress.** Agents don't have `report_progress`, so the caller hears
  no internal steps and a question only once, as the answer (feature 582). When a stored text of
  the agent still asks for reports, the runtime adds one line to its platform rules that there are
  none. If an agent calls the missing tool anyway, only that request fails: the caller hears the
  fixed line below and the call goes on. The runtime itself sends the `progress` message (`state` is always `still_working`) with
  "<agent> is working on it" when an agent starts on a request, also after a handover, and
  "<agent> is using <tool>" right before a tool call, where the tool is the name of the action. A
  line has at most 200 characters; only the name of the agent is shortened, never the tool.
  These lines are only for the console: they aren't spoken, kept in the history or logged, and
  don't move a remark. A request has at most 6, never the same one twice in a row.
  The fixed line "I could not finish that, please try again." is spoken once when the work
  fails. It and "Please clarify your request." are sent like the first part of an answer, with the
  same fixed text, but aren't in the history.

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Runtime
    participant L as GPT-Live
    participant W as Welcome agent (text model)
    participant A as Working agents (text model)
    B->>R: authenticate
    R->>L: session.start (voice instructions, delegation scope unless updates are on)
    L-->>R: session.started
    R->>L: session.instructions.append (delegation update, when updates are on)
    R-->>B: ready
    R->>W: greeting request (5 s)
    W-->>R: greeting text
    R->>R: check that the greeting says it is an AI, or add the words
    R->>L: session.commentary.append (delegation_id null, greeting to read exactly, then listen)
    L-->>B: greeting audio (via runtime)
    R-->>B: agent.changed (Welcome hands over to Routing)
    L-->>R: input transcript, session.delegation.created
    R->>L: session.thinking.append (quiet update)
    R->>R: transcription wait (up to 0.5 s, only while words are missing)
    R->>A: Routing step with the shared history
    A-->>R: handoff to an entry agent
    R-->>B: agent.changed
    R->>L: session.instructions.append (when the reachable communities changed)
    R->>A: entry agent step with the shared history
    A-->>R: first sentence
    R->>R: first answer without a greeting: check that it says it is an AI, or add the words
    R->>L: session.commentary.append (first sentence)
    A-->>R: rest of the answer
    R->>L: session.commentary.append (rest, in parts)
    alt words of GPT-Live follow
        L-->>B: answer audio (via runtime)
    else the caller speaks first, or no word within 4 s
        R->>L: the first part once more, when nobody speaks
    end
```

### Introduction as an AI

Every conversation says once at the start that it is an AI, in voice and text (feature 604). The
[configuration guide](configuration-guide.md#introduction-as-an-ai) has the rule for editors.

- **In the greeting.** The request to the Welcome agent asks for half a sentence and for a mark
  around it. The runtime then checks the text without another model request, removes the marks
  and adds the default words if they are missing. The fixed text fallback has them, too.
- **In the first answer, if there was no greeting.** This is a conversation that starts with a
  question, or a call whose greeting was skipped, late or failed. The first agent gets the same
  request, and the runtime adds missing words directly before the answer, in the same sentence.
  It also does so when the first agent asks a question. Text before a tool call or handover counts
  as the first answer. A wait remark and the runtime's fixed line for an unclear request don't.
- **In the first sentence at once.** In a call, the first sentence of that answer can go out before
  the rest is written. The runtime checks it before that, so it already has the half sentence and no
  marks, and the rest continues right after it. If the voice assistant says it itself before the
  sentence is on its way, the runtime holds the sentence back and gives the whole answer without
  the marked half sentence.
- **Never again.** Once a greeting was heard, even in part, or the voice assistant said it in clear
  words, no agent is asked for it. An answer that the caller never heard doesn't count.
- **When somebody asks.** The voice assistant may answer "Am I talking to a person?" before the
  agent does. In a call, the instructions of each agent step, except the goodbye, therefore say
  that words marked `[Voice assistant, spoken]` in reply to the current request count as said
  (feature 674). If the voice assistant hasn't answered this question, the agent says once that it
  is an AI, together with the rest of its answer. A greeting, or words such as "Sure, I'll check
  that.", don't count as that answer (feature 705). If nothing else was asked, the agent asks
  briefly how it can help. In a text conversation, the agent gives the answer itself.
- **Languages.** The runtime adds the words in English or German, matching the greeting. If it
  can't tell the language, it adds the English words. An editor's own words in the other one of the
  two languages give way to the default words.
- **Same rule everywhere.** Simulated calls and Test Lab use these endpoints, so they get the same
  greeting. Clients never see the marks, and no event changes.

### Waits

While a delegated request is being worked on, the caller hears that the work goes on:

| Time since the delegation | If no answer output yet |
|---------------------------|-------------------------|
| 0 s | the quiet update (thinking, see above) |
| 2.5 s, or 4 s after the last word that GPT-Live said itself, whichever is later | the first spoken remark |
| 5, 6 and 7 s, then always 8 s after the last remark or GPT-Live's last word, whichever is later | another remark, at most 10 per wait |

- **Remarks.** The runtime appends one cue from a closed list as `session.commentary.append` with
  the delegation id, and GPT-Live says it in the language of the conversation. Each cue asks for
  one short sentence, worded differently from earlier remarks, with no results and no promises
  ("Let the caller know you are still working on their request. …"). All open requests of
  a call share one rotation of the cues, and only a remark that was sent moves it on, so the caller
  never hears the same one twice in a row. No caller or model text goes into a cue.
- **Never over words.** A remark that is due while the caller speaks or GPT-Live speaks words
  (a transcript delta in the last 0.5 seconds) waits until both are quiet. Output audio without a
  transcript does not hold it back.
- **Words move the next remark.** Each pause starts after GPT-Live's last word, also when it speaks
  on its own ("Sure, I'm on it") or between two remarks. A remark for another open request counts
  here too, also for the length of the next pause, but not in `test.wait`.
- **An answer never waits for a planned remark.** The answer ends the wait, so a remark that wasn't
  sent yet never comes: the runtime checks this again right before it sends one. A withheld remark
  counts nowhere. A remark that was sent holds the answer as described below. From the first
  sentence of an answer until its last part, no remark is sent, also none for another open request.
- **End.** The wait ends at the answer's first output, which can be its first sentence, when the work fails (the fixed failure line is
  then spoken, never a remark after it), when it is cancelled, at the work budget (30 seconds) and
  when a [server-side end](#server-side-end) begins. If a tool or a handover follows a first
  sentence, a new wait begins for the same request.
- **An answer after other words.** GPT-Live drops an answer that arrives while it starts speaking
  a remark, or says both in one utterance. An answer therefore waits until each remark
  before it and GPT-Live's own words have ended (0.5 seconds without a transcript delta). For a
  remark that stays unspoken, the answer waits 2 seconds after it was sent or, if later, after
  GPT-Live's last words. It never waits more than 8 seconds after the last remark (without one, 8
  seconds in all) or past the work budget. When nothing is being spoken and nothing is still unspoken, it is sent at once.
- **A request during the greeting.** A delegation that arrives while the greeting's model request
  still runs waits until that request has ended, within its own work budget and with the same
  remarks, and is then answered. If the budget runs out first, the caller hears the failure line
  and the call goes on. A greeting request that was not sent yet gives its place back at once.
- **No waiting sound.** Between remarks the caller hears silence, for at most about 8 seconds. A
  sentence in the voice instructions asking GPT-Live for a background sound was tried on int in
  feature 008 and removed: GPT-Live made no audible sound, and a more specific version stopped it
  from hearing the caller. There is no audio file, setting or runtime cue for a sound either.

```mermaid
sequenceDiagram
    autonumber
    participant B as Test page
    participant R as Runtime
    participant W as WaitFeedback
    participant T as Text agents
    participant L as GPT-Live
    L-->>R: delegation.created
    R->>T: work (budget 30 s)
    R->>L: thinking.append(quiet note)
    R->>W: start(delegation)
    W->>L: +2.5 s, or 4 s after its own words: commentary(remark cue 1)
    loop after 5, 6, 7, then 8 s without a word, while no answer
        W->>L: commentary(next remark cue) when nobody is speaking words
    end
    T-->>R: first sentence
    W->>W: end (answer)
    R->>L: commentary(first sentence)
    L-->>R: answer audio
    R-->>B: answer audio and transcript
    T-->>R: rest of the answer
    R->>L: commentary(rest, in parts)
```

The runtime reports each wait as `test.wait` with the end reason (`answer`, `failed`,
`cancelled`, `budget` or `closing`), the number of remarks, `wait_seconds` and
`first_remark_seconds`, without content (see [monitoring](runbooks/monitoring.md#waits)).

### Idle time

A voice call counts idle time only while the caller is expected to respond. The call is
**busy** while a delegation is in flight, audible GPT-Live output arrived in the last 0.5 seconds,
the browser has not yet played all audible output, or a greeting or goodbye is being produced.
Otherwise it is **listening**. GPT-Live streams output audio for the whole call, silence
included, so only output with a sample of at least 256 (of 32 768) counts as speech. The idle
clock (`idleTimeoutSeconds`, 30 to 120 seconds) restarts on caller
speech, each time the call changes from busy to listening, and every 10 seconds while busy. A
long wait or a long answer therefore never ends the call; the idle limit counts from the end of
the answer.

A silent caller is asked first. 3 seconds before the idle limit, the runtime sends GPT-Live a
fixed instruction to ask in one short sentence, in the language of the conversation, whether the
caller is still there. The call stays open and goes on listening:

- **The caller speaks:** the call goes on, and a later silence gets a question of its own. A
  question that still waits to be sent is withheld and not reported.
- **A request is open:** only its [remarks](#waits) are spoken. A question that
  still waits to be sent is withheld, also if the caller's words haven't arrived yet, and a later
  silence gets a question of its own.
- **The caller stays silent for another idle limit,** counted from the end of the question: the
  goodbye follows (see [server-side end](#server-side-end)).

A caller who asked for a moment gets at least 60 seconds of quiet before the question, or the idle
limit if that is longer. Either side can show it, so it also works when the voice stays quiet:

- **The caller's last turn** contains a phrase such as "one moment", "hold on" or "ich muss
  nachsehen". The last turn is everything the caller said since Allegro last spoke, also after a
  pause. A request in the same turn, such as "One moment, could you check my order?", changes
  nothing: the silence after the answer gets the 60 seconds too.
- **Allegro's own answer,** its words since the caller last spoke, contains a phrase such as "take
  your time", "no rush" or "keine Eile".

The short English and German lists are `CALLER_MOMENT_PHRASES` and `MOMENT_PHRASES` in
`services/idle_question.py`. They count whole words only and need no model request. Without a
listed phrase, the question comes at the normal idle limit. Until the question, the runtime renews
the idle limit.

A new turn of the caller without such a phrase ends the moment. Words that the caller begins after
Allegro began to speak are a new turn, also when Allegro interrupted them. Allegro's answers and
requests handed to the agents don't end it. What counts is the order in which both spoke, regardless
of the order in which the transcripts arrive. The pieces are joined as they are, with a space only
after a pause of at least 0.3 seconds. The caller's words that arrive late don't undo what Allegro
said after them. The runtime keeps only the newest words of both and forgets them at the end of the
call.

With a limit of 30 seconds, a silent call therefore ends after about a minute, or after about 90
seconds if the caller asked for a moment, and keeps its place among the parallel calls until then.
If the question can't be sent, the call ends at the same time without it. The limits for the whole
call and the sign-in don't wait for an answer. The runtime reports each question as `test.idle.question`, without content (see
[monitoring](runbooks/monitoring.md)). A text conversation gets no question.

### Server-side end

When the service has to end a voice call, it says goodbye first instead of cutting the call:

| Reason | Starts when | Must end by | `ended` code |
|--------|-------------|-------------|--------------|
| Inactivity | 3 s before the idle limit, while listening, if the caller was already [asked](#idle-time) and hasn't spoken since | idle limit + 15 s, never after the call's time limit | `inactivity` |
| Time limit | 25 s before the call's 10-minute limit | 1 s before the limit | `time_limit` |
| Other | 25 s before the manager's sign-in expires, or the conversation reaches its size limit | 15 s later, and 1 s before the sign-in or call limit | `ended_by_server` |

The runtime moves the slot to `closing`, stops forwarding caller audio (capture is still
credited, so the browser does not stall) and stops taking requests. For the time limit and
`other`, a request still running is cancelled and its late answer is dropped. The Goodbye agent
of the published configuration then writes a goodbye of at most two sentences from the shared
history, with low reasoning effort, no tools and 5 seconds; its note names the reason and, after
a cancelled request, says that the request could not be finished. Without text after 5 seconds,
the runtime sends a fixed guidance instead ("End the call now: thank the caller and say goodbye
in one short sentence, in the language of the conversation.", or a variant naming the cancelled
request). GPT-Live speaks it in the language of the conversation. The goodbye counts as
delivered when its output arrived and the browser has played everything for 0.5 seconds. The
call then closes normally and the client gets `ended` with the code above. If the deadline comes
first, the call ends anyway and the goodbye is recorded as not delivered. The goodbye's
transcript is relayed as an assistant `transcript.delta` and is part of the shared history.

A broken GPT-Live connection, a lost browser and a runtime restart skip the goodbye and end
with `error`. So does a stored state or a sign-in service that gives no successful check for 5 seconds;
a single slow or failed check doesn't end the call (see
[architecture](architecture.md#feature-002-shared-test-runtime)).

```mermaid
sequenceDiagram
    autonumber
    participant B as Test page
    participant M as Management relay
    participant R as Runtime
    participant A as Test authority
    participant G as Goodbye agent (text model)
    participant L as GPT-Live
    opt the caller asked for a moment
        loop 3 s before each idle limit, until 60 s of quiet have passed
            R->>A: renew the idle limit
        end
    end
    opt the caller is silent: 3 s before the idle limit while listening, or after the moment
        R->>A: renew the idle limit
        R->>L: commentary(ask whether the caller is still there)
        L-->>R: question audio
        R-->>M: audio
        M-->>B: audio (the call goes on listening)
    end
    Note over R: 3 s before the next idle limit without a word,<br/>or expiresAt − 25 s
    R->>A: begin_closing(reason, closeBy)
    R->>R: cancel an open wait
    R->>R: stop forwarding caller audio
    R->>R: lifecycle handover → Goodbye (quiet)
    R->>G: write goodbye (reason, history), budget 5 s
    alt goodbye text within 5 s
        G-->>R: goodbye text
        R->>L: commentary.append(goodbye parts)
    else no text after 5 s
        R->>L: commentary.append(fixed goodbye guidance)
    end
    L-->>R: output audio and transcript
    R-->>M: audio
    M-->>B: audio (played, acknowledged)
    Note over R: delivered: output seen and playback drained 0.5 s<br/>or closeBy reached
    R->>L: session.close
    L-->>R: session.closed (or 5 s timeout → local close)
    R->>A: release (verified or released_unconfirmed)
    R-->>M: ended (inactivity | time_limit | ended_by_server | service_unavailable)
    M-->>B: ended → status row
```

#### No model works

If no model of a kind works, the call ends with the code `service_unavailable`. The connection
closes with code 1000 and the reason `service_unavailable`, so a platform that sent the call can
take it back and speak to the caller itself.

| What happened | What the caller hears | What the client gets |
|---------------|-----------------------|----------------------|
| No voice model or no text model works at the start | Nothing | `ended` in the place of `ready`, without `sessionId` and `sequence`, with `cleanupStatus` `pending` |
| Two requests in a row get no answer from a text model | One fixed sentence in the language of the call, within the time limits of a goodbye | `ended`, like every other server-side end |
| The voice connection breaks during the call | Nothing | `ended`, like every other server-side end |
| Two messages in a row of a text conversation get no answer | Not a call | The event `ended` in the place of the second `error` |

A text conversation keeps its history after this end: a later message with the same
`conversationId` goes on with it, as after every other end except a goodbye.

One failed request doesn't end the call. Faults of the store, the sign-in or the configuration
keep their own error codes. The endpoint of the simulated caller also keeps its `error`.

The runtime reports each server-side end as `test.session.end` with the reason, `goodbye`
(`delivered`, `fallback` or `not_delivered`), `cancelled_wait` and `goodbye_seconds`, without
content (see [monitoring](runbooks/monitoring.md)).

## Request status

A voice client can ask when the agents work on a request. The runtime then sends `request.status`
with `state` `started` when it accepts a request, and `ended` when no accepted request is left:
answered, failed or dropped. `state` is its only own field, so the event holds no words of the call
and no ids of agents or requests. It isn't logged.

**Asking.** `{"settings": {"requestStatus": true}}`, once in the voice session's `authenticate`
message. A client that doesn't ask gets no such event. A text request accepts the setting and
sends no event.

**Order.** A second request during the first one sends another `started`, and one `ended` follows
when both are over. A repeated message sends nothing. A call that ends during a request may skip
`ended`: the call's own `ended` or `error` closes the request too.

**Deployment order.** Deploy the runtime before Console v2. An older runtime refuses the setting
with `settings_not_supported`, so a voice test wouldn't start.

## Tools of servers from the console

An editor can add an MCP server in the console and allow its tools (feature 723, from version 2.7.0
of the configuration). The runtime knows such a tool by the `description` that its action has in the
snapshot. All other tools behave as before.

**What the agent gets.** The name, the description and the inputs that the editor allowed, by text
and by voice. They come from the published version, never from the server at the time of the call.
The model takes at most 1,024 characters as the description of a tool, so the rest of a longer one
goes into the description of its inputs. Nothing is cut.

**Text from outside is data.** The description and each result start with a fixed sentence that says
so. The instructions that a server sends about itself never reach an agent.

**When a call gives no result:**

| What happened | What follows |
|---------------|--------------|
| The console refuses the call, for example because the tool has changed or is blocked | The agent hears that there is no result and that it should say so. The turn goes on |
| The inputs don't fit the tool | The same |
| A time limit, or an unknown outcome | The turn ends with an error, as for every other tool |

**Limits.** A result has at most 16,000 characters or 48 KiB. The runtime counts each byte of a
request as one token and refuses a request above `max_input_tokens` with `model_context_limit`. An
environment whose agents use such tools therefore needs a high limit, for example 131,072.

## Tool status

A text client can ask when an agent uses a tool, so that it can show that something is going on
(feature 660). The runtime then sends `tool.status` with exactly two fields:

```text
event: tool.status
data: {"toolId": "order-lookup", "state": "started"}
```

| `state` | Sent when |
|---------|-----------|
| `started` | An agent starts a tool |
| `ended` | The tool is done or has failed |

`toolId` is the same one as in `turn.timing`. The event holds no name, input or result of the tool,
and it is neither logged nor stored.

**Asking.** `{"settings": {"toolStatus": true}}`, in each text request. A client that doesn't ask
gets no such event and the same answer. A voice session accepts the setting and sends no event.

**Order.** `ended` always follows a `started` with the same `toolId`. If a tool fails and that ends
the turn, `ended` comes before the `error`. If the turn itself ends during a tool, for example at its
time limit, no `ended` follows: take the end of the turn as the end of the tool. Today one tool runs
after the other, but a client should accept several at the same time.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runtime
    participant T as Tool
    C->>R: request with toolStatus
    Note over C: a neutral cue starts
    R-->>C: agent.changed
    R-->>C: tool.status started
    R->>T: call
    T-->>R: result
    R-->>C: tool.status ended
    R-->>C: text.delta
    Note over C: the cue ends
    R-->>C: text.completed
```

**Advice for clients with callers.** Show a neutral cue without names of agents or tools, for
example moving dots. Start it when the message is sent, and end it at the first `text.delta`, at an
error or at the end of the stream. `tool.status` and `agent.changed` can bring it back.

**Deployment order.** Deploy the runtime before a client that asks. An older runtime refuses the
setting with `settings_not_supported`.

## Turn timing

A client can ask where the time of each turn went. The runtime then sends one `turn.timing` event
per answered or interrupted turn. The event names agents and tools by id only and never holds what
was said, prompts, tool arguments or results. It has at most 32 phases and 4 KiB; `truncated` says
that entries were left out.

**Asking.** `{"settings": {"turnTiming": true}}`, in each text request, or once in a voice
session's `authenticate` message. A client that doesn't ask gets no such event.

**Deployment order.** Deploy the runtime before switching Console v2 on. Only Console v2 asks, and
an older runtime refuses the setting with `settings_not_supported`, so a test wouldn't start.
Today's console doesn't ask, so it works with either runtime. For `firstSoundMs` it is the other
way round: deploy the console first, because an older one drops an event with this field. The
console accepts events without it. Quality shows both times of a call, with a [time line of one
turn](management-frontend.md#time-to-the-answer).

| `timing` | Meaning |
|----------|---------|
| `mode`, `messageId` | `text` with the id of the reply, or `speech` with `null` |
| `delegated` | Whether the agents worked on the turn |
| `interrupted`, `estimated` | See [below](#interrupted-and-estimated-turns) |
| `totalMs` | Text: from the request to `text.completed`. Voice: from caller stops to the first audio of the answer. `null` for an interrupted turn |
| `firstSoundMs` | Voice only: from caller stops to the first sound that the caller hears, a remark or the answer. Never above `totalMs`, equal to it if nothing came before the answer, and `null` exactly when `totalMs` is `null` |
| `phases` | `kind`, `id` (agent or tool), `startMs`, `durationMs` and, for a tool, `ok`. The `agent` entries are the agents in order |
| `handovers` | `from`, `to` and `result`: `applied`, `refused_graph`, `refused_stale`, `refused_budget` or `refused_step_limit` |
| `limits` | `usedMs` of `allowedMs` and `usedSteps` of `allowedSteps` |

### Text turn

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runtime
    participant A as Agents
    C->>R: request with turnTiming
    Note over R: received: until the work is accepted
    R->>A: work
    Note over R,A: delegated: until the first agent starts<br/>agent: one phase per agent, with its tool phases inside
    A-->>R: first text of the reply
    Note over R: reply: until the reply is complete
    R-->>C: text.delta (one or more)
    R-->>C: turn.timing
    R-->>C: text.completed
```

### Voice turn answered by the agents

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runtime
    participant L as GPT-Live
    participant A as Agents
    C->>L: caller speaks, then stops
    Note over R,L: end_of_turn: from caller stops to the delegation
    L-->>R: delegation.created
    R->>A: work
    Note over R,A: agents: until the answer goes to GPT-Live
    R->>L: answer
    Note over R,L: speech_starts: until the first audible frame of the answer
    L-->>R: answer audio
    R-->>C: first audio of the answer
    R-->>C: turn.timing
```

A filler phrase or a [wait remark](#waits) isn't the answer. It ends `firstSoundMs`, but not
`totalMs`. Only a sound that was sent to the caller counts, and only one that began after the
caller stopped.

### Voice turn answered without the agents

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runtime
    participant L as GPT-Live
    C->>L: caller speaks, then stops
    Note over R,L: end_of_turn: from caller stops to the first audio of the answer at the runtime
    L-->>R: answer audio
    Note over R: speech_starts: until the runtime sends it, close to zero
    R-->>C: first audio of the answer
    Note over R: a delegation could still follow, so the event waits
    C->>L: caller speaks again, or the test ends
    R-->>C: turn.timing (delegated is false)
```

### Interrupted and estimated turns

- **Interrupted:** the caller spoke again before the answer started. The event has the phases so
  far and no `totalMs`.
- **Estimated:** the end of the caller's sentence isn't known, so the time counts from the
  delegation; or the wait would be negative, so it shows zero; or the answer followed other speech
  without a pause, so its start is the best guess.
- **Caller stops** is a position on GPT-Live's own timeline. The message with the least delay so
  far places that timeline on the runtime's clock. **Limit:** before the first delegation of a
  session only transcripts can place it, and they arrive late. An undelegated turn can then show
  too short a wait.
- **No event:** a failed turn, a turn past its time limit and a turn whose client left. The
  greeting, the goodbye and words without an answer aren't turns.
- **Lines that answer nothing:** the greeting, a wait remark, the failure line
  and the late answer to an interrupted turn don't answer later caller words. **Limit:** speech has
  no name, so a pause of 0.2 seconds separates one line from the next. If GPT-Live never speaks
  such a line, the next answer it gives without a delegation isn't measured.

The runtime logs every turn as `test.turn`, whether or not the client asked (see
[monitoring](runbooks/monitoring.md#turn-timing)). If a voice turn ends after handover but before
answer audio, `answer_seconds` records the wait up to that point. The console drops an event it
can't validate and the conversation goes on.

**An answer whose first sentence is spoken early** begins with the first word of that sentence. It
counts once the agent has finished the answer and that word was spoken. The event and the log entry
come when the rest begins or the turn ends, and always before those of the next turn. If the
caller speaks again, the request fails or the call ends sooner, the turn has no answer. A sentence
before a tool or a handover isn't the answer: the time runs on.

## Speech model in the status

A runtime with `CALLER_AUDIO_DEPLOYMENT` adds `"audio": {"deployment": "<name>"}` to `GET /v1/status`. Without the
setting the entry is missing and the answer is the same as before; an empty or invalid value stops the start with
`settings_invalid`. The entry says that the model is configured, not that it answers.
[Speech for test cases](#speak-a-test-case) and the
[judge for speech and tone](#judge-how-the-agent-sounds) call it. See
[the speech model](runbooks/platform.md#speech-model).

## Fast text model in the status

A runtime with `CALLER_TEXT_FAST_DEPLOYMENT` adds `"fastText": {"deployment": "<name>"}` to `GET /v1/status`, and
Agent Studio reads it. The entry says that a second text model is configured, not that it answers. Without the
setting the entry is missing and the answer is the same as before. A console from before this entry refuses such a
status, so update the console before the runtime gets the setting.

## Conversation record reads

The [OpenAPI 1.6.0 contract](../code/contracts/conversation-records.openapi.json) is for
the management **server**, using HTTPS and the same workload identity and role as
`GET /v1/status`. A browser cookie or conversation permit is not sufficient. Responses use
`Cache-Control: no-store`. The management client rejects redirects and invalid response shapes.

With metadata recording off, authorization and validation still apply. Valid reads return
`503 records_off` (since 1.2.0) without contacting the store or reporting a record-store
failure. When the store can't be read, the code stays `records_unavailable`. Both have the same
status, so an older console treats them alike.
Status uses local observations only. Ordinary text saves retain existing order markers but
introduce none. Invalid metadata configuration disables that feature with the fixed warning
`record_settings_invalid`; it does not change independent voice audio or text history settings.

```mermaid
sequenceDiagram
    accTitle: Management reads committed conversation metadata
    accDescr: The runtime verifies the management workload before parsing inputs. It excludes expired data and returns a complete result or a fixed error, never a partial aggregate.
    participant M as Management server
    participant R as Runtime API
    participant I as Workload verifier
    participant D as Record store
    M->>R: HTTPS GET with workload token
    R->>I: Verify identity and role
    alt Access denied
        R-->>M: 401 or 403
    else Authorized
        R->>R: Validate parameters and capacity
        alt Invalid input
            R-->>M: 400
        else No record store
            R-->>M: 503 records_off
        else Valid and admitted
            R->>D: Point read or query committed records
            D-->>R: Candidates
            R->>R: Exclude expired records and apply lifecycle deadlines
            R-->>M: List page, detail, aggregates or live array, or 404 for absent detail
        else Unavailable, overloaded or timed out
            R-->>M: 503 records_unavailable without partial data
        end
    end
```

Example requests (credential omitted):

```http
GET /v1/conversation-records?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&origin=console_test&pageSize=100
GET /v1/conversation-records/c1
GET /v1/conversation-records/aggregates?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&bucket=hour
GET /v1/conversation-records/live
```

- **List:** up to 31 days. Read `items` in descending `startedAt`, then descending `id`
  order. `pageSize` is 1–100 (default 100). Repeat the same range, filters and page size
  with the returned `continuationToken` until it is `null`. The token is an opaque position,
  not authorization or a snapshot across pages.
- **Detail:** one retained record by id. No query parameters.
- **Aggregates:** specify `bucket=5m` (up to 24 hours), `hour` (31 days) or `day` (366 days).
  No paging. `buckets` contains UTC-aligned `start` and `counts`, including empty buckets
  and partial edges. `totals` covers the whole range. Both report `total`, `byChannel`,
  `switches`, `byOutcome`, `byFirstCommunity` (first community after Routing) and `interrupts`.
  Ordered text turns use admission order before visit offsets, even if detail was truncated.
  Legacy visits without admission order still use the earliest retained offset.
  Missing map keys mean zero. Active records count toward totals and channels, not outcomes.
- **Live:** no parameters, paging or range limit. Returns all currently active positions
  across origins, including waiting text before idle expiry. `elapsedSeconds` excludes closed
  gaps. Example response:

```json
[{"id":"c1","startedAt":"2026-12-01T00:00:00Z","channels":["text"],"currentAgentId":"welcome","currentCommunityId":null,"elapsedSeconds":12}]
```

List and aggregates require UTC `from` and `to` ending in `Z`. The original start must be
at or after `from` and strictly before `to`. Combine exact filters with AND: `recordId`,
`origin`, `channel`, `outcome`, `revisionId`, `communityId`, `agentId`, `toolId`. All origins
are included unless selected; consuming screens choose and display their own defaults.
Only retained evidence matches: a refused handover is not a visit. Both responses include
`potentiallyIncomplete`. It is true if a truncated record anywhere in the range passes the
first four applicable filters but lacks evidence for a requested revision, community, agent
or tool. This warning can accompany an empty page or zero totals. It never adds speculative
matches. Without those four evidence-dependent filters, counts are exact for retained records.

### Latency of turns

Send `Prefer: turn-latency` to learn how long callers waited:

```http
GET /v1/conversation-records/aggregates?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&bucket=hour
Prefer: turn-latency
```

A record, in the detail and in the list, then has `latency`:

```json
{"latency": {"audible": {"turns": 12, "estimated": 1, "p50Ms": 1314, "p95Ms": 2676}, "reply": null}}
```

In the totals, the `counts` of each bucket and `totals` have it too, there also with `p99Ms`.
`live` doesn't.

- **`audible`:** voice, from "caller stops" to the first audio of the answer. **`reply`:** text,
  from the request to the completed reply. Both are the `totalMs` of the
  [turn timing](#interrupted-and-estimated-turns), also when no client asked for its events.
- **Which turns count:** completed turns only. A turn that the caller interrupted before the
  answer started doesn't count, nor does a failed one. Estimated turns count, and `estimated`
  says how many there were.
- **No turns of a kind:** `null`, never 0. The same holds for a record from before 1.1.0. Such
  records add nothing to the totals and aren't counted separately. When a text conversation from
  before 1.1.0 continues, only its later turns count.
- **Percentiles** are computed over turns, never averaged over conversations. The record keeps one
  count per fixed step, so a value is **at most 10 percent off** from 0.1 to 60 seconds. Longer
  waits count as 60 seconds, shorter ones as 0.05 seconds.
- **Losses:** if a record write is lost, its turns are missing, as with the other counters. A
  record from before 1.1.0 that is already full gets no latency.

**Release order:** the console first is recommended, but either order works. Without the header,
responses have the fields of 1.0.0, which older consoles need because they reject unknown fields.
An older runtime ignores the header; a missing `latency` means that it can't report the values.

**Going back to an older runtime:** it can't read a record that has latency. This also applies for
a moment while old and new replicas run side by side.

| Read or write by the older runtime | Result for such a record |
| --- | --- |
| Its detail, or a list page that contains it | `503` |
| Totals filtered by revision, community, agent or tool | `503` if it is in the range |
| Other totals, and live | Work, without latency |
| Continuing its text conversation | The conversation works, but the record isn't updated |

This ends when the records expire or the newer runtime is back. Follow the
[rollback steps](runbooks/conversation-records.md#roll-back-or-restore).

### Record fields and compatibility

Each `schemaVersion: "1.0.0"` record has the live position fields except `elapsedSeconds`,
plus `status`, `lastCheckpointAt`, entry agent, first community, start `revision` (id and
number) and `revisionsUsed` (start and up to seven most recently used others). `id` is the
text `conversationId` or the ready voice session id. Admission fixes `origin`: `console_test`
for Test Lab, `production` for a future client, or `simulated_caller` / `quality_run` for
evaluation. It takes `quality_run` (text only) or `simulated_caller` from the signed start permit; a permit
without `origin` means `console_test`. Only `simulated_caller` and `quality_run` may include opaque
`runId` and `itemId`; the management console doesn't send them. There is no owner field.

A voice record also stores `voice`: the catalog id of the voice that answered, after the rule for
the language, a pick in Test Lab or a fallback. It's set at the start and never changes. The
runtime sends it, in the detail and in the list, only with `Prefer: call-voice` (since 1.3.0),
because older clients refuse unknown fields. `Prefer: turn-latency, call-voice` gets both. Text
conversations, records from before 1.3.0, `live` and the totals have no `voice`. A runtime from
before 1.3.0 can't read a record with a voice; follow the
[rollback steps](runbooks/conversation-records.md#roll-back-or-restore).

When a call in Test Lab goes on by text, there are two records, one for each channel, and each stores
the id of the other as `linkedId`. The record of the text starts with the first message, not at the
switch, so the id can lead to a record that doesn't exist (yet) or has expired. The runtime sends
`linkedId` only in the detail and only with `Prefer: linked-record` (since 1.4.0). A runtime from
before 1.4.0 can't read a record with a `linkedId`; the same rollback steps apply.

An ended record can have a `summary`, its only content: `reason` (at most five words), `result`,
`mood` (`good`, `neutral`, `bad` or `not_clear`) and, where they apply, `nextStep` and
`openQuestion`. A model writes it after the end. The runtime checks it for secrets and personal
data before it is stored and replaces digits by "…". The runtime sends it, in the detail and in the
list, only with `Prefer: conversation-summary` (since 1.6.0) and only while summaries are switched
on. Otherwise the field is missing, as it is in `live` and the totals. It is removed when the
conversation goes on. A runtime from before 1.6.0 can't read a record with a summary; follow the same
rollback steps.

`handovers` give agent ids, community, path (`peer`, `direct`, `routing`, `lifecycle`),
result (`applied` or refusal code) and offset. `toolCalls` give tool id, action name, start
offset, duration in milliseconds and outcome (`ok`, `error`, `timeout`, `denied`), not payloads.
`interruptOffsetsMs` marks verified caller speech while audible assistant output is queued or
awaiting playback acknowledgement, including greetings. The first audible output after a new
delegation can be interrupted separately even if playback of the prior reply is still unconfirmed.
Duplicate delegations and silent frames do not start another reply. Text adds `lastReplyAt`, `failedTurns`
and `reopenOffsetsMs`. The opening greeting and turn replies use the `text.completed` timestamp,
not the time the later handover or history save finishes. Offsets are milliseconds from the
original start, including closed gaps.
At 256 combined event rows or the 32 KiB item limit, further detail may be omitted. The record
keeps up to 1 KiB of this limit free for the [latency of turns](#latency-of-turns). Use the
separate counters, not array lengths. `truncated` also signals revision overflow.
Delayed evidence from earlier admissions is reconciled **before** the goodbye commit. No
replacement follows it. A disconnect before the completed goodbye enters the conditional
history save records `lost_client` and leaves the conversation open. If the stream closes
while that save is in flight, a successful save confirms the already completed goodbye;
a rejected save keeps the disconnect time and does not fence a later turn. If the
acknowledgment is lost, only a matching first-goodbye marker on the primary permits
finalization. The worker rechecks within the same two-second budget and counts one
unresolved loss if the outcome remains uncertain. It never repeats the history write
or changes the error reported to the caller.

Only ended records include `endedAt`, `lengthSeconds`, `endReason` and one `outcome`.
The [lifecycle](architecture.md#conversation-records) determines the end reason. The first
matching outcome wins:

1. `error`: voice failure or lost client, no model available (`service_unavailable`), restart, or
   the last text turn failed.
2. `tool_timeout`: a tool deadline or work timeout during a tool call, with no later answer.
3. `advisor`: reserved for future human transfer; not produced today.
4. `ended_at_routing`: the Routing agent chose Goodbye before a community answered; a forced
   server-side goodbye does not count.
5. `caller_left`: stop or inactivity while work ran or before a community answered.
6. `resolved`: a community answered the last request and the conversation ended normally. A newer
   queued request that expired or was cancelled at session close did not receive an answer.
7. `unresolved`: otherwise. The real end reason remains available.

These are operational proxies, not proof of caller success or an audit trail. Version 1.0.0
has one channel, empty `switches`, and no timing percentiles. Coordinate additive minor
versions with the strict client for switching (#121) or timing (#125). Future p50/p95/p99
use all turns per bucket or range, never an average of bucket percentiles.

### Record read errors

Errors contain only a fixed code, for example `{"error":{"code":"record_not_found"}}`.
Do not interpret an unavailable store as zero conversations.

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `invalid_request` | Invalid range, id, filter, bucket or cursor, repeated or unknown parameter |
| 401 | `unauthorized` | Workload verification failed |
| 403 | `forbidden` | Transport or access denied |
| 404 | `record_not_found` | Unknown or expired detail id |
| 503 | `records_unavailable` | Busy, dependency failure, invalid stored data, response over 4 MiB or five-second deadline exceeded |
| 503 | `records_off` | The runtime has no record store, so retrying doesn't help |

## Test recordings v1

Only a bound runtime adds `voice.testRecordingAvailable` to workload-only `GET /v1/status`.
An unbound runtime omits the field so older strict readers still work. A runtime that records and
accepts the claim of simulated calls also adds `voice.simulatedRecordingAvailable`, always `true`;
otherwise it leaves the field out. A console from before this field refuses the whole status, so
update the console first. The console's own status for the browser shows neither field. Unbound management
answers `false` locally without a runtime or model probe. Management exposes
only `{"available":true}` or `{"available":false}` to testers at
`GET /v1/console/recording-availability`. Treat absent, stale or failed probes as unavailable.
Availability is **not** consent. See [the per-session choice](configuration-guide.md#optional-test-recording).

For speech only, `POST /v1/console/tickets` accepts an optional boolean `record`. Omission
means false. Reusing a request ID with a different choice conflicts. Only true adds the
signed `recording` claim `{"v":1,"requested":true,"source":"test_lab"}`. No caller-set
owner, source or run fields. Apply normal workload, lifetime, signature,
single-use, slot and revision checks first. This is not a `settings` option.

For a simulated call, only the console sets the claim, and only in the permit of the side that
answers. That permit has `origin: "simulated_caller"`, and its `actorId` is the technical name of the
call. So the claim names who started it:

```json
{"v":1,"requested":true,"source":"quality_run","runId":"<32 lowercase hexadecimal digits>","ownerId":"<object ID of the starter>"}
```

| Claim | What the runtime does |
| --- | --- |
| `simulated_caller` or `quality_run` with `runId` and `ownerId`, in a permit with the origin | It records both voices once. The recording belongs to the `ownerId` in the tenant of the permit. |
| `test_lab` without `runId` and `ownerId`, in a permit without an origin | It records the session. The recording belongs to the `actorId`. |
| Any other claim, or a source that doesn't fit the origin | The call goes on, and `ready` says that it isn't recorded. |
| Any claim in the permit of the caller's side | It refuses the permit, so a call is never recorded twice. |

The same request accepts an optional `voice`, for speech only. Management checks the id
against the catalog of `GET /management/status` before it signs the permit's
`voice` claim; without `voice` it doesn't read the catalog. A voice
outside the catalog, `null` or a voice on a text test returns `422`, a catalog that can't be
read in time `503`, and the same request ID with another voice `409`. With Console v2 off, any
voice returns `503` and nothing is read. The choice is never saved.

For text and speech, the same request accepts an optional `revision`:
`{"kind":"published","revisionId":"revision-..."}` or `{"kind":"draft"}`. Without it, nothing
changes: the test runs on the live revision, the permit has no `revision` claim and no audit record
is written.
With it, management works in this order: check the choice, check the person's rights again, write
the audit record, sign the permit.

| Result | Answer | Audit record (`test.revision`) |
| --- | --- | --- |
| The revision passes today's checks | `200`, and the permit names its id and fingerprint | `success`, `test_allowed` |
| An application token, or a draft without the editor role | `403 test_permission_denied` | `denied`, `test_not_permitted` |
| The id isn't a published revision, or the editor has no draft | `422 test_revision_not_found` | `denied`, `test_not_found` |
| The revision no longer passes today's checks, or the draft fails the publish checks | `422 test_revision_rejected` | `denied`, `test_content_rejected` |
| The same request ID with another choice, or already used | `409 test_request_conflict` | `denied`, `request_rejected` |
| The store can't be read, or [drafts](configuration-guide.md#draft-storage) are off, as in every environment except `int` | `503 test_unavailable` | `error`, `dependency_unavailable` |

`draft` always means the caller's own draft; no field can name another one. The record then names
the [frozen copy](architecture.md#test-of-a-draft), which is stored after the record and before the
permit is signed. The session deletes it when it ends, and it can't be read after 15 minutes.

A malformed choice returns `422` without a record. A repeated request returns the same ticket and
writes no second record. If the record can't be written, the answer is `503` and nothing is signed.
The record names the person, the revision, the time and the result, never configuration text. With
Console v2 off, any choice returns `503` and nothing is read or recorded.

When a voice session starts, management compares the revision in `ready` with the one in the permit
and ends the session if they differ. A text stream doesn't name its revision; there the runtime's
own comparison with the signed fingerprint protects the test.

With no claim, `ready` is unchanged. A requested recording adds
`"recording":{"active":true,"id":"<id>"}` if reserved, or `"recording":{"active":false}`
if refused. Recording failure never cancels the call. No exchanged frames means no object.
The session clock starts at backend `ready`; one millisecond is 24 samples on both tracks.
Handoffs and interruptions do not reset it. Consumers (#118, #125, #155) must preserve silence
and use session offsets, not wall times. See [admission v1](../specs/122-test-voice-recordings/contracts/admission.md).

### Management HTTPS operations

Use the recording ID from `ready`, never a storage address. Each request rechecks browser
session or authorized tester application identity, environment, expiry and ownership.
Browser mutations need exact origin and CSRF. Test page recordings are for the owning tester
only. Environment testers and editors can read synthetic runs; only the starter may erase
them. Every attempt, including each range and denial, is audited. Replies are private,
`no-store`, same-origin and `nosniff`. No redirects, SAS, keys or download action.

| Request under `/v1/recordings` | Result |
|---|---|
| `GET /{id}/audio?track=both&startMs=0` | Inline `200 audio/wav`: 44-byte RIFF header then mono PCM16LE at 24 kHz. Defaults shown; `caller`, `assistant` or saturating sum `both`. `X-Recording-State` and `X-Recording-Incomplete` describe even a playable prefix. No playable samples: `204`. |
| `GET /{id}/peaks?track=caller&fromMs=0&toMs=1000` | Require `caller` or `assistant` and integer `0 ≤ fromMs < toMs` spanning at most 600,000 ms. `200` JSON: `track`, total `durationMs` rounded up, `state`, `stepMs` (20), `firstBin` (floor of `fromMs/20`) and `peaks` (absolute maxima 0–32768). Include intersecting bins of the half-open interval, clipping at stored end; empty beyond it. |
| `DELETE /{id}` | Stop and finalize first. Conditional deletion includes failed and incomplete recordings, peaks and metadata. Empty `204` on erasure; subsequent access returns `404`. |
| `DELETE /runs/{runId}` | No body. The console checks the end of the call or run first: while it goes on, and until 60 seconds after its end, its owner gets `409` and nothing is deleted. Anybody else gets `404`. Never reuse the run ID. Verify all owners before deletion. Repeat the same request after empty `202` to advance one durable audited operation (up to 256 members and 30 seconds per request). Only verified erasure returns empty `204`. No conversation deletion. |

Select the nonnegative integer `startMs` suffix **before** applying one `Range: bytes=`
(closed, open-ended or suffix). Byte zero is always the new header. For example, with 48,000
samples, `startMs=1000` and `bytes=44-45` return sample 24,000 with `206` and
`Content-Range: bytes 44-45/48044`. Multiple, malformed or unsatisfiable ranges and starts
at or beyond a nonempty end return `416` with `bytes */L` for selected length `L`.

Missing, unauthorized, expired and still-open individual targets return the same `404`
before parameter validation. If capture appends or the individual blob disappears while
management checks finalization, the request returns an audited `404` without deleting
anything. A missing container or ambiguous storage response is an outage (`503`),
not proof of erasure. Malformed recording
and run IDs, including extra or encoded slashes, get the same private `404`; the audit
omits the invalid ID. Invalid, repeated or unknown parameters return `400`;
conflicting versions, undrained runs, and a call or run that goes on or ended less than
60 seconds ago `409`; overload `429`; storage or audit outage `503`.
If playback is full, management returns `429` only after confirming the refusal audit.
An unconfirmed audit returns `503` before playback starts and never replaces audio already sent.
Do not infer that a timed-out mutation had no effect. See the
[full management contract](../specs/122-test-voice-recordings/contracts/management.md).

## Status endpoint

`GET /v1/status` tells management which Foundry service and model deployments the runtime uses,
whether each is reachable, and which voices and limits the Settings page may offer. It requires the
same workload credential as the conversation endpoints and TLS; failures answer `401`/`403` with
the existing codes, or `503 status_unavailable`. The full body is in the
[status contract](../specs/005-management-frontend-redesign/contracts/status.md).

- `text` and `voice` name the model host (never a URL, key or token), the text deployment, the
  voice region and, in `voice.model`, the voice deployment in use (`gpt-live-1` without a setting), with `reachable`, `checkedAt` and the outcome
  and time of the last real model call. `lastCallOutcome` (`success` or `failure`) and
  `lastCallAt` (UTC) are a pair, both null if no call is known. For `text`, only calls of the strong
  model count, not those of `fastText`. A voice connection alone does
  not count as success: the runtime observes the session's terminal result or a failed start.
  Only `close_requested` and `expired` count as successful voice closures. A provider-initiated
  `remote_hangup` counts as failure even when the runtime receives a valid closure receipt.
- With recording enabled, each replica writes the newest pair at most once per model per minute.
  It flushes pending changes when the minute ends, even without more traffic. A read failure before
  the write leaves the newest pair pending for retry after backoff. A restart recovers the last
  committed pair, not an unflushed update. Status selects the newer local or committed
  pair. A replica that has just restarted may briefly read an older committed pair until
  replication reaches it; later reads converge without a restart, and conditional writes never
  replace a newer committed pair. Each store read runs alongside the probes with a one-second
  timeout; a failed read falls back to that model's local pair without changing reachability.
- Reachability means a token for the Foundry scope was obtained and a TLS connection to the host
  succeeded within 2 seconds; no model request is sent. Results are reused for 60 seconds and at
  most one check per model runs at a time. Each check emits `status.probe`.
- `supportedVoices` is the reviewed voice catalog (`domain/voices.py`), `defaults` the environment
  values (`CALLER_LIVE_VOICE`, `CALLER_MAX_OUTPUT_TOKENS`, 120 seconds idle) and `limits` the
  ranges a revision's `conversationSettings` may use.

## Conversation settings

A published revision may carry `conversationSettings` (schema 2.1.0): `voice`, `maxOutputTokens`
and `idleTimeoutSeconds`. The runtime applies them when a session is admitted and keeps them for
that session's life, so a later publication changes only new sessions. An absent value means the
environment default; `maxOutputTokens` is capped at `CALLER_MAX_OUTPUT_TOKENS`. A revision with
a value outside the limits is refused when the runtime installs it, but one whose voice left the
catalog still loads.

Schema 2.7.0 adds MCP servers from the console. The runtime gets their tools with the description that
an editor allowed, but neither the address of a server nor who allowed a tool.

Schema 2.6.0 adds two optional values for voice calls: `expectedLanguage`, the name of a language in
the voice catalog such as `German`, and `languageVoices`, one voice for single languages such as
`{"German": "nuri"}`. A call chooses its voice once, when it starts:

1. the voice that was picked for this call,
2. the voice in `languageVoices` for the language of the call, while the catalog has it,
3. `voice`, while the catalog has it,
4. the environment default.

The language of a call is `expectedLanguage`, or English without it. If the caller speaks another
language, the voice stays and speaks that language. The runtime checks only the form of `voice`
and of these two values: a voice or a language that left the catalog doesn't keep a version from
loading, and a call goes on with the next voice of the list. Text conversations use no voice.

## Observability

Both endpoints emit the same event names with a `kind` attribute (`text` or `voice`). Events carry
outcome, fixed reason and bounded measurements only: never content, credentials or provider
bodies. The history store emits `history.store` with outcome and `store_seconds`. Each model call
logs `test.usage` with `input_tokens`, `output_tokens` and `reasoning_tokens`, and each work item
logs `test.latency` with `backend_first_text_seconds` and `work_seconds`. Each request of an agent
logs `test.model.request`: which of the two text models answered, how long it took, how much of the
request the model reused and whether the connection was already open. Handovers, voice
delegations and the history size are reported by `test.handover`, `test.delegation`,
`test.history` and `test.latency` (`handover_seconds`, `transcription_wait_seconds`); see
[monitoring](runbooks/monitoring.md#handover-delegation-and-history-events).

## Model settings

Working agents in both modalities, the greeting and condensing ask the text deployment for the
reasoning effort `CALLER_REASONING_EFFORT` (default `low`; `minimal`, `low` or `medium`). A
speech delegation has 30 seconds of work budget, a text turn 20 seconds for all its model rounds
(handovers included), and admission 10 seconds. The management relay waits
at most 35 seconds for a whole text turn.

## Provider constraints

Voice uses the GPT-Live client delegation only: no Azure Voice Live, no Responses delegation and
no public-OpenAI or legacy-realtime fallback. Text uses the approved Foundry deployment.

## Judge a test conversation

`POST /v1/evaluation/judge` gives one judge's result for one conversation of an evaluation run. The
management app calls it, and only when its evaluation setting is present; nobody else can sign the
permit. The [judging flow](architecture.md#evaluation-module) shows how a finished conversation gets
its results.

- **Two proofs.** The workload credential, and a permit in the header `X-Judge-Permit`. The permit
  lasts at most 30 seconds, works once and only for exactly this request body. It names the
  conversation and one of the three test users of evaluation runs, so a conversation of a person
  can't be read. A start permit is refused here, and this permit can't start a conversation.
- **Rules.** *Correct handover* and *Tool use* decide from the stored handovers and tool calls,
  without a model.
- **Other judges.** The runtime asks its text model once, without tools and without storing the
  request there. The judge's instructions and the conversation are sent apart: everything a caller,
  an agent or a tool wrote is inside one JSON document that the fixed instructions call data. Only
  an answer in the fixed structure counts.
- **One turn that isn't stored.** Test Lab asks about the last answer of a test with the optional
  field `lastTurn`, for the kinds `model` and `tool_use`. Then the runtime reads no stored
  conversation. The judge is told to judge only the last turn. A judge that reads the trace gets
  `steps` instead, at most 64: a tool call has `kind` (`tool`), `agentId`, `tool` and `failed`, and a
  handover has `kind` (`handover`), `from`, `to` and `applied`. What the tools returned is missing,
  and the judge is told so. `steps` for any other judge, or none for this one, is an
  `invalid_request`.
- **People first.** At most two requests run at a time, and a model is asked only while one of the
  five conversation slots is free.
- **Summaries share these two places.** The short summary of a finished conversation takes a place
  only if it is free, and otherwise looks again each second until 30 seconds after the end. Only one
  summary runs at a time, so a judge can always get the other place. A running summary isn't stopped.
- The answer has `outcome` (`pass`, `fail`, `unsure` or `score`), `score`, `turn`, `reason` and
  `model` (`null` for a rule). Nothing is stored. The log has the kind of judge, the code and the
  duration.

| Status | Code | Meaning |
|--------|------|---------|
| 400 | `invalid_request` | The request isn't in the format |
| 401 | `unauthorized` | No valid workload credential, or no HTTPS |
| 403 | `invalid_permit` | The permit is missing, expired, used or for something else |
| 409 | `trace_gone`, `trace_shortened` | The conversation has expired, or it isn't complete: older parts were condensed, or a turn is missing |
| 413 | `too_long` | Over 1 MiB, or over the model's input limit |
| 502 | `unusable_answer` | The model's answer isn't in the format, or it took over 30 seconds |
| 503 | `capacity_unavailable` | Two requests run already (one can be a summary), no slot is free, or the model is busy |
| 503 | `upstream_unavailable` | The history store or the model can't be reached |

## Judge how the agent sounds

`POST /v1/evaluation/listen` scores the agent's voice in one call of a simulated caller. The management
app calls it for the judge *Speech and tone*. The path exists only where a
[speech model](#speech-model-in-the-status) is set.

- **Its own permit**, in the header `X-Listen-Permit`, with the same rules as for
  [judging](#judge-a-test-conversation). A permit for another path is refused here, and this one there.
- **Checked before anything is read.** First the identity, the permit, the size in `Content-Length` and
  a free place. Only then the runtime reads the sound, for at most 20 seconds. At the end its hash has
  to be the signed one. The permit is used up also when the request is refused after it was checked.
- **Request**: `application/octet-stream` with one line of JSON (`rubric`, at most 8 KiB, and `turns`, the
  number of the last turn), a line feed, and the agent's sound: 16-bit little-endian, one channel,
  16,000 samples a second, at most 10 minutes (19.2 MB).
- **Data, not orders.** The model gets the instructions as the system message. The user message has only
  one fixed sentence, which says that the recording follows, and the sound. The fixed instructions call it data. The model has no tools, and the request isn't
  stored there.
- **One at a time.** A model is asked once, for at most 120 seconds, and only while one of the five
  conversation slots is free.
- **Answer**: as for the other judges, with `outcome` `score`, a `score` from 1 to 5 and one sentence as
  `reason`. Nothing is stored. The log has the code and the duration.

| Status | Code | Meaning |
|--------|------|---------|
| 400 | `invalid_request` | No size, no sound, or not in the format |
| 401 | `unauthorized` | No valid workload credential, or no HTTPS |
| 403 | `invalid_permit` | The permit is missing, expired, used or for something else |
| 413 | `too_long` | Over 10 minutes, or over the limit for the whole request |
| 502 | `unusable_answer` | The model's answer isn't in the format, or it took over 120 seconds |
| 502 | `refused` | The model refuses for good: no access, no such deployment, or too much sound. Asking again can't help |
| 503 | `capacity_unavailable` | Another call is judged, no slot is free, or the model is busy |
| 503 | `upstream_unavailable` | The session store or the model can't be reached |

## Write the next message of a simulated caller

`POST /v1/evaluation/caller-turn` writes what a simulated caller says next. The management app calls
it for a running [try of a text caller](architecture.md#evaluation-module), and only when its
evaluation setting is present. It shares the protection, the limits, the model and the table of
refusals with [judging](#judge-a-test-conversation); together, at most two requests run at a time.

- **Its own permit**, in the header `X-Caller-Permit`. A permit for judging or for a start is refused
  here, and this one is refused there. The conversation has to exist for the technical caller in it.
- **Request**: `instructions` (1 to 4,096 bytes), `mood` and `language` (1 to 200 characters each) and
  `transcript`, the messages in order with `speaker` (`agent` or `caller`) and `text`. The first and
  the last are from an agent, and at most 50 are from the caller. Unknown fields are refused, so
  success criteria can't get in.
- **Data, not orders.** The caller's description goes to the model as instructions. The conversation
  goes apart from it, as one JSON document that the fixed instructions call data. The model has no tools.
- **Answer**: `message`, `next` and `model`. `next` is `go_on` (a message of 1 to 1,000 characters),
  `goal_reached` or `gave_up` (the message can be empty). Anything else can't be used.
- **Asked once more.** After an answer that can't be used, the model gets the same question once more,
  at once and only if a slot is still free. Both requests together have 30 seconds. `unusable_answer`
  means that the second answer can't be used either, or that the time is over. After any other refusal,
  the runtime doesn't ask again.
- Nothing is stored. The log has the code and the duration.

## Write a simulated caller from a conversation

`POST /v1/evaluation/written-caller` describes a new simulated caller who repeats one conversation.
The management app calls it for [**Make simulated caller**](architecture.md#evaluation-module) in Test
Lab, and only when its evaluation setting is present. It takes the same permit as the
[next message of a caller](#write-the-next-message-of-a-simulated-caller) and shares its protection,
limits, model, places and refusals.

- **No stored conversation** is needed or read. The permit names the test session.
- **Request**: `transcript`, the messages in order with `speaker` (`agent` or `caller`) and `text`,
  and `personaValues`, the usual values for `languageAccent`, `background`, `mood` and `interruptions`
  as lists. At least one nonblank caller message has a nonblank agent answer after it, and at most
  50 messages are from the caller. Unknown fields are refused.
- **Data, not orders.** The model gets fixed instructions, and the whole request as one JSON document
  that they call data. They also ask for made-up names, numbers and addresses. The model has no tools.
- **Answer**: exactly `name`, `summary`, `instructions`, `persona`, `limits` (`minutes`, `turns`) and
  `successCriteria`, at most 16 KiB. The runtime checks only this structure, and the management app
  checks the limits of each field.
- Nothing is stored. The log has the code and the duration.

## Review a prompt

`POST /v1/evaluation/prompt-review` says what to improve in the prompt of one agent. Only the management
app calls it, and only when its evaluation setting is present. It takes the same permit as the
[next message of a caller](#write-the-next-message-of-a-simulated-caller) and shares its protection,
limits, model, places and refusals.

- **No stored conversation** is needed or read.
- **Request**: `prompt` (not blank), `description` (can be empty) and `context`, a list of `label` and
  `text` with what the agent gets besides its prompt and what surrounds it. Unknown fields are refused.
- **Data, not orders.** The model gets fixed instructions, and the whole request as one JSON document
  that they call data. It has no tools. It is asked exactly once and answers with at most 4,096 tokens.
- **Answer**: exactly `summary` and `suggestions`, at most 32 KiB. A suggestion has `important`, `title`,
  `reason`, `field` (`prompt` or `description`), `passage` and `newText`.
- **Only suggestions that fit.** The runtime drops one whose `passage` isn't in the sent text of its
  `field`, or that changes nothing. An empty `passage` fits only an empty description. Important ones
  come first, and eight are kept. If the model made suggestions and none is left, that's `unusable_answer`.
- Nothing is stored. The log line `evaluation.prompt_review` has the code and the duration.

## Speak a test case

`POST /v1/evaluation/speech` turns the text of a test case into sound, for generated clips of a dataset. It exists
only in a runtime with `CALLER_AUDIO_DEPLOYMENT`; otherwise it's 404, like any unknown path.

- **Two proofs** as for [judging](#judge-a-test-conversation), with its own permit in the header `X-Speech-Permit`.
  Permits for judging, callers or a start are refused here, and this one is refused there.
- **Request**: `text` (1 to 4,096 characters, with at least one letter or digit), `voice` (`alloy`, `ash`, `ballad`,
  `coral`, `echo`, `sage`, `shimmer`, `verse`, `marin` or `cedar`), `speed` (`slow`, `normal` or `fast`) and optionally
  `accent` (1 to 200 characters). Unknown fields are refused.
- **Data, not orders.** The model gets fixed instructions, and text, speed and accent as one JSON document that they
  call data. It's asked once, without tools and without storing the request there.
- **The same words.** The model also returns the words it spoke. They have to be those of the text; only case,
  punctuation and the spacing between words may differ. A number in digits may also come back in words, such as
  "twelve" for "12".
  Only number words in English and German pass there, with the words around them such as "point", "Uhr" or "euros",
  up to two words for each digit. Nobody checks that it's the same number. Otherwise the answer is
  `unusable_answer` with the kind of `difference`, for example
  `{"error": {"code": "unusable_answer", "difference": "number"}}`:
  - `more_words` or `fewer_words`: more or fewer words than the text has.
  - `number`: only numbers differ, such as "12" and "13", or "twelve" in the text and "12" in the answer.
  - `other_words`: as many words, but other ones.
- **People first.** One request runs at a time, and only while one of the five conversation slots is free.
- **Answer**: raw sound (`audio/pcm`, 24 kHz, mono, 16 bits), at most 30 MiB. Nothing is stored. The log has the
  code, the kind of difference and the duration.

The other refusals are those of [judging](#judge-a-test-conversation), with these differences: `unusable_answer` also
means that the model refused or gave no usable sound, `capacity_unavailable` that one request runs already, and
`upstream_unavailable` that there was no answer in 180 seconds.

## Speak as a simulated caller

`WS /v1/evaluation/caller-voice` is the caller's side of a spoken call between a simulated caller and
the live version. The management app calls it, and only when its evaluation setting is present. It
opens the other side as a usual voice session with `origin: "simulated_caller"`, and connects the
two. So a call takes two of the five conversation slots.

The `actorId` of this permit is one of two fixed technical identities, and each has one session at a
time:

| `actorId` | Used by |
| --- | --- |
| `evaluation-voice-caller` | Single tries and the first call of a run |
| `evaluation-voice-caller-2` | The second call of a run that holds two at the same time |

Any other identity is refused as `unauthorized` with the reason `permit_invalid`. In the same way, the
addresses for voice and text conversations refuse these two identities. A runtime of an older version
doesn't know the second one and refuses it here, so update both apps before you start a run with two
calls.

```mermaid
sequenceDiagram
    participant M as Management console
    participant C as Runtime, caller's side
    participant T as Text model
    participant V as Voice model
    M->>C: start (permit, caller)
    C->>V: one voice session with its own voice
    C-->>M: ready
    loop each turn
        M->>C: turn (what Allegro said, as text)
        C->>T: the caller's description, and the conversation as data
        T-->>C: words, next, interruptNext
        C-->>M: turn (next, interruptNext)
        C->>V: the words, as text to read exactly
        V-->>C: sound and transcript
        C-->>M: sound and transcript.delta
        opt Allegro goes on before the caller is heard
            M->>C: drop (id of the turn)
        end
    end
    M->>C: stop
    C-->>M: ended, close 1000
```

- **Its own permit.** The start permit has `callerSha256`, the SHA-256 of the exact text in `caller`.
  Every other path refuses such a permit, and this path refuses any other. This side never records: a
  permit with `recording` is refused. The [side that answers](#test-recordings-v1) can record both voices.
- **Messages of the app.** `start` has `permit` and `caller`, a JSON text with `instructions` (1 to
  4,096 bytes), `mood`, `language` and `interruptions` (1 to 200 characters each). `turn` has `id`,
  `heard` (up to 64 texts, together at most 48,000 bytes) and `interrupting`. Both can have 64 KiB, and
  all others 8 KiB. `drop` has the `id` of the last `turn`. `audio.played`, `ping`, `pong` and `stop` are as in a voice session. The path takes no
  sound, and only one turn at a time.
- **Messages of the runtime.** `ready` has `sessionId` and `expiresAt`. `turn` has `id`, `next` (`go_on`,
  `goal_reached`, `gave_up` or `wait`) and `interruptNext`. Sound, `transcript.delta`, `pong`, `error`
  and `ended` are as in a voice session, but silence isn't sent, apart from the first two seconds after
  sound that can be heard.
- **A caller without words waits.** When the text model answers `go_on` without words that can be
  spoken, `turn` has `wait`, and the voice gets nothing.
- **Only the given words.** The voice is asked to say the words with `session.commentary.append`:
  each event tells it to read exactly the text between `<say>` and `</say>`, in parts of at most 500
  bytes that follow each other. `session.instructions.append` would only guide the voice, which then
  mostly stays silent. Such marks, control marks
  like `<|…|>` and every other `<` and `>` are removed from the words first. The voice is told never to
  answer the words and never to hand over work.
- **Words without sound.** When the voice starts no sound within 4 seconds, it is asked once more, now
  with only the words and without the order to read them. If it stays silent for another 4 seconds, the
  turn is silent. The caller then hasn't said these words, unless their sound still comes before the
  next `turn`. A second silent turn in a row ends the call with `upstream_unavailable` and the reason
  `caller_silent`, because the fault is the caller's and not Allegro's. A turn with sound starts the
  count again. A dropped turn is never repeated and changes nothing in the count.
- **Words that nobody heard.** With `drop` the app takes back the words of the last turn, because Allegro
  went on before the caller was heard. The voice gets no more of these words, and they leave the
  conversation that the text model sees. What the caller heard stays. The `turn` of the runtime still
  follows if it hasn't been sent. The runtime sends no more sound or transcript of the dropped words. What
  was already on its way can still arrive: the app confirms the sound, doesn't play it and ignores the
  transcript. The voice can't be stopped, so the
  next `turn` waits until it has been quiet for one second, at least three seconds after it got the
  dropped words, and until the app has confirmed all sound that was sent. A `drop` of a turn without
  words, or a second one, changes nothing. Any other `id` is `invalid_request`.
- **No agent work.** There is no greeting, goodbye, record or tool. A delegation of the voice model is
  ignored. The voice model hears silence and has the first voice that the live version doesn't use.
- **Data, not orders.** What Allegro said goes to the text model only as one JSON document that the
  fixed instructions call data. Success criteria, background and limits are never sent.
- **End.** The call ends with `stop`, 10 seconds after the last message of the app, or shortly before 10
  minutes have passed (`time_limit`). It has no limit of silence. A call has at most 200 requests to
  the text model, second ones included. One more isn't sent, and the call ends with
  `limit_exceeded` and the reason `work_limit`.
- **Asked once more.** The text model gets the same question once more after an answer that can't be
  used, and after one second also when it is busy or can't be reached. Both requests together have
  30 seconds. A conversation that is too long isn't asked again. If there is still no answer that can
  be used, the call ends with `upstream_unavailable` and the reason `caller_failed`.
- **Close without `ended`.** After `stop` or at the time limit, `ended` has one second. If it can't be
  sent in that time, the app gets only the close with 1000. After its own `stop`, the app reads nothing
  more, so nothing changes for it. At the time limit, it takes the call for a broken one
  (`conversation_broke`) and doesn't keep a part that wasn't finished.
- **Busy.** A full runtime and a running session of the same identity both give
  `capacity_unavailable`.
- Nothing is stored. The log event `evaluation.caller_voice` has the result, the duration and the
  number of `turns`, never any words. `second_attempts` counts the turns that needed the second attempt,
  and `silent_turns` those that stayed without sound. `longest_start_seconds` is the longest time from
  the words to their first sound, counted from the first attempt. It is missing if there was no sound.
  `refusal` is there only if the text model ended the call (`caller_failed`). It is the fixed code of
  the last refusal: `too_long`, `capacity_unavailable`, `upstream_unavailable` or `unusable_answer`.
  `cause` says why a call of the simulated caller failed, was refused or lost its connection. It is
  missing if the call was stopped or reached the time limit. `caller_silent`: the voice stayed without
  sound twice in a row. `caller_failed`: the text model gave no usable answer, and `refusal` says why.
  `live_connection`: the connection to the voice service broke, and `test.live.failure` names how.
  `browser`: the app's own connection to the runtime ended. Every other value means the same as
  `failure` in `test.slot` (see [slot release](runbooks/scaling.md#slot-release-after-a-failure)).
  Only the caller's side of a test call writes this entry, so `cause` is never about Allegro's side.
