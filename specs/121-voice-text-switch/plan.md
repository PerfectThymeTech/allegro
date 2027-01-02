# Implementation Plan: Switch between voice and text in one conversation

**Branch**: `copilot/feature-console-v2-switch-voice-text-again` | **Date**: 2027-01-02 | **Spec**: [#121](spec.md)

## Summary

When a person chooses **Switch to text**, the runtime copies the history of the call into a normal
text conversation of the same person and ends the call only after the store has confirmed it. Then
the page starts text with this conversation. See [decisions and the independent review](research.md),
[data](data-model.md), [contract](contracts/switch.md) and [how to verify](quickstart.md).

**The whole feature doesn't fit into 400 lines.** So the scope is open: Q5 in
[questions](questions.md). This plan describes the smallest version (**base**) in full, and parts 1
to 3 as additions. It becomes final with the answer.

Rationale: The stored text history, its owner check, its time limit, the start of a text test and the end of a call exist and are reused. The copy is made in the runtime, because only it has the whole history and the browser must not be able to change it. There is no new store, setting, dependency, model call or background job.

Checks: Failing tests come first in each task: pytest for the runtime and the console, Playwright for the page. Ruff, mypy and the repository checks run with `ci.py check`, and the check `Project checks` runs the complete suite. Existing voice and text tests stay unchanged and prove that nothing changes without a switch. Two existing console tests of *Conversations* need the new field in their expected values, because of the link between the two entries (shown by the trial).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, security, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","diagram","diagram index","tasks","current scope"]}

## Technical Context

Python with FastAPI in `code/backend`, Python with Reflex in `code/management`, and the existing
Cosmos DB store for the text history. These are the languages, frameworks, hosting and storage of the
project, so nothing is added. A second store or a cache was rejected: it would need its own rules
for owner, time and deletion.

## New lines of product code

The base was written as real code in a throwaway copy and counted. Parts 1 to 3 are estimates from
reading the code, raised by the ratio by which the base was larger than its own estimate (410 instead
of 360). Tests and documents aren't counted.

| Scope | Counted or estimated | To plan with |
| --- | --- | --- |
| Everything in the issue | about 885 (estimated) | 935 |
| without 1, going on by text after a lost connection | about 775 (estimated) | 825 |
| without 1 and 2, one entry for both channels | about 670 (estimated) | 720 |
| without 1, 2 and 3, the switch from text to voice = **base** | **410 (counted)** | **460** |
| base without the link between the two entries | about 335 (counted, without these lines) | 385 |

"To plan with" adds 50 lines: about 10 that the trial doesn't have yet (the refusal for applications
and the sentence for a changed draft), and 40 for states of the page that only a test in the browser
shows. An estimated row can still be wrong by more than that.

Counted new lines for each file of the base:

| Runtime, `code/backend/src/caller_runtime/` | Lines | Console, `code/management/management_app/` | Lines |
| --- | --- | --- | --- |
| `services/channel_switch.py` (new) | 86 | `components/lab_audio_js.py` | 76 |
| `services/conversation.py` | 33 | `pages/test_lab.py` | 28 |
| `composition.py` | 22 | `adapters/test_session_client.py` | 18 |
| `api/voice.py` | 21 | `components/live_audio_js.py` | 15 |
| `services/record_writer.py` | 12 | `state/conversation_panel.py` | 12 |
| `services/text_conversation.py` | 11 | `state/conversation_timeline.py` | 11 |
| `api/records.py` | 10 | `components/conversation_panel.py` | 8 |
| `services/record_queries.py` | 10 | `api/test_sessions.py` | 7 |
| `domain/text_history.py` | 8 | `adapters/text_relay.py` | 6 |
| `domain/records.py` | 4 | `models/test_session.py` | 5 |
| `observability.py` | 2 | `adapters/record_client.py`, `state/test_session.py`, `adapters/relay_frames.py` | 5 |
| **Runtime** | **219** | **Console** | **191** |

The 50 lines on top belong to `lab_audio_js.py` (40), the changed draft on the page (5) and the
refusal in the console (5).

## Design of the base

1. **Copy** (`services/conversation.py`, `services/channel_switch.py`): a copy of the history with the
   half sentence, the results of the open request, and a note for the agents if a request is open or
   a tool is running. The call itself isn't touched.
2. **Store**: one id for each call, 2 seconds to write and 2 to read back after an unclear answer.
3. **Go on**: the page starts a text test with the id and the version of the call. The first turn
   loads the conversation with the key of its owner, checks the fingerprint and doesn't greet.
4. **Entries**: both entries get the id of the other one, and the panel opens it.
5. **Log**: `test.switch` with success or failure and the time.
6. **Documents**: `docs/architecture.md`, `docs/conversation-endpoints.md`,
   `docs/configuration-guide.md` (it says that a conversation never changes its channel),
   `docs/security.md`, `docs/runbooks/text-history.md` and `docs/runbooks/monitoring.md`.

## What changes in the start, the end and the slot

| Place | Change in the base | Why it has to |
| --- | --- | --- |
| Start: ticket (`models/test_session.py`, `api/test_sessions.py`) | One optional field, `conversationId` | The text test must know which conversation it goes on with |
| Start: text in the console (`adapters/text_relay.py`) | With this field, it skips the greeting | The agent that the person talked to goes on |
| Start: first text turn (`services/text_conversation.py`) | Checks the fingerprint if the conversation has one. Opens its entry although the conversation exists already | Another version must not take over, and the text part needs its entry |
| Start: page (`live_audio_js.py`, `lab_audio_js.py`) | After a switch, the thread isn't cleared, and the version of the call is used | The thread stays, also if the page has another choice by now |
| End: reading loop (`api/voice.py`) | `switch` stores first, then runs the same lines as `stop` | There is no second way to end a call |
| End: last message (`api/voice.py`) | `ended` has the id, only after a switch | A message of its own is lost at the end (shown by the trial) |
| End: page (`finish` in `lab_audio_js.py`) | After a switch, it starts text instead of showing the end | This is the switch itself |
| Slot | **None** | The place of the call is released as with **End**. Until then, a text turn gets `manager_busy`, so only one channel is open |
| Slot, only with part 1 | None for the slot. The end after a lost connection copies the words before it deletes them | They would be gone |
| Start and slot, only with part 3 | The start of a call can take a history and skip the greeting. The place is reserved as today, before the history is read | The issue asks for both |

Without `conversationId` and `switch`, each of these places runs the code of today.

Outside these places, the link between the two entries changes one thing for every conversation: the
console asks for the new field on each read of an entry, and the panel gets it empty.

## Parts 1 to 3

1. **After a lost connection**: the runtime holds the words in memory for at most 10 minutes, one
   call for each person and five in total. Open: how it tells a lost connection from a closed tab.
2. **One entry**: one id for both parts, two channels and the times of the switches. It changes how
   entries are written, filtered and counted.
3. **From text to voice**: the history and the position are restored before the call starts, and the
   voice gets the latest exchanges as quiet context. It also needs the microphone before text ends,
   the limit of 20 switches, and adding new spoken words at the next switch to text. In the base, a
   conversation can switch once.

## Interaction

Flow: The person talks and chooses **Switch to text**. The button says "Switching…" and the microphone is muted. Then the voice ends, the thread stays, the line "Switched to text, same conversation" appears and the focus is in the text field. If the switch fails, the microphone is on again and one sentence says so. If text can't start, the thread stays and the button tries again.

Layout: The button is in its own row directly below the microphone and the text field. The notice about keeping the words is above the thread, where the notice for text is today. At 320 px nothing overlaps.

Reading order: Notice, thread, microphone, text field, send, switch. The DOM has the same order as the picture.

Accessible use: A native button with visible text, usable with the keyboard, described by the notice. The line and the failure use the announcements that exist. The state is never shown by color alone.

Diagram: One sequence diagram in `docs/architecture.md` shows person, page, console, runtime and store for a switch, and the failed one as a second branch.

Diagram index: The section on the channels of a conversation in `docs/architecture.md` gets the diagram; `docs/conversation-endpoints.md` links to it.

## Risk and operation

Impact: Testers in Test Lab, and the time for which spoken words are kept after a switch: as long as typed ones, 1 day in every deployed environment. Calls without a switch and simulated calls aren't affected.

Rollout: The runtime first, then the console. An older runtime refuses the new message, so the button must not be there before. No migration and no new setting.

Success and failure checks: `test.switch` shows successes, failures and times. The manual check in `int` has to pass: the same agent, the same knowledge, typing within 2 seconds. A failure rate above 5 percent in a week is looked at.

Recovery: The former console image removes the button, and every conversation is in one channel again. Stored words expire on their own. The new fields are optional, but the former runtime may refuse a document or entry that has them; those conversations can't go on and expire.

## Constitution Check

Before design: no violation. After design: no violation.

- Security and owner (II): the person comes from the session, never from the request. The independent
  review found nothing CRITICAL or HIGH; each of its points is answered in [research](research.md).
- Due before approval: this review, done. Due before the merge: the same review on the real code, and
  the manual check of the agent's behavior in Test Lab (XVIII).
- Documentation with its diagram changes with the code (III). Python and Reflex only (V).
- Each wait has a limit, and the call goes on while the store works (VI). No words in logs (VII).
- No new Azure resource (I, VIII), no new dependency (XV), the two services keep their borders (IV).
- Failing tests first (IX). A person decides the scope and approves before code (X, XI).
- One issue and only this directory (XIII); other agents review (XIV). No setting, no job (XVI).
- Keyboard, focus, announcements and 320 px are tested (XVII, WCAG 2.2 AA).

## Project Structure

New: `services/channel_switch.py` and the tests named in [quickstart](quickstart.md). Changed: the
files in the table and six documents.
