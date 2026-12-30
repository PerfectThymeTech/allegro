# Contract: The voice models of an environment

## Environment file

```json
"model": {
  "live": { "deployment": "gpt-live-1", "model": "gpt-live-1", "version": "2026-09-10", "sku": "GlobalStandard", "capacity": 10 },
  "live_alternate": { "deployment": "gpt-live-1.1", "model": "gpt-live-1.1", "version": "2026-11-19", "sku": "GlobalStandard", "capacity": 10 },
  "live_in_use": "gpt-live-1.1"
}
```

The capacity is an example. The rules of each field are in [data-model.md](../data-model.md).

| File | Runtime gets |
| --- | --- |
| as today | no new setting |
| with `live_alternate` only | no new setting; one more deployment |
| with `live_in_use` as above | `CALLER_LIVE_DEPLOYMENT` and `CALLER_LIVE_MODEL`, both `gpt-live-1.1` |

## Refusals before a deployment

| Case | `validate_environment.py` names | Terraform |
| --- | --- | --- |
| A field is missing, unknown or invalid, or the model isn't one of the three | the field | refuses |
| A deployment name is used twice | the `deployment` of the later one in the order text, `live`, `live_alternate`, `audio` | refuses |
| The text or speech model's deployment is called `gpt-live-1`, also when no voice deployment is | its `deployment`, as today | refuses |
| `live_in_use` names no voice deployment of the file | `app_environment.model.live_in_use` | refuses |
| `live` is missing and `live_in_use` too, with `live_alternate` there | `app_environment.model.live_in_use` | refuses |
| Both places are missing | `app_environment.model.live` | refuses |

## Protected delivery

| Change of a voice deployment | Answer |
| --- | --- |
| create, update in place, new address in the state | accepted |
| delete, and the runtime uses it neither before nor after | accepted, also with other accepted changes |
| delete, and the runtime uses it before or after | `terraform_destructive_plan_blocked` |
| delete, and the plan doesn't show what the runtime uses | `terraform_destructive_plan_blocked` |
| replace, in either order | `terraform_destructive_plan_blocked` |

A reviewed plan that removes the whole environment stays as it is.

## Runtime

| Settings | Runtime |
| --- | --- |
| neither | as today, with `gpt-live-1` |
| both valid | requests the deployment, with the words for the model |
| only one, an empty one, an unknown model, an invalid name, or the name of the text or speech model's deployment | doesn't start, with `settings_invalid` |

## Session

| Part | `gpt-live-1` | `gpt-live-1.1` and `gpt-live-1.2` |
| --- | --- | --- |
| `model` in `session.start` | name of the deployment | name of the deployment |
| `model` in `session.started` | name of the deployment or of the model | the same |
| `Generate <\|SpawnThinking\|>` | unchanged | `Delegate to the backend` |
| `Do not generate <\|SpawnThinking\|>` | unchanged | `Do not delegate` |

The last two rows apply only to the texts named in [data-model.md](../data-model.md#voice-texts).

## Status

`voice.model` of `GET /v1/status` is the name of the deployment in use. No field is added.

Compatibility: only additions, and only with a value. Files, settings, requests, instructions and the status of today stay valid and unchanged, and an older console shows any name. An older runtime ignores the two settings and keeps using `gpt-live-1`, so it is updated before the switch.
