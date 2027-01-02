# Data model: values of a stage

All values are in `<stage>.tfvars.json` or `<root>.azurerm.tfbackend.json`. Nothing is stored
elsewhere, and no value is a secret.

| Field | Type | Rule |
| --- | --- | --- |
| `OwnerState.shared_with` | map of stage to list of object IDs, optional, default empty | Only in the file of `int`. Keys are `dev` or `tst`. Each list has at least one ID in GUID format. No ID occurs twice in all lists and `writer_principal_ids` together, upper and lower case counting as the same |
| `SharingState.shared_from` | text | Only for `dev` and `tst`, and only the value `int`. With it, `state` has just this and the next two fields |
| `SharingState.resource_group_name` | text | Equal to that of `int` |
| `SharingState.storage_account_name` | text | Equal to that of `int` |
| `Bootstrap.shared_private_dns_resource_group_id` | resource group ID, optional | Only for `dev` and `tst`. Equal to the subscription and the network group of `int`. Missing: the stage creates its own zones |
| `Backend.container_name` | text | `tfstate-<stage>` with `shared_from`, otherwise `tfstate` |
| `Backend.key` | text | `<stage>/<root>.tfstate`, as today |

`OwnerState` and `SharingState` are the two forms of the object `state`. The two kinds of sharing are
independent: a stage can use one without the other.

| Derived | Value |
| --- | --- |
| Containers for a sharing stage | `tfstate-<stage>` and `tfplans-<stage>` |
| Zone IDs for a sharing stage | `<group ID>/providers/Microsoft.Network/privateDnsZones/<name>` for all ten names |
| Link names | `link-<purpose>` with own zones, `link-<purpose>-<stage>` with shared ones |
