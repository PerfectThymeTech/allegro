# Implementation Plan: Mute works while audio is still waiting to be sent

**Branch**: `copilot/fix-mute-functionality-bug` | **Date**: 2026-12-27 | **Spec**: [#400](spec.md)

## Summary

`mute()` ends the test when the socket still holds data. It now mutes at once,
keeps the audio that is already waiting, and checks once, 2 seconds later,
whether that audio has left.

Rationale: The voice engine has one `mute()` for every control, so one correction there covers **Mute**, the mic button and the Space key.

Checks: The test table fails before the fix and passes after it, the browser tests of the Test Lab and the test page pass with their workarounds removed, and so do ci.py check and ci.py quick; Project checks run the complete suite.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`; the voice engine is browser
JavaScript in `components/live_audio_js.py`. No new dependency, setting or message.

## Design

- **Mute at once** (`mute()`; FR-001, FR-003, FR-005): the check for waiting
  data goes away. The rest already stops capture: a new capture epoch makes the
  engine refuse audio recorded after the press.
- **Keep what waits** (`mute()`; FR-002): `mute()` no longer removes audio from
  the engine's queue. Each piece already has its sequence number, and the
  runtime ends a call when a number is missing.
- **The 2-second limit** (FR-004): the engine counts the bytes it hands to the
  socket. A press that mutes notes the count at which everything waiting has
  been handed over. A timer 2 seconds later compares it with the bytes handed
  over minus `bufferedAmount`, and stops the test as "unavailable" if they fall
  short. The socket sends in order, so later messages don't disturb the result.
  Each press has its own timer, and `stop()` clears them. When the runtime starts
  a new generation, the engine drops queued audio of the old one, as today; those
  bytes count as gone, so they can't end the test.
- **No earlier end** (`enqueue()`, `drain()`; FR-004): an entry in the queue
  normally may wait 1 second. During the 2 seconds, entries may wait at least
  until they are over. The 32 KB limit stays.
- **Tests** (SC-001, SC-002): one table in `tests/browser/test_test_lab.py` on
  the `voice_clock` fixture, with a socket that the test drains by hand. Its
  rows are the four scenarios; the second also covers a piece in the engine's
  queue and a message sent after the press. `empty_socket` and
  `press_mute_when_no_audio_is_queued` go away.
- **Documentation**: `docs/configuration-guide.md` describes the limit, and
  `docs/testing.md` loses the sentence about the workaround.

| Alternative | Why not |
| --- | --- |
| Wait until `bufferedAmount` is 0 | Messages sent after the press can keep it above 0 while the assistant speaks, and the test would end wrongly |
| Remove waiting audio from the engine's queue | Leaves a gap in the sequence numbers, and the runtime ends the call |
| Delay the mute until the audio has left | The microphone would stay on after the press |

## Constitution Check

Checked before and after the design.

- **II**: audio recorded after the press never leaves the page.
- **III**: the two documents change together with the fix.
- **IX**: the test comes first, and the ledger records that it fails without the fix.
- **X, XI**: the ledger names the decisions and who made them. Nothing is built
  or merged before a person approves it.
- **XIII**: `spec.md` replaces the contract sentence of issue 132. That
  feature's directory isn't edited.
- **XIV**: separate agents review the change, and a person merges it.
- **XVI**: one counter and one timer per press, no new abstraction.
- **XVII**: names, states and keyboard use of the controls stay as they are.
- Not affected: I, IV, V, VI, VII, VIII, XV, XVIII.

## Rollback

Revert the pull request. No data or configuration needs to be restored; **Mute**
can then end a test again.
