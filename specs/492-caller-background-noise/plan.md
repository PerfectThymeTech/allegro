# Implementation Plan: Console v2 · Simulated callers: background noise

**Branch**: `copilot/feature-console-v2-simulated-callers-background-no` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

The management app holds both sides of a voice call and passes the caller's sound on in steps of 20 ms
(#363). For three backgrounds it now adds a short, repeating sound to each step, just before the step
goes to Allegro and to people who listen in. Everything the call decides or measures still uses the
caller's voice without the noise. See [decisions](research.md), [data](data-model.md) and
[checks](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

Rationale: Standard, because Allegro and listeners hear something new and the form gets one line. The sound's format and path, the stored data, roles, settings, dependencies, the runtime and Terraform stay as they are. Going back to the image from before makes every call quiet again.

Checks: the targeted tests in [quickstart.md](quickstart.md) for the level, the loop, unchanged sound with "Quiet", equal times with and without noise, and logs. Then `ci.py check`, the callers' browser journey and the required CI jobs. The sounds are listened to in `int` after the merge.

## Technical Context

Python 3.15 and Reflex. The sounds are WAV files read with the standard library; no dependency is
added. The sound of a call is 16-bit PCM with 24,000 samples a second, one channel. Tests use pytest,
the stand-in for the runtime of #363 and Playwright.

## Constitution Check

Checked before and after design; no violation.

- **II, VII**: no new input, connection or right. The sounds are fixed files. No audio is logged.
- **III**: the documents change in the same tasks as the code.
- **VI**: the three sounds are loaded once and shared by all calls. A call only keeps its place in one.
- **IX**: tests come first in each task, for what can break.
- **XI**: the clarify answers name who decided them. Implementation waits for approval.
- **XIII**: no shared asset and no file of another feature changes.
- **XVI**: one small module, one script and one line of help. The existing mixing of two sounds is reused.
- **XVII**: the line of help is text that belongs to the field, checked with axe.
- **XVIII**: no agent changes. The noise shows how the agents cope and is not a new rule for them.

## Design

### Three sounds from one script

`code/tools/scripts/create_background_sounds.py` makes the three sounds with the standard library and a
fixed start value for the random numbers, and writes `train.wav`, `street.wav` and `office.wav` to
`code/management/management_app/background_sounds/`.

- Each sound is 8 seconds long, 384 KB, and all are equally strong. The level is set when the app
  loads them, so another level needs no new file.
- All of it is filtered noise: a low rumble with soft double beats for the train, a rumble with two
  passing cars for the street, and for the office a soft hum, keys and a murmur. The murmur is noise
  that swells in the rhythm of syllables. No speech goes in, so there are no words to understand.
- The filters run around the end of the sound into its start, so the loop has no seam.

### Names and levels in one place

`services/caller_background.py` holds one table, and nothing else knows a level:

| Background | Below normal speech |
| --- | --- |
| Train, light noise | 20 dB |
| Street | 10 dB |
| Busy office | 10 dB |

Capital letters and spaces at the edges don't matter. For any other text there is no sound.

**Normal speech** is one number beside the table: an average strength of 26 dB below the loudest that
the format can hold. This is an assumption. The real voice of the caller couldn't be measured here, so
in `int` the noise may be louder or quieter against the voice than the table says. After the first
real call this one number, or a level, is changed in this file. The level of a sound is its average
over one whole repetition, because a passing car is louder than the street between two cars.

The files are read and set to their level once, when the app starts. Doing it during a call would take
about 60 ms for each sound, and a call can catch up by only 100 ms.

### Mixing in the call

Only `VoiceCall` in `services/voice_conversation.py` changes. Each step of 20 ms has the caller's voice
and, for a listed background, the next 20 ms of its sound:

| Goes to | Today | With a listed background |
| --- | --- | --- |
| Allegro | the voice | voice and noise |
| Allegro, during the caller's last words | silence | only the noise |
| People who listen in | both voices | both voices and the noise |
| Parts, times, turns, interruptions, silence, endings | the voice | the voice, unchanged |

- **Quiet or other text**: the bytes are passed on as they are, without any calculation.
- **Too loud**: the existing `_mixed` limits a sum to the largest value of the format.
- **Loop**: the length is a whole number of steps, so each step is one ready piece. It starts at the
  same place in every call. After a slow moment it goes on where it was.
- **Load**: one more addition for each step, about 0.07 ms of 20 ms.
- `VoiceCall` already gets the caller with its background. So the code that starts calls, and every
  file of runs, stays untouched (#513).

### Times and turns

The caller's `Speaker` in the app decides when a part starts and stops, and with that the stored times,
the turns and the 15 seconds of silence. It keeps getting the voice before the noise is mixed in. This
matters even for the train: its peaks are above the limit at which the app takes sound for speech, so a
mixed voice would never seem silent. #155 and #374 read the stored times and need no change.

What can still differ is Allegro itself: if the voice model takes noise for speech, it may stop
speaking or answer. The times then show what really happened.

### When both sides are silent

Nothing changes, and no code is needed:

- The runtime doesn't count sound as activity. Its clock for silence starts again only when the voice
  model has written down words of the caller, or while Allegro works or speaks. Today's calls already
  send sound all the time, silence included. So noise alone doesn't keep a call alive, and the runtime
  ends it after the version's limit of silence as today ("Ended by Allegro").
- If the voice model writes down words that nobody said, the runtime does count them. The call then
  goes on, at the longest until the caller's limits of minutes and turns, which the app checks itself.
- The caller still decides again after 15 seconds in which both voices are silent.

## Page

Flow: Open Simulated callers → choose or add a caller → **Background** → the line below it names the backgrounds with a sound → save → **Try one call** → **Listen in**.

Layout: One line of help below the Background field, in the style of the other lines of help: "Only these add a sound to a voice call: Train, light noise; Street; Busy office." The message for an empty field stays below it. At 320 px the line wraps.

Reading order: Label, field, line of help, then the message if there is one.

Accessible use: The field's description names the line of help and then the message, so a screen reader reads both with the field. The line is always visible and doesn't depend on color or a pointer.

## Files

```text
code/tools/scripts/create_background_sounds.py                      new
code/management/management_app/background_sounds/*.wav              new, three files
code/management/management_app/services/caller_background.py        new
code/management/management_app/services/voice_conversation.py       mixing
code/management/management_app/components/caller_editor.py          line of help
code/management/tests/unit/test_caller_background.py                new
code/management/tests/unit/test_voice_conversation.py               extended
code/management/tests/integration/test_voice_calls.py               extended
code/management/tests/contract/test_caller_audio.py                 extended
code/management/tests/voice_double.py                               hears a voice through noise
code/management/tests/browser/test_callers.py                       extended
docs/management-frontend.md, docs/architecture.md                   updated
```

## Risks

- **Nobody has listened to the sounds.** The numbers show level, loop and length, not whether an office
  sounds like one. People listen in `int` (Q3); a sound that doesn't fit becomes a bug.
- **The level against the real voice is assumed**, see above. It is one number to change.
- **A repeating car or key** can be noticed after 8 seconds. That is fine for a test call.
