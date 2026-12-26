# Data Model: Console v2 Channels service health and text explainer

No stored data, contract or state field changes. The page reads what
`StatusState` already holds from one answer of `/v1/status`:

| Field | Used for | Rule |
|---|---|---|
| `StatusState.health` | One row per service: name, state, last check or last call | Three rows after a successful check; both models are "Not checked" while the conversation service is unreachable. |
| `StatusState.cards` | Details under each row | Same order as `health`. Holds only the conversation service while it is unreachable, so a row without an entry shows no details. |
| `StatusState.health_error` | Failure with **Retry** | Set when the check itself fails; the rows are cleared. |
| `StatusState.checked_at` | "Checked" line of the card | Time of the latest answer. |

`SettingsState` holds the unpublished edits and is not touched by a check.
