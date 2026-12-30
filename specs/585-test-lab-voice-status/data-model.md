# Data

Nothing is stored. All values live in the open page and end with the voice test.

## Voice status (browser)

| Value | Meaning | Reset |
| --- | --- | --- |
| Last 5 levels | Peaks of the last 20 ms pieces of the microphone, 0 to 1 | muted, end |
| Caller heard at | Time of the last loud level while the caller speaks, or none | muted, 600 ms later, end |
| Packets with sound | Numbers of the packets with sound that haven't been played | played, end |
| Voice heard at | Time when the last packet with sound was played, or none | 600 ms later, end |
| Request open since | Time of the last `started`, or none | 1.5 seconds after `ended`, or earlier when someone speaks after it, end |
| Request ended at | Time of `ended`, or none | the next `started`, end |
| Microphone | on or off | end |

"End" is every end of the voice test, also when the conversation stays on the page. The status is calculated from these values and never kept itself. The page holds at most 0.5 seconds of
sound, so the list of packets stays short.

## Request open (runtime)

One flag for each voice call: a `started` was sent and no `ended` yet. `session.working` stays the truth
about open requests.
