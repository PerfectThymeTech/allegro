# Data Model: Console v2 command palette and keyboard help

Nothing is stored. The configuration keeps its fields.

| Field | Source | Rule |
|---|---|---|
| `CommandPaletteState.results` | Sources, for editors only | Rows of `kind` ("Agent", "Section" or "Setting"), `name` and `href`. Emptied when a load starts. Agents come first, in configuration order, as Agent Studio would show them in this tab (with its unpublished edits), then each section followed by its settings. "Voice" is both a section and a setting; the kind tells them apart. Agents with the same name each keep a row. |
| `CommandPaletteState.status` | Load | `idle`, `loading`, `ready` or `failed`. A source refused for a missing role adds no results and is not a failure. |
| `CommandPaletteState.failed` | Load | Names of the sources that failed, for the message. |
| `SECTION_LABELS`, `SETTING_LABELS` | `state/settings.py` | The names the Channels page shows. The keys match `SECTION_FIELDS`: four sections and every editable setting. Telephony is not included. |

Only the newest load may write these values, so a slow earlier answer can't
replace a later one. A load gives up after 10 seconds, as other reads do.

The search text, the active result and whether the dialog is open exist only in
the browser component. Page results are not part of this state.
