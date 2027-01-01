# Data model: No long pause after the first sentence of an answer

Nothing is stored. Two values are added to the turn that the runtime keeps in memory while an answer
is measured (`Turn` in `services/turn_timing.py`):

| Value | Meaning | Set | Rules |
| --- | --- | --- | --- |
| Wait of the rest | Time from the finished answer until the rest is written to the voice | Once, when the rest is given first | Empty without a rest. A second attempt doesn't change it. Logged as `rest_wait_seconds` |
| Rest begun | The words of the rest were heard | By the watch over the rest | Only after the rest was given. The next sound then ends the turn |

`pause` keeps its meaning, the silence before the rest. It now holds the longest silence of at least
0.2 seconds since the rest was given, not the first.

```text
first sentence given → written → rest given → rest begun → next sound: turn completed
                                     └── longest silence kept ──┘
```

An interruption, a newer request, a failure or the end of the call ends the turn at any step, as today.
