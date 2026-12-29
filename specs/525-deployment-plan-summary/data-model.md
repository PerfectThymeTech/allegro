# Data model: The approver sees what a deployment changes

Nothing is stored in a new or different form. The summary is text that GitHub keeps
with the run.

## PlanSummary

Everything from a plan that may appear in the summary:

| Field | Source in Terraform's JSON | Rule |
| --- | --- | --- |
| `counts` | `resource_changes[].change.actions` | To add, to change, to destroy; see the next table |
| `outputs` | `output_changes` | Number of changed outputs only, without names |
| `address` | `resource_changes[].address` | Once per object; characters that can't be printed become `?` |
| `settings` | Keys of the first level of `change.before`, `change.after` and `change.after_unknown` | Only for a changed object, only `[a-z][a-z0-9_]*`, sorted; in `after_unknown` only `true` at any depth counts |
| `stopped` | The fixed reason code that the log shows already | Only for a stopped plan |

The rest is fixed text.

## Kinds of change

| Actions | Kind in the list | To add | To change | To destroy |
| --- | --- | --- | --- | --- |
| `delete` | Destroyed | 0 | 0 | 1 |
| `delete` and `create`, in any order | Replaced | 1 | 0 | 1 |
| `create` | Added | 1 | 0 | 0 |
| `update` | Changed | 0 | 1 | 0 |
| `no-op`, `read` | Not listed | 0 | 0 | 0 |

With any other action the summary shows no numbers, and the plan is stopped as before.
