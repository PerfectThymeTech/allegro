# Data Model: Console v2 Channels voice samples

No stored data or setting changes.

| Item | Source | Rule |
|---|---|---|
| `Clip.file` | `management_app/voice_samples/<voice ID>.wav` | WAV, 24 kHz mono 16-bit, at most 8 seconds. Added only after a person listened to it. The folder may be missing or empty. |
| `Clip.list` | The files in that folder | Voice ID to file. The only way from a requested ID to a file. |
| `SettingsState.voices[].sample` | `Clip.list` | True when the voice has a clip. Read when the page loads. |
| `Script.sentences` | Constant in the script | One per catalog language, from the [plan](plan.md#sample-sentences). A catalog language without a sentence stops the script before it connects. |

## Button states in the browser

| State | Shows | Leaves when |
|---|---|---|
| Unavailable | Disabled Play, "Sample unavailable" | The page is loaded again and the clip exists |
| Ready | Play | Pressed → Playing |
| Playing | Stop | Pressed, ended, another starts or the card goes away → Ready; can't be played → Failed |
| Failed | Play, "Sample unavailable" | Pressed → Playing |

Stopping a sample on purpose is never a failure, even while it is still loading.
