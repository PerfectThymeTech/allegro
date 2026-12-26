# Data Model: Console v2 Channels page

No stored data changes. `conversationSettings` keeps its fields, limits and
defaults. The page state gains these display values:

| Field | Source | Rule |
|---|---|---|
| `SettingsState.voices` | Voice catalog in the service status | ID, name, language, known accent and presentation, default mark. Empty when the service is unreachable. |
| `SettingsState.voice_language` | Editor | "All" or a catalog language. Affects which cards show, never the selected voice. |
| `SettingsState.section` | Editor or a refused publication | `voice`, `text`, `handovers` or `service`. Starts at `voice`; a refusal opens the first section with an error. |
| `SettingsState.changed` | Draft, loaded revision, service defaults | One mark per editable setting; a section is marked when any of its settings is. An unknown default never counts as a change. |
| `SettingsState.reset_id` | Load, restore, publish | Rises when the server value must replace what a control shows. |

Unknown defaults (service unreachable) are never shown as numbers.
