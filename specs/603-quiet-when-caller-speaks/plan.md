# Implementation Plan: Allegro gets quiet at once when the caller starts to speak

**Branch**: `copilot/feature-allegro-quiet-immediately` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

The page already knows how loud the microphone is and when Allegro is heard. One small class in the
browser uses both to choose between two volumes, full and a fifth. A second volume step in the path of
the sound carries it out, so **Mute sound** and the end of a test keep their own. Only the console changes.
See [decisions](research.md), [data](data-model.md) and [checks](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

Rationale: Standard. A voice test in Test Lab sounds different while the caller speaks. No message, permission, stored data, log, setting, dependency or Terraform changes, and the previous console image restores the old sound.

Checks: the tests in [quickstart.md](quickstart.md), first of all one browser test with a made-up microphone signal, then `ci.py check` and the required CI jobs.

## Technical Context

Python with Reflex, and the existing browser code of Test Lab with the Web Audio functions of the
browser. No new dependency. Nothing is stored. Tests use pytest and Playwright with a stopped clock.

**Time**: the volume starts to go down after three loud pieces of 20 ms and is down about 30 ms later.
That is calculated as about 0.1 s, so about 0.1 s of the 0.2 s in FR-001 is left for the browser and the
device.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing console only. No Terraform and no new service.
- **II, VII**: no new input or permission. Nothing is sent, stored or logged (FR-010).
- **III**: the task that changes the sound also changes the documents.
- **V, XVI**: the browser code stays in the Python components that hold it today. The level of the
  microphone and the played sound are reused. The one new class traces to FR-001 to FR-008.
- **VI**: no timer and no new message. The work is a few comparisons for each piece of 20 ms.
- **IX**: the failing test comes first.
- **X, XI**: Standard. A person answered Q1 to Q4, Q5 to Q7 are named agent decisions, and implementation
  waits for approval.
- **XVII**: see *Page*.
- **XVIII**: no agent changes.

## Design

### 1. When the volume goes down and up

A new `components/lab_volume_js.py` holds the class `LabVolume`. It is wired like `LabStatus`: the Lab
budget in `components/lab_audio_js.py` gives both the level of each microphone piece and each played packet
with sound, and the engine gives both the state of the microphone. The budget also tells `LabVolume` when
the service dropped the waiting sound (`reset`).

| Moment | Rule |
| --- | --- |
| The caller starts | 3 of the last 5 levels reach 0.1, and before that the caller was quiet for 0.6 s |
| Allegro is heard | A packet with sound was played in the last 0.6 s |
| **Down** to 0.2 | The caller starts while Allegro is heard |
| **Up** to 1 | The caller has been quiet for 0.6 s, or 5 s have passed since it went down, or the microphone is muted |
| **Up** to 1, quickly | Allegro hasn't been heard for 0.6 s, or the service dropped its waiting sound, for example at a handover. Nobody hears this, and what comes next starts at full volume |

"Quiet" means that no level reaches 0.1. The rules look only at the start of the caller. So a caller who
already spoke when Allegro began lowers nothing, and neither does a noise that goes on after the 5 s,
until 0.6 s without it have passed (Q5).

The rules run at each microphone piece and at each played packet. A packet lasts at most 40 ms, so they
run often enough while Allegro is heard, and no timer is needed.

### 2. How the volume changes

`LabVolume` has its own gain node between the existing one and the loudspeaker:

```text
playback → existing gain (Mute sound, start, end) → new gain (caller speaks) → loudspeaker
```

The existing node is written directly in five places. If both shared it, a direct write and a running
ramp could undo each other. With two nodes, silent stays silent, whatever the caller does (FR-007).

The node changes with `setTargetAtTime`, which starts at the present value. So there is no jump, also
when the caller starts again while the volume rises. It is called only when the volume has to change.

`components/live_audio_js.py` gets one small function, `speaker(context)`. It returns what the sound is
connected to: the loudspeaker, as today. Only Test Lab returns its own node, which it connects to the
loudspeaker. The function is called before the existing gain is created, because the test of **Mute
sound** looks at the gain that was created last. The previous test page and the replay keep the loudspeaker.

### 3. The numbers in one place

All at the top of `components/lab_volume_js.py`, so that they can be adjusted after the test with real
loudspeakers:

| Constant | Value | Meaning |
| --- | --- | --- |
| `LAB_QUIET_SHARE` | 0.2 | Lowered volume, as a share of the full one |
| `LAB_QUIET_CALLER_LEVEL` | 0.1 | Level at which the caller counts, about three times that of "Hearing you" (0.03) |
| `LAB_QUIET_PAUSE_MS` | 600 | Quiet time that ends the caller's or Allegro's speech |
| `LAB_QUIET_LIMIT_MS` | 5000 | Longest time at the lower volume |
| `LAB_QUIET_DOWN_S` | 0.01 | Speed down: about 95 % of the way in 0.03 s |
| `LAB_QUIET_UP_S` | 0.15 | Speed up: about 95 % of the way in 0.45 s |

### 4. What stays

All of Allegro's sound is still played and confirmed to the service as today, only quieter. So nothing is
lost, and the recording and the measured times don't change. The class starts anew with each voice test
and is empty after its end.

## Page

Flow: Allegro speaks → the caller starts → the volume goes down → either Allegro's sound ends, and the next answer starts at full volume, or the caller is quiet for 0.6 s and the volume rises again.

Layout: Unchanged. No text, control or color is added.

Reading order: Unchanged.

Accessible use: Nothing new is announced, because only a volume changes and the status says what goes on, as today. A screen reader speaks at its own volume. **Mute sound** and the volume of the device stay in the user's hands.

## Rollout and recovery

Merging deploys nothing. Only the console has to be deployed. The previous image restores the old sound.
After the next deployment to `int`, the maintainer makes one voice test with real loudspeakers
([quickstart.md](quickstart.md)). It doesn't block the merge.

## Project Structure

```text
code/management/management_app/components/lab_volume_js.py       new: rules, numbers and the volume step
code/management/management_app/components/lab_audio_js.py        uses it
code/management/management_app/components/live_audio_js.py       speaker(context)
code/management/tests/browser/test_lab_quieter_voice.py          new: all cases
code/management/tests/browser/test_lab_voice_status.py           stand-in for the sound only
docs/management-frontend.md, docs/configuration-guide.md, docs/testing.md
```

## Risks

- **The level 0.1 doesn't fit real loudspeakers.** Too low: Allegro's echo makes it quieter. Too high: soft
  callers are missed, and Allegro stops as today. Only a test with real loudspeakers shows it, and only one
  constant changes.
- **PR #607 changes the name of the microphone button.** This plan doesn't touch that name. If both change
  the same file, the one that merges second takes over the other's lines.
