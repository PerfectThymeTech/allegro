# Data model

No application data changes. Terraform manages these objects:

| Field | Rule |
| --- | --- |
| `Setting.monthly_model_budget` | Optional number, no default, more than 0 |
| `Budget.amount` | The value of the setting. Without it, there is no budget, and there is never more than one for each environment |
| `Budget.filter` | Exactly one resource: the account with the models |
| `Budget.notifications` | Exactly two, for actual cost at 80 % and 100 %, to the existing action group |
| `Budget.start` | The first of the month of the plan that creates it, unchanged afterwards |
| `DependencyAlarm.threshold` | 0, so the first event fires |

The latency alarm is deleted.

Integrity: The scope and the filter of the budget come from Terraform and not from the environment file. The delivery accepts the deletion of the latency alarm and of this budget only by their full addresses.

Transition: The budget goes from "none" to "active" when the setting is added, and back when it is removed. A new amount changes it in place. The end of a month resets its cost, not the object. The latency alarm goes from "active" to "deleted" with the first deployment. Nothing has to be migrated.
