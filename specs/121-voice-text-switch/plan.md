# Implementation Plan: Switch between voice and text in one conversation

**Branch**: `copilot/feature-console-v2-switch-voice-text-again` | **Date**: 2027-01-02 | **Spec**: [#121](spec.md)

## Summary

When a person chooses **Switch to text**, the runtime copies the history of the call into a normal
text conversation of the same person and ends the call only after the store has confirmed it and
nothing new was said or done meanwhile. Then the page starts text with this conversation. See [decisions and the independent review](research.md),
[data](data-model.md), [contract](contracts/switch.md) and [how to verify](quickstart.md).

The maintainer decided the scope (Q5 in the [spec](spec.md#clarifications)): only the switch from
voice to text, with two entries in Conversations that name each other. The limit is **500 new lines**
of product code, raised from 460 for the comparison of Q7.

Rationale: The stored text history, its owner check, its time limit, the start of a text test and the end of a call exist and are reused. The copy is made in the runtime, because only it has the whole history and the browser must not be able to change it. There is no new store, setting, dependency, model call or background job.

Checks: Failing tests come first in each task: pytest for the runtime and the console, Playwright for the page. Ruff, mypy and the repository checks run with `ci.py check`, and the check `Project checks` runs the complete suite. Existing voice and text tests stay unchanged and prove that nothing changes without a switch. Two existing console tests of *Conversations* need the new field in their expected values, because of the link between the two entries (shown by the trial). The contract test of the published schema gets the new version and its source.

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, security, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","diagram","diagram index","tasks","current scope"]}

## Technical Context

Python with FastAPI in `code/backend`, Python with Reflex in `code/management`, and the existing
Cosmos DB store for the text history. These are the languages, frameworks, hosting and storage of the
project, so nothing is added. A second store or a cache was rejected: it would need its own rules
for owner, time and deletion.

## New lines of product code

The feature was written as real code in a throwaway copy and counted: 410 lines. 50 more are for what
the trial doesn't have. The answers to Q7 and Q8 change this by an estimate: 10 to 35 lines more for
the comparison, and 10 fewer because nothing is read back. The last check of the design adds 10 to 20
lines, because the runtime reads on while it saves. So the plan is **470 to 505 lines** by estimate, and
the limit is 500. Tests and documents aren't counted. The whole issue would need about 885 by estimate,
which is the reason for the smaller scope.

Counted new lines for each file in the trial:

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

The 50 lines on top belong to states of the page in `lab_audio_js.py` that only a test in the browser
shows (35), the changed draft on the page (5), the refusal for applications in
`adapters/test_session_client.py` (5) and the second try of the first text message in
`services/record_writer.py` (5). The comparison belongs to `services/channel_switch.py` (5 to 20),
`services/conversation.py` (3 to 8) and `api/voice.py` (2 to 7), and the 10 lines that go away were in
`services/channel_switch.py`. The last check adds lines to `api/voice.py` (6 to 11),
`services/conversation.py` (2 to 4) and `lab_audio_js.py` (2 to 5).

The limit is for the sum, not for a file. Each task counts the new lines with
`git diff --numstat origin/main...HEAD -- code/backend/src code/management/management_app`. If the sum
would go above 500, the work stops and the maintainer is asked.

## Design

1. **Copy** (`services/conversation.py`, `services/channel_switch.py`): a copy of the history with the
   half sentence, the results of the open request, and a note for the agents if a request is open or
   a tool is running. The call itself isn't touched.
2. **Store and compare**: each press gets a new id and one time limit of 4 seconds for everything.
   After each confirmed write, the runtime copies the call again and compares the content, without the
   times and without the sentence that the agent is just saying. If something is new, it replaces the
   document of this press and compares again. If nothing is new, it ends the call in the same step,
   without waiting for anything in between. Every other result is a failed switch: nothing is read back,
   and the id is never sent. As soon as a write was tried, the failure says that the words may be kept.
   Words that were accepted but aren't in the history yet count as something new, because the runtime
   renews the time limit for silence before it adds them.
   Saving is a task of its own, only one for each call at a time. Meanwhile the runtime reads on: played
   audio, pings, **End** and a lost connection work as today, and the last two stop the saving. Before
   the last comparison, it checks that the service hasn't begun to end the call itself.
3. **Go on**: the page starts a text test with the id and the version of the call. The first turn
   loads the conversation with the key of its owner, checks the fingerprint and doesn't greet.
   Every later save keeps the fingerprint and the id of the call, so the check never gets lost.
4. **Entries**: both entries get the id of the other one, and the panel opens it. The text entry starts
   with the first message. For a conversation that began as a call (`continuedFrom`), the writer looks
   whether the entry exists: if not, it creates it, otherwise it continues it. The typed words in the
   history can't tell this, because condensing a long history removes them. If the store says at the
   creation that the entry exists after all, the writer reads it once more and continues it.
5. **Log**: `test.switch` with success or failure and the time.
6. **Published schema**: `code/contracts/` gets a byte copy of
   [version 1.4.0](contracts/conversation-records.openapi.json) with `linkedId`, as for earlier fields.
7. **Documents**: `docs/architecture.md`, `docs/conversation-endpoints.md`,
   `docs/configuration-guide.md` (it says that a conversation never changes its channel),
   `docs/security.md`, and in `docs/runbooks/` the files `text-history.md`, `monitoring.md` and
   `conversation-records.md`.

## What changes in the start, the end and the slot

| Place | Change | Why it has to |
| --- | --- | --- |
| Start: ticket (`models/test_session.py`, `api/test_sessions.py`) | One optional field, `conversationId` | The text test must know which conversation it goes on with |
| Start: text in the console (`adapters/text_relay.py`) | With this field, it skips the greeting | The agent that the person talked to goes on |
| Start: first text turn (`services/text_conversation.py`) | Checks the fingerprint if the conversation has one. Opens its entry although the conversation exists already | Another version must not take over, and the text part needs its entry |
| Start: page (`live_audio_js.py`, `lab_audio_js.py`) | After a switch, the thread isn't cleared, and the version of the call is used | The thread stays, also if the page has another choice by now |
| End: reading loop (`api/voice.py`) | `switch` starts the saving and the loop reads on. When nothing is new, the call ends with the same steps in the same order as with `stop`, also if the loop is still reading | There is no second way to end a call. Without reading, **End** and a lost connection would be noticed up to 4 seconds late, and a slow playback could break the call. The steps of `stop` only queue messages, so nothing new can slip in after the comparison |
| End: last message (`api/voice.py`) | `ended` has the id, only after a switch. If the call ends by itself or with **End** while it is being saved, there is no id | A message of its own is lost at the end (shown by the trial) |
| End: page (`finish` in `lab_audio_js.py`) | If `ended` has the id and the try is still open, it starts text instead of showing the end. **End**, leaving the page and hiding it close the try for good, also if the person comes back before `ended` | This is the switch itself. In every other case the page shows the end of today |
| Slot | **None** | The place of the call is released as with **End**, before `ended` is sent. Until then, a text turn gets `manager_busy`, so only one channel is open. If cleaning up takes longer (`cleanupStatus` is `pending`), the page says that text can't start yet, and the button tries again with the same id |

Without `conversationId` and `switch`, each of these places runs the code of today.

Outside these places, the link between the two entries changes one thing for every conversation: the
console asks for the new field on each read of an entry, and the panel gets it empty.

## Left out on purpose

The switch to voice, going on after a lost connection and one entry for both channels aren't built.
The reasons are in the [spec](spec.md#scope-and-non-goals). Nothing in this design prepares them, and
a conversation can switch once.

## Interaction

Flow: The person talks and chooses **Switch to text**. The button says "Switching…" and the microphone is muted. Then the voice ends, the thread stays, the line "Switched to text, same conversation" appears and the focus is in the text field. If the switch fails, the microphone is as it was before and one sentence says so. If text can't start, the thread stays and the button tries again.

Layout: The button is directly next to the microphone, before the text field. On a narrow page the text field moves to its own row. The notice is above the thread, where the notice for text is today. It says that the words and the results of tools are kept from the moment when **Switch to text** is chosen, also if the call then ends, and that they are deleted automatically. At 320 px nothing overlaps.

Reading order: Notice, thread, microphone, switch, text field, send. The DOM has the same order as the picture.

Accessible use: A native button with visible text, usable with the keyboard, described by the notice. The line and the failure use the announcements that exist. The state is never shown by color alone.

Diagram: One sequence diagram in `docs/architecture.md` shows person, page, console, runtime and store for a switch, and the failed one as a second branch.

Diagram index: The section *Text Conversation History* in `docs/architecture.md` gets the diagram, and `docs/conversation-endpoints.md` links to it. The repository has no separate index for diagrams.

## Risk and operation

Impact: Testers in Test Lab, and the time for which spoken words are kept after a switch: as long as typed ones, 1 day in every deployed environment. A try that failed can leave a copy for the same time, and nobody can go on with it. Calls without a switch and simulated calls aren't affected.

Rollout: The runtime first, then the console. An older runtime refuses the new message, so the button must not be there before. No migration and no new setting.

Success and failure checks: `test.switch` shows successes, failures and times. The manual check in `int` has to pass: the same agent, the same knowledge, typing within 2 seconds. A failure rate above 5 percent in a week is looked at.

Recovery: The former console image removes the button, and every conversation is in one channel again. Stored words expire on their own. Going back to the former runtime needs more care: it refuses an entry with the link, and then the whole list in Conversations answers 503. The steps for the voice of a call in `docs/runbooks/conversation-records.md` apply here too: switch recording off first and wait until the entries with a link have expired. A stored conversation with the new fields can't go on there and expires.

## Constitution Check

Before design: no violation. After design: no violation.

- Security and owner (II): the person comes from the session, never from the request. The independent
  review found nothing CRITICAL or HIGH; each of its points is answered in [research](research.md).
- Due before approval: this review, done. Due before the merge: the same review on the real code. Due
  before the release: the check of the agent's behavior (XVIII). No instruction, tool or routing changes,
  but an agent reads a call in text, with a note about what is still open. The evaluation runs can't
  check this: each of their conversations has one channel, and the issue leaves out simulated callers
  that switch. So the conversations with their pass criteria in the [quickstart](quickstart.md#by-hand-in-int)
  are the evaluation, done by hand in Test Lab. They need the feature in `int`, which is there only after
  the merge. The maintainer does them and links the result in the pull request. If one fails, there is no release.
- Documentation with its diagram changes with the code (III). Python and Reflex only (V).
- Each wait has a limit (4 seconds for a switch), and the call goes on while the store works (VI). No words in logs (VII).
- No new Azure resource (I, VIII), no new dependency (XV), the two services keep their borders (IV).
- Failing tests first (IX). A person decides the scope and approves before code (X, XI).
- One issue and only this directory (XIII); other agents review (XIV). No setting, no job (XVI).
- Keyboard, focus, announcements and 320 px are tested (XVII, WCAG 2.2 AA).

## Project Structure

New: `services/channel_switch.py` and the tests named in [quickstart](quickstart.md). Changed: the
files in the table, the published schema with its README, and seven documents.
