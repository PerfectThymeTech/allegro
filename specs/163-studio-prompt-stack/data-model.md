# Data — #163

Nothing new is stored. Everything is derived from the loaded configuration, the
unsaved edits and the existing service status.

## Layers

| Order | Layer | Source | Editable here |
| --- | --- | --- | --- |
| Above the voice stack | Voice frontend | `voiceInstructions` | No; not part of the agent's total or preview |
| 1 | Platform rules | `voicePlatformRules` or `textPlatformRules`, plus the announce rule when **Announce agent changes** is on | No |
| 2 | Global prompt | `voiceGlobalPrompt` or `textGlobalPrompt` | No |
| 3 | Agent prompt | `Agent.prompt` | Yes; **Restore default** for pre-defined agents |
| 4 | Addition | `Agent.voiceAddition` or `Agent.textAddition` | Yes; **Add** and **Remove** |

- A setting that isn't stored uses the shipped default, as today.
- A layer's size is its UTF-8 length. A layer with only spaces or line breaks is
  "empty" and is left out of the composed text.
- An addition is "New" when the loaded version has none and "Changed" when the
  loaded text differs. A removed addition has no mark.

## Limits of the agent's own texts

Existing limits, in UTF-8 bytes. A longer text stays in the draft, its size says
that it is over the limit, and publishing refuses it.

| Field | Limit |
| --- | --- |
| `Agent.prompt` | 16,384 |
| `Agent.voiceAddition` | 4,096 |
| `Agent.textAddition` | 4,096 |
| `Agent.description` | 1,024 |

## Total and limit

| Value | Rule |
| --- | --- |
| Total | UTF-8 length of `compose` for the selected mode, "N of 36,864 bytes" |
| Over the limit | For each mode, total above `COMPOSED_LIMIT`; the warning names every such mode |
| Preview | The text of `compose` for the selected mode; sent only while the dialog is open |

## Tab state

Selected mode and open layer. The mode stays when another agent is selected; the
open layer closes. Neither is stored.

## Standard system bar

| Part | Shows | Opens |
| --- | --- | --- |
| Voice | `voice.model` of the service status, or "model unknown"; the name of the configured voice, or of the default voice | Channels, Voice |
| Text | The sizes of the text platform rules and global prompt | Channels, Text |

If the status can't be read, a configured voice is shown by its ID.

## Handover description

| Agent | Shown | Who reads it |
| --- | --- | --- |
| Ordinary | Yes | Colleagues in the same community |
| Ordinary and entry agent | Yes | The same, and that Routing and other communities read the community's routing description |
| Pre-defined | No | |
