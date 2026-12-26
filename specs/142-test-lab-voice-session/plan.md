# Implementation Plan: Test Lab voice choice and Session tab

**Branch**: `copilot/feature-console-v2-test-lab-voice-choice` | **Date**: 2026-12-26 | **Spec**: [#142](spec.md)

## Summary

Add one optional field, `voice`, to the signed start permit on both sides. The
management server checks it before signing and the runtime checks it again, then
opens the voice connection with it. In Test Lab, a voice picker sets it and the
Session tab shows the facts of the session. The server gives agent names and
settings to editors only.

Rationale: the permit is already signed, single use and limited to one session,
so a voice inside it can't reach callers or other testers. Everything else reuses
what Test Lab has: its session snapshot, its "stop, clean up, start fresh" path
and the revision reader. [Rejected alternatives](research.md).

## Technical Context

Python 3.15, FastAPI and Reflex, with pytest and Playwright. No new endpoint,
setting, storage, dependency or infrastructure.

Flow: open `/test` → pick a voice (optional) → press the microphone → the browser
sends the voice with the ticket request → management checks it and signs it → the
runtime checks it and opens the voice connection. Picking another voice in a
running voice session asks first; confirming stops the session, waits for cleanup
and then waits for the microphone.

Layout: **Voice** sits left of **New session** in the page header. The composer is
the microphone, the message field and the send button in one row, with the
keyboard hints below. The thread has no frame. **Session** is one row per fact,
with the copy button after the id. At 1180 px or less the side panel moves below
the conversation, as today.

Reading order: header with **Voice** and **New session**, session bar, thread,
composer (microphone, field, send, hints), side panel with the Session tab.

Accessible use: the picker is a labeled list that works with the arrow keys. While
disabled, its reason is visible text linked to the button. The restart dialog
takes the focus and Escape cancels. Focus goes back to **Voice** after a cancel and
to the microphone after a confirmed restart. Copy buttons say what they copy, and
the result is announced once.

Diagram: update the flowchart in the Test Lab section of
`docs/management-frontend.md` with "another voice" as a second way into the
existing confirm step ([Q2](questions.md)). No second diagram.

Diagram index: no change. The diagram stays where it is, and no diagram is added.

Checks: failing tests first, only for what can break. They cover the voice
reaching only its session, refused voices and permits, restart and cancel, a
failed copy, and what a tester without the editor role receives from the server.
One browser journey uses the keyboard in both themes. See
[validation](quickstart.md).

## Design

### Voice in the permit

- `StartPermit` gets an optional `voice` in `management_app/models/test_session.py`
  and `caller_runtime/domain/conversation.py`. It is left out when unset, so a
  permit without a voice is byte for byte what it is today. A voice on a text
  permit, or an explicit `null`, is invalid. [Contract](contracts/start-permit-voice.md).
- `TicketRequest` gets the same optional field. With a voice, the ticket route
  reads the catalog from the runtime's status before signing. An unknown voice is
  refused with 422. If the catalog can't be read, the answer is 503. Without a
  voice, the route does no extra work.
- A repeated request with the same id but another voice is a conflict (409), as
  for `record`.
- The runtime refuses a permit whose voice isn't in `domain/voices.py`. Unlike a
  damaged `recording`, which only turns recording off, a bad voice refuses the
  session.
- `composition.py` passes the permit's voice to the voice connection instead of
  the revision's. That is the only use. The voice isn't written to the session
  slot, the revision or any store. `settings` on the conversation endpoints stays
  refused.

### Facts and access

- `ConsoleSnapshot` gets `conversationId` and `voice`. For voice, the conversation
  id is the session id that the page already has. For text, the relay sends it to
  the page once, in a new `conversation.started` message
  ([contract](contracts/conversation-started.md)).
- A new state module, `state/test_session.py`, reads the published revision when
  the page opens and before each start, and the session's own revision by its id
  once the session is ready. It works out what this person may see **on the
  server**:

  | Fact | Editor | Tester without the editor role |
  | --- | --- | --- |
  | Agent names | Sent, for that revision | Not sent; "Agent" |
  | Revision's voice | Sent by name and marked | Not sent; "Published voice" |
  | Idle timeout | Sent | Not sent; no row |
  | Revision, conversation id, picked voice, retention | Shown | Shown |

  The role is checked again on every read. Settings that a revision leaves out
  take the runtime's defaults from its status.
- The page hands the names to the audio script, which already knows how to use
  them for one revision (`labNames`), without restarting its engine.
- Today only editors can open Test Lab (`TESTER_ONLY_TESTS = False`). The table
  holds for the day that changes.

### Picker, restart and copy

- The browser sends the picked voice that the **Voice** button shows, and reports it
  back in the snapshot, so the Session tab names what was really requested. Without
  a pick it sends no voice.
- The list is grouped by language, like in Channels. For a tester without the
  editor role, it starts with "Published voice", which is the way back to it. Picking the revision's voice by name stays a
  pick for them, so the page doesn't reveal which voice is published.
- The restart dialog reuses the engine's replacement path. The voice changes only
  on confirm. That path already waits for the microphone and clears the
  recording choice.
- Copying runs in the browser's click handler, so it counts as the tester's own
  action. The result appears in the shared confirmation message.

Impact: Test Lab in Console v2, the ticket route and the runtime's permit check.
Callers, today's test page, the configuration and evaluation runs keep their
behavior. The shared audio script learns one message and two snapshot fields.
#359, #364 and #362 touch nearby files, so shared edits stay at a few lines.

Rollout: runtime first, then management, in the usual release. A runtime without
this change refuses a permit with a voice, which is safe; permits without a voice
work in every combination. Management and its browser code ship together. A page
left open during the release needs a reload. v2 stays off everywhere.

Success and failure checks: success is that the runtime opens the voice connection
with the picked voice while the next session without one uses the revision's.
Failure shows as a refused ticket or permit in the existing logs and metrics, and
as today's notice on the page. No new alert is needed while v2 is off.

Recovery: revert the commits, management first. Nothing is stored, so nothing is
migrated. To stop the feature without a revert, keep or select today's console: it
never sends a voice.

## Constitution Check

**Before design.** Enhanced (X), because the permit contract and the visibility of
names and settings change. Two independent reviews are due before intent approval:
security and privacy, and the owner of the management page.

**Deferral, to be confirmed with the approval.** The guidance on this pull request
asks to defer the security review to
[#299](https://github.com/PerfectThymeTech/allegro/issues/299), but says its
answers aren't @marvinbuss's personal decisions. Principle X wants a person to
defer reviews, so the approval question asks for it by name. Nothing counts as
deferred before that.

| Item | Record |
| --- | --- |
| Why this increment stays inactive | v2 is selected in no environment, and only v2 can send a voice |
| Proof | No checked-in environment, default or image selects v2; today's page sends no voice; a permit without a voice is unchanged |
| Deferred reviews | Security and privacy; management page owner |
| Owner and place | @marvinbuss, in #299, against the resulting revision |
| Due | Before v2 is first switched on (#297) or any affected live work |

Pull request reviews aren't deferred.

**Threats and failures.**

- *A person asks for any voice text.* Only a catalog id passes, twice. It never
  reaches a prompt, only the voice option of the connection.
- *A permit is changed, reused or late.* Signature, single use and the 10 second
  limit already refuse it, and the voice is part of what is signed.
- *A tester without the editor role looks for configuration.* The server sends no
  name, mark or timeout. Voice names in the list are the public catalog, which
  testers can already read.
- *The page asks for another revision's facts.* Only editors get any, and they may
  read every revision.
- *The revision can't be read.* The tab shows "Not available" and names fall back
  to "Agent". The session goes on.

**After design.** No exception needed. Access is decided on the server (II), docs
change with the code (III), the public endpoints and service boundaries stay (IV),
tests come first (IX), code waits for approval (XI), and keyboard, screen reader
and both themes are covered (XVII). The design adds no abstraction beyond two page
modules and one state module (XVI).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Project Structure

Paths are under `code/management/management_app/` unless they start with `code/`,
`docs/` or `tests/`; `tests/` is `code/management/tests/`.

New:

- `components/lab_voice.py`: voice picker and restart dialog.
- `components/lab_session.py`: Session tab and copy buttons.
- `state/test_session.py`: chosen voice, facts and names for this person.

Small shared edits:

- `models/test_session.py`, `api/test_sessions.py`, `composition.py`: permit field,
  catalog check, wiring.
- `adapters/text_relay.py`: one message with the conversation id.
- `components/live_audio_js.py`: send the voice, accept that message, report both.
- `components/lab_audio_js.py`: names, the voice restart, labels.
- `state/test_console.py`: pin the two new snapshot fields.
- `pages/test_lab.py`: place the new parts, composer order, no thread frame.
- `page_registry.py`: load the new state with the page.
- `code/backend/src/caller_runtime/domain/conversation.py`, `adapters/identity.py`
  and `composition.py`: permit field, check, use.

Docs: `docs/management-frontend.md` with the diagram,
`docs/configuration-guide.md` and `docs/conversation-endpoints.md`, plus the lines in
`docs/testing.md` and `docs/architecture.md` that this change makes wrong.
