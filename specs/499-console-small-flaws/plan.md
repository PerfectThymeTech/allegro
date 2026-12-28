# Implementation Plan: Correct seven small flaws in Console v2

**Branch**: `copilot/fix-console-v2-flaws` | **Date**: 2026-12-28 | **Spec**: [#499](spec.md)

## Summary

Seven corrections in the existing pages and components of the console: four in what
they say or read, three in how they look. See [decisions](research.md),
[data](data-model.md) and [how to verify](quickstart.md).

Rationale: Everything needed exists already: the date form of the inspector, a read of the bell without the one-minute limit (**Retry** uses it) and the status of an ended session. So each correction stays where the flaw is, without new state, settings or routes, as the issue decides.

Checks: The tests for the date, the bell and the message field fail without the correction and pass with it. The tests of the changed pages pass, and so does `ci.py check`. Alignment, the community field and the logo are checked in a browser in both themes. Project checks run the complete suite in CI. See [quickstart](quickstart.md).

Evidence: {"track":"standard","reason":"interaction","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`, with small browser scripts in the
components; pytest and Playwright. No new dependency, state, setting, route,
stored field, permission or log event.

## Design

Flow: Opening the bell reads the list once; closing it doesn't, and the timer and new pages keep their limit of one read a minute. When a session has ended, the message field turns off and says why. **New session** turns it on again.

Layout: The numbers in the list of revisions get one common width, so all titles start at the same place. The mark and the word of the logo sit in the middle of its box, which keeps its size. Nothing else moves.

Reading order: Unchanged.

Accessible use: The status already announces "Ended". If the focus is in the message field at that moment, it moves to **New session**, because a field that is off can't keep it. The field uses the existing look of controls that are off.

All paths are below `code/management/management_app/`.

1. **Date (FR-001)**, `pages/releases.py`: `_detail` uses the mode `datetime`, as
   `pages/studio_inspector/history.py` does, followed by `zone` as before.
2. **Titles (FR-002)**, `pages/releases.py`: the span around the number in `_number`
   gets a minimum width that fits the badge of a three-digit number. The badge
   keeps its own width.
3. **Bell (FR-003)**, `components/notifications.py`: a new event `on_open` runs when
   the panel opens, and only then. `notification_bell` connects it to the existing
   `NotificationsState.retry`, which reads at once. `on_ask` stays with `refresh`.
   A read on opening counts as the last read for the timer.
4. **Message field (FR-004)**, `components/lab_audio_js.py`: `updateComposer` turns
   the field off and changes its placeholder while the status is `ended`, the
   cleanup is complete and nothing can be written. In every other case where nothing
   can be written, it stays read-only as today. The normal placeholder is read
   from the page once, so `pages/test_lab.py` stays its only source. If the field had
   the focus, it moves to **New session**. `startFresh` updates the field before
   it puts the focus there.
5. **Texts (FR-005)**: the sentences become
   - `pages/conversations.py`: "Only their owner can see test transcripts, and they
     are deleted automatically."
   - `pages/test_console.py`, `TEXT_RETENTION_NOTICE`, below the message field: "Only
     their owner can see text test conversations, and they are deleted automatically."
   - `state/test_session.py`, `TEXT_KEPT`, in the facts of the session: "Only its owner
     can see the conversation, and it is deleted automatically."
   - `components/lab_replay.py`, confirmation of a replay: "Only you can see it, and it
     is deleted automatically."
6. **Community (FR-006)**, `pages/agents.py`: the option "Lifecycle" is rendered only
   for an agent whose `protected` is true. The field stays off for those agents.
7. **Logo (FR-007)**, `components/brand.py`: the drawing area of the word ends where
   the word ends, and the box centers its content. The box stays 240 px wide.

`docs/management-frontend.md` says when the bell reads, in the text and in its
sequence diagram. `docs/development-setup.md` loses its 30 days.

## Constitution Check

Before and after design: no violation. No check of roles or ownership changes
(I, II, IV, V), and nothing new is logged (VII). Failing tests come first (IX), the
documentation changes with the code (III), and nothing is added without a use here
(XVI). The focus isn't lost and the field says why it is off (XVII). Other features'
directories and shared assets stay unedited (XIII). A person approves before code (XI).
