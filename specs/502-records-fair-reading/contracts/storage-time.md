# Contract: The storage time of records

Compatibility: The two values keep their names, kinds and defaults, so a file with the defaults or shorter times works as before. A longer time was accepted until now and is refused from now on; no checked-in file has one. Records that were stored earlier with a longer time stay readable until they expire.

| Value under `app_environment.application` | Setting of the runtime | Whole seconds | Default |
| --- | --- | --- | --- |
| `record_test_ttl` | `CALLER_RECORD_TEST_TTL_SECONDS` | 1 to 2592000 (30 days) | 2592000 |
| `record_production_ttl` | `CALLER_RECORD_PRODUCTION_TTL_SECONDS` | 1 to 7776000 (90 days) | 7776000 |

| Where a value is outside its range | Result |
| --- | --- |
| Terraform plan | Refused. The message names both values and both limits |
| Start of the runtime | It starts and takes calls, stores no records and logs `record_settings_invalid` without the value |
| Check after a deployment | Fails, as today for an invalid value, without showing the value |

A missing value and `null` are treated as today.
