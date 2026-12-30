# Data Model: Use GPT-Live 1.1 and switch between voice models

Nothing is stored, and no stored item changes. These are the values of the environment file and what they become.

## `app_environment.model.live` and `app_environment.model.live_alternate`: the two places

Both are optional, but at least one must be there. When one is there, all its fields are required and no other is
allowed.

| Field | Rule |
| --- | --- |
| `deployment` | A valid deployment name, different from every other deployment of the environment |
| `model` | `gpt-live-1`, `gpt-live-1.1` or `gpt-live-1.2` |
| `version` | Not empty |
| `sku` | One of the deployment types that are accepted for `live` today |
| `capacity` | A whole number of at least 1 |

The name `gpt-live-1` stays reserved for a voice deployment, because the runtime refuses it for the text model.

## `app_environment.model.live_in_use`: the one that speaks

Optional. The `deployment` of one of the two places. Without it, `live` is used. If `live` is missing, it's required.

## Settings of the runtime

| Setting | Value | Rule |
| --- | --- | --- |
| `CALLER_LIVE_DEPLOYMENT` | `deployment` of the one in use | A valid name, different from the text and speech model's deployment |
| `CALLER_LIVE_MODEL` | `model` of the one in use | One of the three models |

Both or neither. Without them, both are `gpt-live-1`. Terraform leaves them out when both would be `gpt-live-1`.

## States of a voice deployment

| From | To | How |
| --- | --- | --- |
| not there | there, not in use | Fill a place and deploy |
| there, not in use | in use | Name it in `live_in_use` and deploy |
| in use | there, not in use | Name the other one and deploy |
| there, not in use | not there | Take it out and deploy |

There's no direct way from *in use* to *not there*. The delivery blocks it.

## Voice texts

| Text | Sent to `gpt-live-1` | Sent to a later model |
| --- | --- | --- |
| Shipped text of this or an earlier release | unchanged | with the words for the model |
| Own text | unchanged | unchanged |
| Fixed sentences of the runtime | unchanged | with the words for the model |
| Description of a community, language and mood of a caller | unchanged | unchanged |
