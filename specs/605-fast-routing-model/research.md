# Research: A fast model for Routing and Welcome, and quicker model requests

Read in the code of `main` with #608, unless a source is linked. No open question is left.

## Which models can be the fast one

- **Decision**: no fixed list, as for the present text model. The guide names `gpt-6-luna` and `gpt-6.1-terra` as
  candidates.
- **Rationale**: Microsoft's [regions](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability),
  read on 2026-12-30, list `gpt-6-luna` (2026-09-22) and `gpt-6.1-terra` (2026-10-26) in Europe, as Global Standard
  and as Data Zone Standard. `int` uses `gpt-6.2-sol` as Data Zone Standard. Both candidates support the Responses API,
  functions and structured outputs. The runtime's reasoning setting `low` is a general value of these models. Quota
  and the exact region are checked before the value is added.
- **Not known**: how much quicker they are for a handover. No source gives a number for this use. SC-005 measures it.
- **Alternatives considered**: a fixed model in the code, which would need a release for each new model.

## What the client does today

- **Finding**: it keeps no connection open. `_client()` in `adapters/foundry_text.py` calls `bounded_client()` for each
  request, which makes a new HTTP client with a new transport, and `_dispose_client()` closes it.
- **A trial** on 2026-12-30 with the locked libraries, a local server without encryption, and five streamed requests in
  a row, each through the SDK as the runtime uses it:

| Way | New connections |
| --- | --- |
| Today | 5 |
| Shared pool, stop at the last event as today | 5 |
| Shared pool, read on to the end, which comes 50 ms later | 1 |
| Shared pool, not streamed, on the open connection | 0 |
| Cancelled before the answer or in the middle of a stream | That connection is closed and isn't used again |
| Two requests at once | 2, and both are used again |

- **Not measured**: the time that this saves with the real service. It needs a call in `int`.

## One pool for each conversation

- **Decision**: the adapter owns one `AsyncHTTPTransport`. Each request gets its own light client on top of it, which
  ends only its own request.
- **Rationale**: the sign-in, the size limit and the time limit belong to a request, and the connection to the
  conversation. When a request is cut, the library closes its connection. That keeps today's rule: only a confirmed
  end lets a cut request count as ended.
- **Alternatives considered**: see the table in [plan.md](plan.md#rejected-alternatives).

## Read a stream to its end

- **Decision**: after the last event, the task that reads the stream goes on for at most one second. By then the
  request is already recorded as ended. This rest counts neither as a running request nor for the end of the
  conversation, which cuts it.
- **Rationale**: the library gives a connection back only after the whole answer was read, as the trial shows.
- **Alternatives considered**: reading on inside the transport when it is closed. It would also run after a
  cancellation, where the connection must close.

## Wait for the connection

- **Decision**: a request waits for the end of the previous answer for at most 50 ms (Q7).
- **Two trials** on 2026-12-30, as above, with five streamed requests that each follow at once:

| The answer ends after | Connections without a wait | Connections with a wait of up to 50 ms |
| --- | --- | --- |
| 0 ms | 1 | 1 |
| 5 ms | 4 and 5 | 1, waited 5 ms |
| 50 ms | 5 | 1, waited 50 ms |
| 500 ms | 5 | 5, waited 50 ms each time |

- **A third trial** on the same day, in which the model also takes 250 ms before it answers, as a real one takes time:

| The answer ends after | Wait of up to 50 ms | Used an open connection, request 1 to 5 |
| --- | --- | --- |
| 5 ms | no | no, no, yes, yes, yes |
| 5 ms | yes | no, yes, yes, yes, yes |
| 300 ms | yes, in vain each time | no, **no**, yes, yes, yes |

- **What follows**: after a wait in vain, the second connection serves the later requests. They report an open
  connection although they lost 50 ms. So only the first handover of a conversation shows whether the wait helps.
- **Not measured**: how quickly the real service ends an answer. The log shows it in `int`.

## Was the connection already open?

- **Decision**: one yes/no value from the `trace` extension of the HTTP library. It reports
  `connection.connect_tcp.started` when a request opens a connection, and nothing of the kind when it uses an open one.
- **The trials** above: the number of `false` values was the number of connections that the server counted.
- **Alternatives considered**: reading the state of the pool, which is private and says nothing about a single request.

## Which request opens the first connection

- **Voice**: `composition.py` calls `prepare()` before it starts the voice. That sends the check `ready` to the strong
  model and reads the whole answer. Only then can the greeting ask, through the same adapter.
- **Text**: there is no check, so the greeting opens it.
- **A trial** on 2026-12-30: a check with one model name, then a greeting with another one, needed one connection.

## Never twice

- **Decision**: `retries=0` and `max_retries=0`, as today.
- **Rationale**: read in `httpcore2` 2.16.2: before it uses an idle connection, it checks whether that one expired or
  was closed by the other side. If a request was sent, an error is passed on and not repeated.

## How long a quiet connection can be used again

- **Decision**: 45 seconds. After that, a connection isn't used again. The library closes it with the next request or at
  the end of the conversation.
- **Rationale**: the default of 5 seconds is shorter than many pauses between two turns. How long the service waits
  isn't documented where we looked; the check before each use covers a shorter time. It can't cover a connection that the
  service closes in the moment in which a request is sent. 60 seconds is a common limit of servers, so the time stays
  below it (independent review of the pull request, 2026-12-30).
- **Alternatives considered**: no limit. The conversation's end closes everything anyway, but a quiet conversation
  would hold connections for no use.

## The order of the instructions

- **Decision**: no change, one test.
- **Rationale**: `compose_instructions` (`domain/configuration.py`) joins platform rules, global prompt, agent prompt
  and addition. The input is the conversation, then the newest entries. The goodbye adds its note at the end. The SDK
  sends the instructions as a field of its own, before input and tools. How the service puts tools and instructions
  together isn't documented.
- **#613 and #634**, read in their branches on 2026-12-30: #613 adds a fixed line to the platform rules and, for some
  steps, a request at the end of the instructions. #634 adds a language that stays the same during a call. Both keep
  the beginning.

## What the service reports as reused

- **Decision**: log `usage.input_tokens_details.cached_tokens`. Send no marker and no key.
- **Rationale**: [Microsoft's page](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/prompt-caching),
  updated on 2026-11-06, names this field for the Responses API. Reuse needs at least 1,024 tokens and an identical
  beginning. From GPT-5.6 on, the service by default marks the newest message. Our reading of that: later requests of a
  conversation can reuse, and the instructions alone aren't reused in another conversation. Markers can only be set in
  the input, not in the `instructions` field.
- **Sizes**: platform rules, global prompt and prompt as shipped have 2,366 characters for Welcome and 2,561 for
  Routing in voice, and 2,495 and 2,690 in text. That is probably below 1,024 tokens; it wasn't counted in tokens.
- **A missing number**: the SDK turns it into 0. So 0 can also mean that the service reported none. The guide says so.

## Where the choice is stored

- **Decision**: an optional field `model` of an agent with the only value `fast`, in the next free schema version.
- **Rationale**: the description of feature 007 works the same way: the version number rises only when a version has
  the field. #613 and #634 both plan 2.4.0, so the number depends on who merges first.
- **Alternatives considered**: a list of fast agents in the conversation settings. It would lose its entry when an
  agent is deleted or copied.

## How the console learns about the fast model

- **Decision**: an optional entry `fastText` in `/v1/status`.
- **Rationale**: the speech model is reported the same way. Without a fast model, the answer stays identical, so an
  older console keeps working.
- **Alternatives considered**: a setting of the console. It could say something else than the runtime.
