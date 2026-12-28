# Data: background noise

Nothing is stored that wasn't stored before. A caller's background is the text of the existing form,
and saved callers stay valid.

| Data | Where | Rules |
| --- | --- | --- |
| Background | Caller, `persona.background`, already there | Any text up to 200 characters. Three texts have a sound |
| Sound | `management_app/background_sounds/*.wav`, part of the app | 16-bit PCM, 24,000 samples a second, one channel, 8 seconds (400 steps of 20 ms) |
| Name, file and level | One table in `services/caller_background.py` | Each suggested background except "Quiet" is in it, and nothing else |
| Reference for normal speech | One number in the same file | 26 dB below full scale |
| Place in the sound | Memory of a running call | Starts at 0, ends with the call |

The mixed sound of a call exists only in memory while it is passed on. It is never stored or logged.
