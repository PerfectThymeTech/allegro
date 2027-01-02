# Data model: A short summary after each conversation

## Summary

Part of a conversation record. Each text is checked before it is stored, see the [plan](plan.md#runtime).

| Field | Rule |
| --- | --- |
| `reason` | required, one to five words, at most 60 characters |
| `result` | required, one line of at most 160 characters |
| `nextStep` | missing if there is none, otherwise as `result` |
| `openQuestion` | missing if there is none, otherwise as `result` |
| `mood` | required: `good`, `neutral`, `bad` or `not_clear` |

Every text has at least one letter, no digit and no control or invisible character. Empty values are never stored.

## Record

| Field | Rule |
| --- | --- |
| `summary` | optional `Summary`; missing in older records, while a conversation runs and without a summary |

Integrity: A summary belongs to the end for which it was asked. It is stored only if the record still has this turn and has ended. The write names the version of the record that was read, so it can't overwrite a newer one. A goodbye record accepts a changed summary and nothing else. If the record changed in between, or would become too large, the summary isn't stored, and there is no second try.

Transition: Records without a summary stay valid and are never filled in later. When a conversation goes on, its summary is removed, and the next end writes a new one. A summary expires with its record, after 90 days, or 30 for tests. A runtime from before this feature can't read a record with a summary. The runbook says what to do before going back that far.

## Setting

| Name | Rule |
| --- | --- |
| `summaries_enabled` in Terraform, `CALLER_SUMMARIES_ENABLED` in the runtime | `false` if missing; `true` is refused if records are off. While it is `false`, no summary is asked for, stored or sent |

## Log entry

The name is `conversation_record.summary`.

| Field | Rule |
| --- | --- |
| reason | `written` or `failed` |
| duration | milliseconds |
| tokens | whole numbers for the question and the answer |

The entry has a random correlation id and a trace of its own. Neither appears in another entry of the
conversation. It has nothing else: no id of the conversation, no text, no mood and no cause. In the
metrics, `failed` doesn't count as a failure of `record_store`.
