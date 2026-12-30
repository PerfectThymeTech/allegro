# Data

Nothing is stored, sent or logged. All values live in the open page and end with the voice test.

## Volume while the caller speaks (browser)

| Value | Meaning | Reset |
| --- | --- | --- |
| Last 5 levels | The levels of the last 20 ms pieces of the microphone | microphone muted, end |
| Caller loud at | Time of the last piece that reached 0.1 while the caller speaks, or none | 600 ms later, microphone muted, end |
| Allegro heard at | Time when the last packet with sound was played, or none | 600 ms later, waiting sound dropped by the service, end |
| Lowered at | Time when the volume went down, or none | the volume goes up, end |
| Gain node | The volume step of this voice test | end |

"Lowered at" is the whole state: with a time the volume is a fifth, without one it is full.

| From | To | When |
| --- | --- | --- |
| full | lowered | the caller starts while Allegro is heard |
| lowered | full | the caller is quiet for 600 ms, 5 s are over, Allegro isn't heard for 600 ms, the service dropped its waiting sound, or the microphone is muted |

**Mute sound** isn't part of it. It keeps its own volume step, and both apply one after the other.
