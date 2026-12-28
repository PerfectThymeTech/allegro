# Contract: The two values in the environment file

Compatibility: The new value is optional, and a file without it works as before. A file that sets only `records_enabled: true` was accepted until now and is refused from now on; no checked-in file does that. `CALLER_RECORDS_ENABLED` and the outputs of Terraform keep their names and meanings.

| Value under `app_environment` | Kind | Default | Controls |
| --- | --- | --- | --- |
| `data_store.records_storage_enabled` | `true` or `false` | `false` | Storage, access and alert |
| `application.records_enabled` | `true` or `false` | `false` | `CALLER_RECORDS_ENABLED` of the runtime |

`null` counts as missing everywhere.

| File | Terraform plan | Test of the checked-in files | Check after a deployment |
| --- | --- | --- | --- |
| Recording without storage | refused, names both values | fails, names the file | fails |
| Either value `true` outside `int` | not checked | fails, names the file | fails |
| A value of the wrong kind, such as `"true"` or `1` | the rules of Terraform's types | fails, names the file | fails |
| The runtime's setting differs from the file | not checked | not checked | fails, as today |

The check after a deployment reports the first three rows as `invalid conversation record settings`, the text it
has today, and never prints a value.
