# Contract: The two values and what they change

## Environment file

```json
"model": {
  "audio": { "deployment": "gpt-audio-1.5", "model": "gpt-audio-1.5", "version": "2026-02-23", "sku": "GlobalStandard", "capacity": 1 }
},
"application": { "quality_gate_required": true }
```

The capacity is an example. The rules of each field are in [data-model.md](../data-model.md).

| Value | Setting | Application |
| --- | --- | --- |
| `model.audio` | `CALLER_AUDIO_DEPLOYMENT` = its `deployment` | Runtime |
| `application.quality_gate_required = true` | `CALLER_QUALITY_GATE` = `required` | Console |
| missing, or `false` for the gate | none | – |

## Refusals before a deployment

| Case | `validate_environment.py` names | Terraform |
| --- | --- | --- |
| Speech model without a field, with an unknown one or an invalid value | the field | refuses |
| Speech model with the name of another deployment | `app_environment.model.audio.deployment` | refuses |
| Gate with something other than `true` or `false` | `app_environment.application.quality_gate_required` | refuses what it can't read as one of them |
| Gate without evaluation | `app_environment.evaluation.enabled` | a sentence that names this value |
| Gate without drafts | `app_environment.data_store.drafts_enabled` | a sentence that names this value |
| Gate with the older console | `app_environment.application.management_shell` | a sentence that names this value |

For a missing condition, both say in a sentence that the value is needed because `quality_gate_required` is `true`. If
several are missing, each is named.

## Protected delivery

| Change of the speech model's deployment | Answer |
| --- | --- |
| create, update in place | accepted |
| delete | accepted, also with other accepted changes in the same plan |
| replace, in either order | `terraform_destructive_plan_blocked` |

`text` can still be replaced but not deleted, and `live` neither.

## Runtime

| `CALLER_AUDIO_DEPLOYMENT` | Runtime |
| --- | --- |
| missing | as today; the status has no `audio` |
| a valid deployment name | the status has `"audio": {"deployment": "<name>"}` |
| anything else, also empty | doesn't start: `settings_invalid` |

## Console

| `CALLER_QUALITY_GATE` | Console |
| --- | --- |
| missing | as today, with the same reviewed fingerprint |
| `required`, with evaluation, drafts and the v2 console | starts after a review of the new fingerprint, and enforces the gate |
| `required` without evaluation | doesn't start: `quality_gate_needs_evaluation` |
| `required` without drafts or without the v2 console | doesn't start: `quality_gate_needs_drafts` |
| anything else | doesn't start: `settings_invalid` |

Where it is enforced, the requests, codes and sentences are those of
[the gate's contract](../../465-release-quality-gate/contracts/quality-gate.md).

Compatibility: only additions, and only with a value. Files, settings, status and fingerprints of today stay valid. A console from before this change refuses a status with `audio` and shows the runtime as unreachable, so it is updated before the model is switched on. It also refuses to start with the gate, so the gate needs an image with this change.
