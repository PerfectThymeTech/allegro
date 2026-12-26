# Implementation Plan: Test Lab turn trace

**Branch**: `copilot/add-turn-trace-feature` | **Date**: 2026-12-26 | **Spec**: [#141](spec.md)

## Summary

The browser already receives `turn.timing`, checked by the management server, and
drops it. The Test Lab script will match each event to its turn, show it as chips
and fill the **Trace** tab. The server sends tool names the way #142 sends agent
names. The runtime and its event don't change.

Rationale: everything needed is already in the browser, so drawing it there adds no
round trip and keeps the timings in the open page only (FR-010, FR-011). It is also
how Test Lab draws its conversation today. [Rejected alternatives](research.md).

## Technical Context

Python 3.15 with Reflex, plus the page's own JavaScript, tested with pytest and
Playwright. No new endpoint, setting, storage, dependency or infrastructure.

Flow: a turn ends → its chips and a **Show trace** button appear under the caller's
message → the Trace tab shows that turn while it follows the last one → **Show
trace** on an earlier turn opens the tab, shows that turn and marks it → **Show last
turn** goes back to following.

Layout: one row per turn between the caller's message and the reply, aligned with the
reply. Chips wrap; the button is last. In the tab, one block below the other: heading
with **Show last turn**, agents as a path, one bar per phase with tools indented,
total, limits, and for voice the split. At 1180 px or less the side panel sits below
the conversation, as today.

Reading order: caller's message, chips in order (handovers, tools, time), **Show
trace**, reply. In the tab from top to bottom as listed under Layout.

Accessible use: **Show trace** is a normal button named with its turn number ("Show
trace, turn 3") that reports whether it is pressed. The marked turn also says
"Selected". The focus stays on the button; after **Show last turn**, which then
disappears, it moves to the tab's heading. Bars are decoration next to text with the
same values. Chips aren't announced. Nothing is animated.

Checks: failing tests first, for what can break: chip order, late events, events of
an earlier session, interrupted and failed turns, numbers that don't fit, missing
names, what a tester without the editor role receives, and the selection while turns
arrive. One browser journey uses the keyboard. Browser tests wait for what the page
shows, never for a time. See [validation](quickstart.md).

## Design

### Which turn an event belongs to

- **Text**: the first part of a reply ties its message id to the oldest caller message
  that still waits. The event carries the same id. It can therefore arrive late and
  still fill the right turn.
- **Voice**: the event has no id. Caller messages in a row, with no reply or event
  between them, are one turn. An event belongs to the newest turn, because the
  runtime sends it before it forwards the words that start the next one. An event
  that finds no waiting turn is ignored rather than guessed.
- An accepted voice event also ends the caller's open message. Words after it start a
  new message, so the turn that interrupted gets its own chips instead of joining the
  interrupted one.
- A turn ends without timing as FR-008 says. Its row then has only **Show trace**.
- Events that arrive between **Stop** and the end of the session still count. The
  shared script drops them today, so it gets one hook that does nothing on the legacy
  page. Events of another session are refused as today.
- The row and its timing are one element of the conversation. Clearing the
  conversation removes both and resets the selection and the tab. These rows don't
  count against the limit of conversation rows.

### Numbers

- The server already checks the event's shape. The script also checks that the
  numbers fit: no phase ends after the total, a text reply ends at the total, and the
  voice parts add up to it. Otherwise the turn is one without timing.
- An interrupted turn has no total, so its bars are scaled to the end of its last
  phase.
- Chips and limits show seconds with one decimal; the tab shows phases, split and total
  in milliseconds. The target is compared with the exact value.
- The target is one new constant of 2.0 seconds in `targets.py`, which #149 can import.

### Drawing

- The page renders one hidden sample each of `chip`, `waterfall`, `sequence_bar` and
  `meter`. The script copies them and fills in text and widths. The recording clip
  already works this way, and the look stays in the shared components.
- The script sets text only as text, never as markup.
- The Trace tab stays mounted while another tab is open, so it can be filled at any
  time. **Show trace** switches the tab through the page's existing tab state.

### Names

- #142 (PR #389) sends agent names with their revision, and nothing to a tester
  without the editor role. Its `Facts`, `AgentNames` and `labNames` get the tools of
  the same revision. There is no second lookup.
- When names arrive late or are taken away, chips and tab are relabeled in place.
  Without a name they read "Agent" and "Tool".

Impact: Test Lab in Console v2 only. The shared audio script gets one empty hook.
The legacy test page, callers, the runtime, the event and the configuration don't
change. #389 changes the same panel, state and tests, so it merges first; the parts
before it don't touch the panel.

Rollout: with the usual management release; no order with the runtime, which already
sends the event. An older runtime sends none, and turns then show no timing. v2 stays
off everywhere.

Success and failure checks: success is that chips and tab equal the event in every
test. A failure shows as "Timing isn't available for this turn." while the
conversation goes on. No new log or alert, as FR-011 asks.

Recovery: revert the commits. Nothing is stored, so nothing is migrated. Without a
revert, today's console never shows a trace.

## Constitution Check

**Before design.** Enhanced (X), because the names of tools become visible in one more
place and only editors may receive them. Two independent reviews are due before
intent approval: security and privacy, and the owner of the management page.

**Deferral, to be confirmed with the approval.** Principle X lets a person defer these
reviews for an increment that stays switched off. The approval question asks for it by
name. Nothing counts as deferred before that.

| Item | Record |
| --- | --- |
| Why this increment stays inactive | v2 is selected in no environment, and only v2 shows the trace |
| Proof | No checked-in environment, default or image selects v2; the legacy test page passes its tests unchanged |
| Deferred reviews | Security and privacy; management page owner |
| Owner and place | @marvinbuss, in [#299](https://github.com/PerfectThymeTech/allegro/issues/299), against the resulting revision |
| Due | Before v2 is first switched on (#297) or any affected live work |

Pull request reviews aren't deferred.

**Threats and failures.**

- *A tester without the editor role looks for names.* The server sends none, so the
  page has nothing to hide. Ids in the event are as visible as today and aren't shown.
- *A name contains markup.* It is set as text.
- *Something said reaches the trace.* The event has no field for it, and the server
  refuses unknown fields.
- *An event is wrong, late or from another session.* It is ignored or shown as "no
  timing". It never ends the session.
- *Timings stay after a clear.* They live on the removed rows, and a test checks the
  page after clearing.

**After design.** No exception needed. Access is decided on the server (II), docs
change with the code (III), service boundaries stay (IV), tests come first (IX), code
waits for approval (XI), and keyboard, screen reader and both themes are covered
(XVII). The only new parts are four small page modules and one constant (XVI).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Project Structure

Paths are under `code/management/management_app/` unless they start with `docs/` or
`tests/`; `tests/` is `code/management/tests/`.

New:

- `targets.py`: the 2.0 second target.
- `components/lab_turns.py` and `components/lab_turns_js.py`: samples for the chips;
  matching events to turns, checking numbers, chips.
- `components/lab_trace.py` and `components/lab_trace_js.py`: the tab with its
  samples; filling it.

Small shared edits:

- `components/live_audio_js.py`: one empty hook for the event.
- `components/lab_audio_js.py`: call the new parts, tool names, clearing.
- `state/test_session.py`: tools next to the agents, for editors.
- `pages/test_lab.py`: place the samples and the tab, open the tab.

Docs: the Test Lab part of `docs/management-frontend.md`, in text with links to the
existing diagrams, and the lines in `docs/conversation-endpoints.md` and
`docs/testing.md` that this change makes wrong.
