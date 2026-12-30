# Contract: Two text models

Compatibility: only additions, and only with a value or a choice. Files, settings, status and versions of today stay valid and unchanged. A console from before this change refuses a status with `fastText`, and a runtime from before it refuses a version with a choice. So both applications are updated before `text_fast` is added. Going back is the reverse: publish without "Fast", take the value out, then use the earlier images.

## Environment file

```json
"text": { "deployment": "gpt-6.2-sol", "model": "gpt-6.2-sol", "version": "2026-11-17", "sku": "DataZoneStandard", "capacity": 50 },
"text_fast": { "deployment": "gpt-6-luna", "model": "gpt-6-luna", "version": "2026-09-22", "sku": "DataZoneStandard", "capacity": 50 }
```

This is an example. This change adds no value to any file.

**Refusals before a deployment**, in `validate_environment.py` and in the plan, each naming the value:

- a missing, unknown or empty field, or a capacity below 1,
- a deployment type that `text` doesn't accept,
- a name that another deployment of the file has, or `gpt-live-1`.

## Terraform

- Address: `module.model_access.azurerm_cognitive_deployment.text_fast[0]`, created after all other deployments.
- The runtime's container app gets `CALLER_TEXT_FAST_DEPLOYMENT` only with the value.
- Without the value: no resource, no setting and no change in the plan.

## Protected delivery

| Change to `text_fast[0]` | Result |
| --- | --- |
| Create | Accepted, like every new deployment |
| Delete, and the file no longer names it | Accepted, together with the runtime's setting |
| Delete, and the file still names it | Blocked |
| Replace, in either order | Blocked |

Nothing changes for `text`: replacing it is accepted, as before, because a new name needs it, and deleting it stays blocked.

## Status

`GET /v1/status` of the runtime has one more entry when there is a fast model, and otherwise none:

```json
"fastText": { "deployment": "gpt-6-luna" }
```

The console accepts exactly this shape. Its page *Status* doesn't show it.

## Published configuration

```json
{ "agentId": "…", "name": "Routing", "role": "routing", "model": "fast" }
```

The field is optional, `fast` is its only value, and it's in the schema of `code/contracts/configuration.schema.json`.

## Request to the model

The request has the same fields as today. Only `model` differs: it has the name of the strong or of the fast deployment.
No option for reuse is sent.

## Log entry

`test.model.request`, once for each request of an agent, also for its greeting and goodbye. Like every entry, it has
the time of the entry, the service and `kind` (`text` or `voice`). Its own fields are:

| Field | Values |
| --- | --- |
| `role` | `welcome`, `routing`, `goodbye`, `ordinary` |
| `model` | `strong`, `fast`, or `strong_for_fast`: set to "Fast", but there is no second model |
| `first` | `true` for the first request of this agent in the conversation, otherwise `false` |
| `outcome` | `success` with `ready` and `interrupted`, as for a turn; `failure` with the other two |
| `reason_code` | `ready`, `unavailable` (failed), `deadline` (too slow), `interrupted` (cut because the caller went on or the conversation ended) |
| `connection_reused` | `true` if the request used a connection that was already open, `false` if it had to open one |
| `request_seconds` | From the moment the request is ready to the end of the answer, or to the moment when the runtime stopped waiting. A wait for the connection, opening a new one and the write of the admission count too |
| `input_tokens` | After an answer: tokens the model read |
| `cached_tokens` | After an answer: how many of them it reused. 0 also when the service reports none |

- A request that never was sent has no entry, also when it was cut while it waited for the connection. Today's entries
  name such a failure.
- The two token fields are missing when there was no answer or the answer had no usage.
- No name of a deployment, no identifier of an agent and no text.
- `test.usage` and `test.model.failure` stay as they are, and the new entry triggers no alert.
