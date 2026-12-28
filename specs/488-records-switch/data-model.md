# Data model: Switch conversation records on, with a way back

No stored format changes. These are the two values and what each combination does.

| `data_store.records_storage_enabled` | `application.records_enabled` | Storage, access and alert | Runtime |
| --- | --- | --- | --- |
| missing or `false` | missing or `false` | none, as today | doesn't record |
| `true` | missing or `false` | exist | doesn't record, and answers 503 for records |
| `true` | `true` | exist | records |
| missing or `false` | `true` | refused | refused |

"Storage, access and alert" are the container `conversation-records` with its index, the procedure `textOrder`,
the role and its assignment for the runtime, and the alert `alert-record-drops`.

Integrity: The runtime can record only where the storage exists. A value can't remove the storage. Switching recording off changes no stored record, no expiry and no access.

Transition: Every environment starts in the first row, and nothing has to be moved. Switching on leads to the third row, in one deployment or with a stop in the second row. Switching off and on moves between the third and the second row as often as wanted. Nothing leads back to the first row once the storage exists. Conversation records expire in the second and third row by the same rule, 30 days (tests) or 90 days (others) after their last write.
