# Data Model: A fast model for Routing and Welcome, and quicker model requests

Integrity: the choice is one optional field with one allowed value, checked by the strict models of both applications. A version without it keeps its bytes, its schema version and both of its hashes. A version with it has the field in its hashes, like every other field of an agent.

Transition: no stored item is changed or copied. A version gets the field only when an editor chooses "Fast" and publishes. Choosing "Thorough" and publishing makes a version without the field, which earlier releases can read again.

## `app_environment.model.text_fast`: the second text model

Optional. When it's there, all fields are required and no other is allowed.

| Field | Rule |
| --- | --- |
| `deployment` | A valid deployment name, different from every other deployment of the environment, and not `gpt-live-1` |
| `model` | Not empty |
| `version` | Not empty |
| `sku` | One of the deployment types that are accepted for `text` today |
| `capacity` | A whole number of at least 1 |

## Setting of the runtime

| Setting | Value | Rule |
| --- | --- | --- |
| `CALLER_TEXT_FAST_DEPLOYMENT` | `deployment` of the second text model | A valid name, different from the text, voice and speech deployments. Empty or invalid: the runtime doesn't start |

Without it there is no second model. Endpoint, sign-in and thinking time are those of the present text model.

## The choice of an agent

| In Agent Studio | Stored | Answers |
| --- | --- | --- |
| Not chosen, shown as "Thorough" | no field | Strong model |
| "Thorough" | no field | Strong model |
| "Fast" | `"model": "fast"` | Fast model, or the strong one if the environment has no second |

- Every role can have the field, also Goodbye.
- Every other value is refused, also `null` in a published version.
- The schema version rises to the next free one, 2.4.0 on today's `main`, only when an agent has the field.
- People who can only test don't get the field, as with the description of an agent.

## Suggestion

Worked out when the page is shown and never stored: "Fast" for the roles `welcome` and `routing`, "Thorough" for
`goodbye` and `ordinary`.

## Which model a request uses

| Request | Model |
| --- | --- |
| Each step of a turn | Choice of the agent that is responsible at this step |
| Greeting | Choice of Welcome |
| Goodbye | Choice of the Goodbye agent |
| Check before a voice call starts | Strong |
| Shortening a long conversation | Strong |
| Judges, words of simulated callers | Strong |

## A connection

| From | To | When |
| --- | --- | --- |
| none | in use | A request finds no free one. Before it looks, it waits for at most 50 ms if the last answer is still being read |
| in use | free | The whole answer was read |
| in use | closed | The request was cut or failed on the way, or its answer broke the size limit |
| free | in use | The next request of the same conversation, to either model |
| free | not used again | 45 seconds without use |
| free or not used again | closed | Closed by the service, or the conversation ended. One that isn't used again is also closed by the next request |
