# Implementation Plan: Test Lab says what is going on in a voice test

**Branch**: `copilot/fix-test-lab-listening-status` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

The page works out the status from what it already has: the level of the microphone, the sound that it
plays, and the mute button. Only the start and the end of a request are missing, so the runtime sends one
new event for them, `request.status`, to a client that asks for it (Q1). It is sent where a request is
accepted and where it ends, both in `api/voice.py`. `services/conversation.py` doesn't change, so
`_report_progress` and the wait remarks stay free for #582 (#590).
See [decisions](research.md), [data](data-model.md), [contract](contracts/request-status.md) and
[checks](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction, interface", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "diagram", "diagram index", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

Rationale: Standard. The page says something new and the voice connection gets one optional event. No sign-in, permission, stored data, log, dependency or Terraform changes, and going back to older images restores the old text.

Checks: the tests in [quickstart.md](quickstart.md), first of all one browser test through all five states, then `ci.py check` and the required CI jobs.

## Technical Context

Python 3.15 with FastAPI (runtime) and Reflex (console), and the existing browser code of Test Lab. Nothing
is stored. Tests use pytest, the existing stand-in for the voice model, and Playwright with a stopped clock.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps only. No Terraform and no new service.
- **II**: the runtime and the console accept only the exact new setting. The console checks every field of
  the event before it reaches the browser. The event has no words, names or IDs of the request.
- **III**: each task changes the documents that it makes wrong, and the diagram.
- **VI**: one timer in the page, and at most two events for each request.
- **VII**: nothing is logged. `turn.timing` and the waits already measure requests.
- **IX**: the failing test comes first. Later tasks write their tests first, too.
- **X, XI**: Standard. Clarify names who decided. Implementation waits for approval.
- **XVI**: the level that the page already computes, the wave motion and the hidden text for screen
  readers are reused.
- **XVII**: see *Page*.
- **XVIII**: no agent changes.

## Design

### 1. The runtime says when a request starts and ends

A new setting `requestStatus` in `ConnectionSettings` (`api/connection.py`), off by default. `api/voice.py`
sends the event only if it is on. `server_control` checks every event that the endpoint sends, so it
learns `request.status` with exactly `state` and its two values. The event is sent at two places:

- **Start:** at `session.delegation.created`, after `submit_delegation` has accepted a request that isn't
  a duplicate, and only if it is still open (`session.working`).
- **End:** in `work()`, after each call of `process_next`, if a start was sent and nothing is open any more.
  This covers answered, failed and dropped requests in one place.

One flag remembers that a start was sent. It is changed before the event is sent, so a request gets no
second end. The flag also stays right when the worker takes a new request before `submit_delegation` has
returned (that call can wait up to 1 second for the voice model). If that request is over by then, it
gets no start and needs no end. While a newer request waits, the end of the older one sends nothing. The newer one has sent its
own start. A handover doesn't matter: it happens within a request, and a voice call keeps its generation.

When the call itself ends, the runtime may send no end. The page then removes the status itself.

### 2. The console asks and passes it on

`adapters/test_session_client.py` sends `requestStatus` for voice tests of Console v2, next to
`turnTiming`. `adapters/backend_connection.py` allows exactly these two keys. The relay passes the event
on only if it asked for it and `state` is one of the two values. Anything else ends the test, as with
every unknown event today. Text tests, the previous test page, simulated callers and Quality don't ask.

### 3. The page works out the status

A new `components/lab_status_js.py` holds one small class, used like `LabTurns`. The event is added to
the table of known events in `components/live_audio_js.py` with a hook that does nothing. Only Test Lab
fills it.

| Signal | From | Rule |
| --- | --- | --- |
| The caller speaks | The level of each 20 ms of sound that the page sends | On when 3 of the last 5 levels are at least 0.03 of the maximum. Off 600 ms after the last such level, or at once when muted |
| The voice sounds | The packets that the page has finished playing (at most 40 ms each) | On when a packet with sound was played. Off 600 ms after the last one |
| A request is open | `request.status` | On at `started`, which also sets the time to 0. Off 1.5 seconds after `ended`, or as soon as someone speaks after it |
| The microphone is off | The existing mute | At once |

The runtime sends the voice's sound for the whole call, silence included. So a packet counts only if its
peak is at least 256 of 32,768. The runtime uses the same limit (`AUDIBLE_PEAK`). A muted reply counts
like a heard one.

The first true signal in the order of FR-002 wins. The class sets one timer for the next moment at which
something can change: the end of a pause or the next second. It writes only when the text changes.

The end of a request can come before its answer is heard: the runtime ends the request at the first
words of the answer, and the page starts to play a little later, 0.4 to 1.3 seconds in real
calls. So "Checking" stays for up to 1.5 seconds (Q8).

**Wiring.** Today the shared code writes "Active", "Muted" and "Off" into the status text. Test Lab
catches these writes, also when the text isn't on the page any more, and passes them to the class as
microphone on, off or gone. Only the class writes the text, into its own element, so the bars next to it
stay. "Off" ends the status at every end of a call, because `disposeMedia` always writes it. `purge`
can't do that: it returns early when the conversation stays on the page. The previous test page keeps
its writes.

The numbers for the caller are named constants. A real microphone is needed to confirm them (*Risks*).

## Page

Flow: Start voice → **Listening** → speak → **Hearing you** → the request is handed over → **Checking**, after more than 3 seconds **Checking 3 s** and counting → the answer sounds → **Speaking** → **Listening**. Muted at any time: **Muted**, **Checking 7 s, muted** or **Speaking, muted**.

Layout: Three bars and the text in one line, in the place of today's text above the message field. The line keeps its height, the text doesn't wrap, and numbers have equal widths, so nothing moves. In Listening and Hearing you the bars follow the microphone. In Checking and Speaking they use the motion of the existing waves, which stops after three rounds (under 4 seconds). In Muted they are flat.

Reading order: As today: microphone button, devices, status, message field, Send. The status is ordinary text there. The bars are hidden from screen readers.

Accessible use: The visible text isn't a live region any more. A second, invisible polite region gets only "Checking" at each start of a request, and "Muted" or "Listening" when the microphone goes off or on. Each text is removed after 1 second, so nobody reads an old one later. With reduced motion the bars stand still and the words carry the meaning. The text uses the existing `voice-ink` color, whose contrast is checked in both themes.

## Diagram

Diagram: this state diagram moves into `docs/management-frontend.md` with the task that builds the status.

```mermaid
stateDiagram-v2
    [*] --> Listening: microphone on
    Listening --> Speaking: V
    Hearing --> Speaking: V
    Checking --> Speaking: V
    Muted --> Speaking: V
    Listening --> Hearing: C, not V
    Checking --> Hearing: C, not V
    Speaking --> Hearing: C, not V
    Listening --> Checking: R, not V, not C
    Hearing --> Checking: R, not V, not C
    Speaking --> Checking: R, not V, not C
    Muted --> Checking: R, not V
    Hearing --> Listening: not V, not C, not R, microphone on
    Speaking --> Listening: not V, not C, not R, microphone on
    Checking --> Listening: not V, not C, not R, microphone on
    Muted --> Listening: microphone on, not V, not R
    Listening --> Muted: microphone off, not V, not R
    Hearing --> Muted: microphone off, not V, not R
    Speaking --> Muted: microphone off, not V, not R
    Checking --> Muted: microphone off, not V, not R
```

V: the voice sounds. C: the caller speaks, never while the microphone is off. R: a request is open. Each
includes its time from the table above (600 ms, or 1.5 seconds for R). R ends sooner when someone speaks after `ended`. While the
microphone is off, Checking and Speaking say "muted" too.

Diagram index: The diagram stands in the Test Lab section of `docs/management-frontend.md`. The repository has no separate index for product diagrams.

## Rollout and recovery

Merging deploys nothing. **Deploy the runtime before the console.** An older runtime refuses the new
setting with `settings_not_supported`, so voice tests of the new console wouldn't start. To go back, put
the older console in place first. `turnTiming` had the same order (#125).

## Project Structure

```text
code/backend/src/caller_runtime/api/connection.py                  setting
code/backend/src/caller_runtime/api/voice.py                       event at start and end
code/management/management_app/adapters/backend_connection.py      allowed settings
code/management/management_app/adapters/test_session_client.py     ask, check, pass on
code/management/management_app/components/live_audio_js.py         known event and hook
code/management/management_app/components/lab_status_js.py         new: the status
code/management/management_app/components/lab_audio_js.py          uses it
code/management/management_app/components/audio_visuals.py         bars
code/management/management_app/pages/test_lab.py                   status line
code/management/tests/browser/test_lab_voice_status.py             new: all states
docs/conversation-endpoints.md, docs/configuration-guide.md, docs/management-frontend.md, docs/testing.md
```

## Risks

- **Loud rooms or quiet microphones.** "Hearing you" depends on a fixed level, and the browser already
  reduces echo and noise. If `int` shows that 0.03 is wrong, only one constant changes. The other
  states don't depend on it.
- **The answer is heard more than 1.5 seconds after the end of a request.** Then "Listening" shows for a
  moment. This is also one constant.
- **#590 changes `services/conversation.py` at the same time.** This feature doesn't touch the file.
  Merge `main` before the first task. Conflicts are possible only in the documents.
