# Contract: files of a stage that shares

The fields and their rules are in the [data model](../data-model.md).

```json
{
  "state": {
    "shared_from": "int",
    "resource_group_name": "rg-caller-int-state",
    "storage_account_name": "callerintstate0001"
  },
  "bootstrap": {
    "shared_private_dns_resource_group_id": "/subscriptions/<subscription of int>/resourceGroups/<network group of int>"
  }
}
```

In the file of `int`, only when `tst` is really created:

```json
{ "state": { "shared_with": { "tst": ["<object ID of the deployment identity of tst>"] } } }
```

| Case | Result of `validate_environment.py` |
| --- | --- |
| Sharing test stage with the values of `int` | accepted, without `state.azurerm.tfbackend.json` |
| `int` or `prd` with `shared_from`, or another value than `int` | `state.shared_from`, `invalid_format` |
| `shared_with` in another file than that of `int`, without `shared_from` | `state.shared_with`, `invalid_format` |
| `shared_with` with another key than `dev` and `tst`, an empty list, or an identity that occurs twice or is a writer of `int` | `state.shared_with`, `invalid_format` |
| Another account or group than that of `int` | `state.storage_account_name` or `state.resource_group_name`, `invalid_format` |
| Zones of another group, or shared zones in `int` or `prd` | `bootstrap.shared_private_dns_resource_group_id`, `invalid_format` |
| Another container than `tfstate-<stage>` in a sharing stage | `container_name`, `invalid_format` |
| The same account in two stages without `shared_from` | `state.storage_account_name`, `duplicate_across_environments`, as today |
| `shared_from` together with any field but the group and the account | that field, `unknown_key` |
| `state.azurerm.tfbackend.json` in a sharing stage | that file, `unknown_key` |
| `state` is `null`, a text, a number or a list | the fields of `state`, `missing`, as today |

`load_inputs` refuses the `state` root for a sharing stage. Before a plan or an apply, the delivery script
doesn't ask for the settings of the account in a sharing stage, but checks there, as for every stage, that the
two containers in use aren't public. Terraform refuses `shared_with` and shared
zones for stages that may not use them, and an identity that occurs twice, also without the validator.

Compatibility: All fields are optional. A file without them, such as the one of int, is valid as before and gives the same plan. A file with them isn't valid before this change.
