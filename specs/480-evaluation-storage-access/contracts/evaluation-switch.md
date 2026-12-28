# Contract: The switch for the evaluation storage

## Environment file

```json
"evaluation": { "storage_account": "<name>", "enabled": true }
```

| `evaluation` | Result |
| --- | --- |
| missing or `null` | No storage, as today |
| only `storage_account` | Storage without access, setting and expiry, as today |
| with `enabled: false` | The same |
| with `enabled: true` | The additions below |
| `enabled` is `null`, text or a number | Refused |
| any other key, or no `storage_account` | Refused |
| another environment or region | Refused, as today |

The Terraform validation and `validate_environment.py` give the same answer.

## What `enabled: true` adds

| Part | Exactly |
| --- | --- |
| Setting of the console | `CALLER_EVALUATION_STORAGE=https://<storage_account>.blob.core.windows.net` |
| Cosmos DB grants for the console's identity | `evaluation-control`, `evaluation-records` and `evaluation-audit`, one each |
| Blob grant for the console's identity | `Storage Blob Data Contributor` on the container `evaluation` |
| Default expiry | 2,592,000 seconds on `evaluation-records` and `evaluation-audit` |

The runtime gets nothing. The reviewed fingerprint of the console changes with the setting, so the file needs
the new one in the same change. Otherwise the console doesn't start.

## Delivery

A plan may delete these four grants without `destroy`, all or some of them, also together with creates and
updates. Every other deletion and any replacement is refused with `terraform_destructive_plan_blocked`, apart
from the two exceptions of today.

Compatibility: environment files of today stay valid and give the same plan. The setting exists in the app already and keeps its form. The settings contract of feature 004 stays as it is, and its test names this setting as optional.
