# Data Model: A model for speech, and the release gate as a switch

Nothing is stored, and no stored item changes. These are the values of the environment file and what they become.

## `app_environment.model.audio`: the speech model

Optional. When it is there, all fields are required, as for `text`.

| Field | Rule |
| --- | --- |
| `deployment` | A valid deployment name, different from `text.deployment` and `live.deployment` |
| `model`, `version` | Not empty |
| `sku` | One of the deployment types that `text` accepts |
| `capacity` | A whole number of at least 1 |

It becomes one deployment in the existing account, the runtime setting `CALLER_AUDIO_DEPLOYMENT` and the status
entry `audio`.

## `app_environment.application.quality_gate_required`: the release gate

Optional, `true` or `false`, `false` by default. `true` needs all of these:

| Value | Must be |
| --- | --- |
| `app_environment.evaluation.enabled` | `true` |
| `app_environment.data_store.drafts_enabled` | `true` |
| `app_environment.application.management_shell` | `v2` |

It becomes the console setting `CALLER_QUALITY_GATE=required` and a part of the reviewed fingerprint.
