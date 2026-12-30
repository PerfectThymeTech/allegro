# Data

Nothing is stored or sent. The page already knows whether a voice test runs and whether the microphone is on.
The name and the mark are worked out from these two values each time:

| Voice test runs | Microphone | Name | `data-microphone` |
| --- | --- | --- | --- |
| no | any | Start voice | empty |
| yes | on | Mute the microphone | `on` |
| yes | off | Unmute the microphone | `off` |

Every voice test starts with the microphone on, also after a muted one, as today.
