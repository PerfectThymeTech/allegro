# Implementation Plan: Test Lab replay and compare

**Branch**: `copilot/feature-replay-and-compare` | **Date**: 2026-12-27 | **Spec**: [#159](spec.md)

## What must never happen

Each line has a test in [tasks.md](tasks.md). Everything below serves this list.

| | Never | What prevents it |
| --- | --- | --- |
| N1 | A stopped or abandoned replay goes on writing or keeps the test slot | **Stop** and leaving end it the way every text test ends, and no further turn is sent |
| N2 | A replay changes, ends or clears the session it came from | The replay has its own connection, turns and elements. The session stays on the page, hidden |
| N3 | A failed turn hides or shifts the turns after it | Each turn is found by its place in the list, not by counting answers |
| N4 | A replay runs on another version than the confirmation says | It always names a version. The server refuses it if that can't be tested, and nothing falls back to live |
| N5 | Someone replays on another person's draft | The request says only "my draft", and the server takes the owner from the session (#347) |
| N6 | A turn is marked although nothing is known to differ | Agents and tools are compared only if the steps of both turns are complete |
| N7 | Conversation text reaches the page's server-side state, a log or an audit record | That state receives the number of turns, never their text |

## Summary

A replay is one more text test in the same browser tab. It uses the existing ticket and
connection, with the version choice of #347, and sends the caller's turns one after the
other. One small function pairs the turns of both conversations and marks differences.

Rationale: everything that a replay needs on the server exists and is checked there, so
only the page changes. A second connection keeps the original session untouched, which
Q1 asks for. [Rejected alternatives](research.md).

## Technical Context

Python and Reflex with the page's own browser code, pytest and Playwright. No new
endpoint, setting, dependency, stored item or infrastructure, and no change to the
runtime.

Flow: Trace tab → **Compare with…** or **Replay as text** → the server reads the versions
again and checks the choice → confirmation → the comparison takes the place of the
conversation → the replay connects, waits for the greeting and sends turn by turn → it
ends or is stopped → **Back to session**.

Layout: both buttons are at the end of the **Trace** tab. If one is off, its reason is
below it. One dialog serves both: **Compare with…** starts with the list of versions,
**Replay as text** names the version. Below come the number of turns, the notices of #347
about this version and the sentence on storage. The comparison is a card in place of the
conversation: heading with both versions, progress with **Stop**, or **Back to session**,
then one block per turn. The original is on the left and the replay on the right, one
below the other when the card is narrow.

Reading order: heading, progress, button, then for each turn its number, the difference,
the caller's words, the original with agent, tools and answer, and the replay with the
same.

Accessible use: the dialog takes the focus, Escape cancels, and the focus returns to its
button. After the start it is on the heading of the comparison, after **Back to session**
on the button that opened it. Each turn is a group with its number as the name.
Differences and failures are words. One polite status line announces the progress and the
end; the answers themselves aren't announced.

Checks: failing tests first, only for what can break: N1 to N7, more than 20 turns, a
full runtime at the start and in the middle, a changed draft, and going on writing after
**Back to session**. The pairing function is tested directly. One browser journey uses
the keyboard in both themes. Browser tests wait for what the page shows. See
[validation](quickstart.md).

## Design

### Pairing ([data model](data-model.md))

- One function takes the turns of both conversations and returns one row per caller turn.
  It knows nothing about the page or the connection.
- Both sides use the turn list of #141 (`LabTurns`). It gets two additions: a turn keeps
  all of the caller's rows, because it keeps only the last one today, and whether it
  failed.
- Agents and tools are compared as sets of ids, so order and repeats don't count and a
  tester without names gets the same marks. Names are shown under the rules of #141.
- If a side has no timing, was interrupted, failed or has shortened steps, the row says
  that agents and tools weren't compared.

### Replay

- It is a small subclass of the shared text and voice engine with its own turn list and
  elements. It never reports to the state of the original session.
- It sends a turn when the one before it was answered or failed. The greeting comes first
  and isn't a turn. A turn above 4 KiB is skipped and says so.
- A turn that the runtime refuses, for example because it is full, arrives as an error
  while the session stays open. The row says so, and the next turn is sent.
- **Stop** drops the waiting answer on the page at once and sends the existing `stop`. The
  server lets the running turn end within 30 seconds, which frees the slot, and then
  confirms. That is how every text test stops today, and it doesn't change. The page
  waits up to 10 seconds for the confirmation, as today.
- Hiding or leaving the page, or losing access, ends the replay with the session and
  clears both.
- The start always names the version, also when it is live. So a publish between the
  confirmation and the start can't change what is tested.

### The session behind it

- The conversation card is hidden, not removed. While a comparison is shown, the engine
  refuses to start, write or choose, so the space bar can't start a voice test and replace
  the session. **New session**, **Revision** and **Voice** are off with one visible reason.
- A replay starts only when no answer is on its way and an ended session has been cleaned
  up. That keeps one turn at a time in the test slot. Writing is possible again after
  **Back to session**, once the end of the replay is confirmed or the 10 seconds are over.
  If the slot is still busy then, the message fails as it does today.
- Today a text session that ends after ten minutes, or loses its connection, is cleared.
  Behind a comparison it is kept read-only with its reason. If access is lost, it is
  cleared as today.

### Versions

- `TestReplayState` uses the state of the page and its `LabServices.view`, so roles,
  drafts, checks and notices are those of #347. It offers the listed versions without the
  one of the session, with **Show more** as in the header. With no other version, the
  button is off and says so.
- The draft counts as the same version only while its saved version equals the one that
  the session was frozen from. The check runs when the dialog opens and again on confirm.

Impact: Test Lab in Console v2 only. Text and voice sessions, today's console, the
runtime, the ticket route, publishing and drafts keep their behavior. #436 changes
`lab_voice.py` and `lab_session.py`; this feature changes neither.

Rollout: management only. v2 stays off in every environment.

Success and failure checks: success is that each caller turn has one row and the replay's
conversation names the confirmed version. Failures show in the row or above the rows, and
as a text test in today's logs and metrics, with ids and codes only.

Recovery: revert the commits. Nothing is migrated. Stored replays are normal text tests
and expire with them.

## Constitution Check

**Before design.** Enhanced (X), because sensitive data is handled differently: the
understood words of a voice session, which aren't kept today, are stored as a text test
once the tester replays them. Two independent reviews are due before approval: privacy,
and the owner of the management page as in #141 and #347.

**Deferral, to be decided with the approval.** Nothing counts as deferred before a
decision on the pull request.

| Item | Answer |
| --- | --- |
| Why it stays inactive | Only the Test Lab page of v2 has the buttons, and v2 is selected in no environment |
| Proof | The existing tests that no checked-in environment, default or image selects v2, and that today's test page is unchanged |
| Deferred reviews | Privacy, management page owner |
| Owner and place | @marvinbuss, in [#298](https://github.com/PerfectThymeTech/allegro/issues/298) as he directed. Earlier Test Lab reviews are in [#299](https://github.com/PerfectThymeTech/allegro/issues/299) |
| Due | Before v2 is first switched on (#297) or any affected live work |

Pull request reviews aren't deferred.

**Threats and failures** beyond N1 to N7.

- *The tester doesn't expect voice words to be stored.* The confirmation says it before
  anything is sent. The words go only to the tester's own text test, under its retention.
- *A caller's words try to steer the agent.* They are the same words with the same
  read-only tools and the same checks as in the first session.
- *A replay costs model calls.* At most 20 turns, one at a time, one replay for each
  confirmation, within the limits of a text test.
- *The page crashes or the network drops.* The server ends the text test as today.

**After design.** No exception needed. Access is decided on the server (II), docs change
with the code (III), tests come first (IX), code waits for approval (XI), and keyboard,
screen reader and both themes are covered (XVII). No setting is added (XVI).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Project Structure

`mgmt/` is `code/management/management_app/`, `tests/` is `code/management/tests/`.

New:

- `mgmt/components/lab_replay_js.py`: the pairing function and the replay in the browser.
- `mgmt/components/lab_replay.py`: buttons, dialog and comparison.
- `mgmt/state/test_replay.py`: versions, checks and names for a replay.
- `tests/unit/test_test_replay_state.py`, `tests/browser/test_test_lab_replay.py`.

Small shared edits:

- `mgmt/components/lab_turns_js.py`: all caller rows of a turn, and whether it failed.
- `mgmt/components/lab_audio_js.py`: hold the session behind a comparison, keep it when it
  ends, and pass on leaving.
- `mgmt/components/lab_trace.py`: the two buttons at the end of the tab.
- `mgmt/pages/test_lab.py`: place the new parts and switch off the header.

Docs: `docs/configuration-guide.md`, `docs/management-frontend.md`, `docs/testing.md`.
