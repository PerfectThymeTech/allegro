# Data Model: Console v2 command palette and keyboard help

Nothing is stored. The configuration keeps its fields.

| Field | Source | Rule |
|---|---|---|
| `CommandPaletteState.results` | Sources, for editors only | Rows of `kind` ("Agent" or "Setting"), `name` and `href`. Emptied when a load starts. Agents come first, in configuration order, then the settings of each section. Agents with the same name each keep a row. |
| `CommandPaletteState.status` | Load | `idle`, `loading`, `ready` or `failed`. A refusal for a missing role is `ready` without results. |
| `CommandPaletteState.failed` | Load | Names of the sources that failed, for the message. |
| `SECTION_LABELS`, `SETTING_LABELS` | `state/settings.py` | The names the Channels page shows. The keys match `SECTION_FIELDS`: four sections and every editable setting. Telephony is not included. |

Only the newest load may write these values, so a slow earlier answer can't
replace a later one. A load gives up after 10 seconds, as other reads do.

The search text, the active result and whether the dialog is open exist only in
the browser component. Page results are not part of this state.
