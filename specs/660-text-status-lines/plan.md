# Implementation Plan: Status lines in text never make an answer later

**Branch**: `copilot/fix-status-lines-in-conversations` | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

## Summary

Agents in text lose the tool `report_progress`, as in voice since #582. That removes every request to the
model that only writes a status line. Test Lab shows a temporary cue instead. It works the cue out from
what it already knows: a message was sent, another agent took over, the answer began. Only the start and
the end of a tool are missing, so the runtime sends one new event for them, `tool.status`, to a client
that asks for it (Q2). See [decisions](research.md), [data](data-model.md),
[contract](contracts/tool-status.md) and [checks](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction, interface", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "diagram", "diagram index", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

Rationale: Standard. Agents in text lose one tool, the page shows something new, and the text connection gets one optional event. No sign-in, permission, stored data, log, dependency or Terraform changes, and going back to older images restores the old lines.

Checks: the tests in [quickstart.md](quickstart.md), first of all one test that counts the requests to the model in a turn with a handover, then `ci.py check` and the required CI jobs.

## Technical Context

Python 3.15 with FastAPI (runtime) and Reflex (console), and the existing browser code of Test Lab.
Nothing is stored. Tests use pytest, the existing stand-in for the text model, and Playwright with a
stopped clock. No new dependency, service or hosting: the change removes a tool and adds one event to an
existing stream.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps only. No Terraform and no new service.
- **II**: the runtime and the console accept only the exact new setting. The console checks every field of
  the event before it reaches the browser. The event has no words, inputs, results or names.
- **III**: each task changes the documents that it makes wrong, and the diagram.
- **VI**: fewer requests to the model. At most two small events for each call of a tool, and one timer in the page.
- **VII**: the log entries `test.progress` of agents end with the tool. `turn.timing` and `test.model.request` stay.
- **IX**: the failing test comes first. Later tasks write their tests first, too.
- **X, XI**: Standard. Clarify names who decided. Implementation waits for approval.
- **XVI**: the existing dots, names, hidden text for screen readers and the page's turns are reused. More code is
  removed from the runtime than added.
- **XVII**: see *Page*.
- **XVIII**: the text rules and the tools of agents change. Before the release, the manual check in *Rollout* is recorded.

## Design

### 1. Agents in text have no tool for progress reports

`services/conversation.py` gives no agent `report_progress` any more. The tool, its limits and its log
entries are removed. The status lines that the runtime writes for voice stay (`_status_line`).
If an agent calls the missing tool anyway, only that message fails (`progress_unavailable`), as in voice today.

Status entries in stored conversations stay readable and count as before when older parts are condensed.

### 2. The text rules

- The section about progress reports in the default text rules is replaced by one rule: ask in the answer
  for what you need and end with that question, and say in the answer what failed. The end with a question
  matters: condensing keeps the reply to an answer that ends with "?".
- If one of the four texts of an agent still asks for `report_progress`, the platform rules get one
  added sentence in text: there are no progress updates in text conversations, never report progress, and
  say in the answer what you need and what failed. Voice keeps its own sentence.
- The sentence doesn't count towards the size limit, neither at the start of the runtime nor in the
  editor. A version at the limit still loads and can still be published.
- The runtime and the console keep equal copies, checked by the existing contract test.

A published version with the old default rules contains the old section, so it gets the sentence. Nothing stored is rewritten.

**Failures**: an agent can describe a failure that a tool returns as its result. A call that breaks off, for
example at a time limit, ends the message with the existing notice, as today.

### 3. The runtime says when a tool starts and ends

A new setting `toolStatus` in `ConnectionSettings` (`api/connection.py`), off by default. `api/text.py`
passes it on like `turnTiming`. The event is sent around the call of the tool, in text only: `started`
before it, `ended` after it is done or has failed. If sending `ended` fails after a failed call, the failure of
the call counts. The events go into the existing queue of the stream, so the answer doesn't wait for them.

### 4. The console asks and passes it on

`adapters/text_relay.py` asks for `toolStatus` in text tests of Console v2, next to `turnTiming`, and
`adapters/backend_connection.py` allows the key. The relay passes the event on only if it asked for it and
both fields are right. Anything else ends the test, as with every unknown event today. The previous test
page, Quality and simulated callers don't ask. The relay still accepts `progress` from an older runtime.

### 5. The page works out the cue

A new `components/lab_cue_js.py` holds one small class, used like `LabStatus`. The event is added to the
table of known events in `components/live_audio_js.py` with a hook that does nothing. Only Test Lab fills it.

| Signal | Rule |
| --- | --- |
| A message is sent, or a text test starts | The dots show at once, also before the test is ready |
| `agent.changed` with another agent | "Before → after". The page keeps the agent before, because its own value is already new then |
| `tool.status` | `started`: agent and tool. `ended`: the tool that started last and still runs, or the handover of this turn again, or only dots |
| First words of a text | The cue goes away. A later tool or handover of the same turn brings it back |
| An answer is complete, or its message failed | The next message without an answer gets a new cue. Otherwise nothing shows |
| The test ends in any way | Everything is reset |

Agents and tools use the page's names (`label`, `tool`), so the existing rule for who sees names applies.
They also follow a later loading of the names.

A voice test shows no text cue. The comparison of a replay runs its own connection without the cue. It accepts
the event, does nothing with it and keeps its words "Waiting for the answer…".

**Place**: the cue is the last child of the conversation, so it scrolls with it. The page's code for rows
takes the last child as the new row, so `renderThread` takes the cue out before it changes rows and puts it
back after. The cue isn't counted as a row, and it isn't part of the saved turns.

## Page

Flow: Send → **dots** → another agent takes over → **dots, Routing → Orders** → a tool starts → **dots, Orders · Order lookup**, after more than 3 seconds with **4 s** and counting → the tool ends → **dots, Routing → Orders 6 s** → the first words of the answer replace the cue.

Layout: One line below the last message, on the side of the agents. Dots, names and seconds from left to right. Long names are cut with "…" and the seconds stay visible, also at 320 px. The seconds have equal widths. The cue uses the page's colors for quiet text, whose contrast is checked in both themes.

Reading order: As today: conversation, then microphone button, devices, message field, Send. The cue can't get the focus.

Accessible use: The visible cue is hidden from screen readers. The existing invisible polite region gets "Checking" once for each message, when its cue first shows, and loses it after 1 second. A greeting without a message is not announced. The dots are the existing ones: three rounds, under 5 seconds, and none with reduced motion. Names and seconds carry the meaning without color.

## Diagram

Diagram: this state diagram moves into `docs/management-frontend.md` with the task that builds the cue.

```mermaid
stateDiagram-v2
    [*] --> Dots: message sent or text test starts
    Dots --> Handover: another agent takes over
    Handover --> Handover: another agent takes over
    Dots --> Tool: tool starts
    Handover --> Tool: tool starts
    Tool --> Handover: last tool ends, after a handover in this turn
    Tool --> Dots: last tool ends, no handover in this turn
    Dots --> Hidden: first words
    Handover --> Hidden: first words
    Tool --> Hidden: first words
    Hidden --> Tool: tool starts
    Hidden --> Handover: another agent takes over
    Dots --> Next: answer complete or failed
    Handover --> Next: answer complete or failed
    Tool --> Next: answer complete or failed
    Hidden --> Next: answer complete or failed
    state Next <<choice>>
    Next --> Dots: another message waits
    Next --> [*]: nothing waits
```

The end of the test leads from every state to the end.

Diagram index: The diagram stands in the Test Lab section of `docs/management-frontend.md`. The repository has no separate index for product diagrams.

## Rollout and recovery

Merging deploys nothing. **Deploy the runtime before the console.** An older runtime refuses the new
setting with `settings_not_supported`, so text tests of the new console wouldn't start. To go back, put the
older console in place first. `requestStatus` had the same order (#585).

With only the new runtime, the status lines are gone and the older console shows nothing while waiting.
So deploy both soon after each other.

Before the release, someone repeats the two conversations of the issue in Test Lab in `int`, plus one in
which an agent needs an order number and one in which a tool reports a failure (constitution XVIII). The times and
results are linked from the pull request or the release record (SC-004).

## Project Structure

```text
code/backend/src/caller_runtime/services/conversation.py           no tool, event around a tool
code/backend/src/caller_runtime/services/modality_defaults.py      rules, added sentence
code/backend/src/caller_runtime/domain/configuration.py            adds the sentence, size limit
code/backend/src/caller_runtime/api/connection.py, api/text.py     setting
code/backend/src/caller_runtime/services/text_conversation.py      passes the setting on
code/management/management_app/services/default_prompts.py         the same rules and size
code/management/management_app/adapters/backend_connection.py      allowed settings
code/management/management_app/adapters/text_relay.py              ask, check, pass on
code/management/management_app/components/live_audio_js.py         known event and hook
code/management/management_app/components/lab_cue_js.py            new: the cue
code/management/management_app/components/lab_audio_js.py          uses it
code/management/management_app/pages/test_lab.py                   look of the cue
code/management/tests/browser/test_lab_text_cue.py                 new: all states
docs/conversation-endpoints.md, docs/architecture.md, docs/configuration-guide.md,
docs/management-frontend.md, docs/runbooks/monitoring.md, docs/security.md, docs/testing.md
```

## Risks

- **An agent calls the missing tool because a stored text or an old conversation mentions it.** Then that
  message fails. The added sentence makes this unlikely, and voice has worked the same way since #582.
- **Agents ask or report failures less clearly without the tool.** The new rule asks for both, and the
  manual check before the release looks at them.
- **Existing browser tests count the rows of the conversation while an answer is awaited.** The cue has its
  own mark, and those tests run with the task that adds it.
