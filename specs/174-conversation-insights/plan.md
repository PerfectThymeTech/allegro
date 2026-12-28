# Implementation Plan: Console v2 · Conversations: insights

**Branch**: `copilot/feature-console-v2-insights` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

One new service in the management app reads the conversation records of the compared weeks, page after page, and
gives them to two functions without side effects, one for each rule. It keeps the result for an hour and shares it
between all users. The Conversations page gets a card that loads on its own and whose actions use the filters and the
Studio link that exist.

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

Rationale: Standard, because the page gets a new card with actions, but reads only what the same people can read today. No role, route, container, setting, dependency or Terraform changes, nothing is stored, and the runtime stays as it is.

Checks: the targeted tests in [quickstart.md](quickstart.md): both rules at their limits and with too little data, the interrupted agent, a skipped rule, a failed read, one shared calculation and the roles; then `ci.py check`, one keyboard journey in both themes and the required CI jobs.

## Technical Context

Python, FastAPI, Reflex and httpx, all in use already. Tests use pytest, stand-ins for the runtime and Playwright.
Everything is in `code/management`. Written against `main` at `9f52e33`.

[#507](https://github.com/PerfectThymeTech/allegro/pull/507) changes the same files and is open. It lets each person
have only a few reads at once. `main` is merged before the first code change. The card's read belongs to nobody, so it
never takes a person's turn, whichever of the two is merged first.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app and the record API of the runtime. No Terraform and no new service.
- **II**: the server checks the role before and after waiting. The browser gets sentences and sends the position of a
  finding, never an ID. Logs have codes and numbers only.
- **III**: the documents change in the same pull request.
- **VI**: at most one of the runtime's four places for record reads, and it is free between two pages.
- **VII**: one log event for each rule.
- **IX**: tests come first in each task, for what can break.
- **X**: Standard; no Enhanced risk applies.
- **XI**: Copilot decided Q1 to Q3 under the maintainer's standing instruction, and it is marked so.
  Implementation waits for approval.
- **XVI**: one service and two functions. Filters, link, role check and record client are the existing ones.
- **XVII**: existing components, checked with axe and the keyboard.
- **XVIII**: no agent, judge or model changes.

## Design

### Rules: `services/conversation_insights.py` (new)

The constants are at the top: 10 %, 50, 5, three findings, seven days, one hour, 60 seconds for each rule, 100 records
for each page and a pause of 0.2 seconds. Two functions get the values of [data-model.md](data-model.md) and return
findings. They know no clock, client or user.

- **Interruptions**: goes through the applied handovers in order of time. An interruption belongs to the agent that
  has the conversation at that moment; from the moment of a handover on, that is the new agent. Conversations with
  another revision beside the compared one and truncated records are left out. The limits are compared with whole
  numbers, so exactly 10 % counts. Only the shown percentage is rounded.
- **Moves**: finds the first applied handover by Routing, then the next one to another community. Truncated records
  and tests of a draft are left out.
- **Real or test**: each function gets all origins and keeps only `production` as soon as one conversation has it, on
  either side of a comparison.
- **Selection**: the service puts both lists together, sorts by effect and then by sentence, and keeps three.

### Reading

`ConversationInsights.read` works like `OverviewKpis.read`: check the role, return the kept result or wait for the one
calculation that is going on, check the role again. A user who leaves doesn't stop the calculation for the others.

1. Read the live revision. Its ID is the key of the kept result, so a new release calculates again. Read the revision
   before it with `list_revisions(before=…, limit=1)`.
2. Run the two rules one after the other, each within its 60 seconds. A rule reads one page, keeps the few values it
   needs, pauses and reads the next one. So there is never a second read at the same time.
   - Interruptions: voice conversations of the live revision from the last seven days, then those of the revision
     before from the seven days up to the publication of the live one.
   - Moves: all conversations of the last seven days.
3. Before each page, the rule checks its time. If it's over, the rule is skipped and what it has read is dropped. A
   page that has started is never cancelled, because the runtime could still work on it while the next rule reads. The
   client ends it after at most five seconds.
4. A failed read ends the whole calculation.

With about 0.3 seconds for a page (an estimate, not measured), a rule reads some 12,000 conversations. The
first person in an hour waits a little over two minutes in the worst case; the list never waits.

A result is kept for an hour, also with a skipped rule. **Retry** passes `again`, which only counts if the kept result
has a skipped rule and no finding (Q4). A failure is never kept.

Each rule logs `conversations.insights` with the rule, `success`, `skipped` or `failure`, the number of findings and
the duration. `docs/runbooks/monitoring.md` lists the event.

### Page

- `state/conversation_insights.py` (new) loads the card in its own background event when the page opens. The sentences
  go to the browser. Community, agent and revision IDs stay on the server.
- **Show conversations** sends the position. `ConversationsState` replaces its filters with the community, or the agent
  without one, and the live revision, sets **Last 7 days** and loads as after any choice.
- **Open Routing** is a link to `/studio?agent=…`, as in the command palette. The server adds it only if the pages of
  the user include Studio.
- The card is a section in `pages/conversations.py` between the export message and the filters.

## Interaction

Flow: the page opens, and the list and the card load side by side. The user reads a finding and selects its action: the list below changes to the matching conversations, or Studio opens with the Routing agent. After a failure, **Retry** loads the card again.

Layout: one card over the full width between header and filters. The heading is "Insights" with "Last 7 days" beside it. Each finding is one row with a small icon, the sentence, and the action at the right. On a narrow screen the action is below the sentence.

Reading order: page title, heading of the card, then for each finding the sentence and its action, then filters and list.

Accessible use: the findings are a list, and icons are hidden from screen readers. Each action names its finding for a screen reader, because several can have the same label. The result is announced politely once. After **Show conversations** the focus moves to the number of conversations above the list, and after **Retry** it stays in the card. Everything works with the keyboard, at 320 px and in both themes.

## Failure behavior

| What happens | What the user sees |
| --- | --- |
| No live revision, only one revision, too few conversations | "Nothing unusual in this week's conversations.", if both rules ran |
| Records or revisions can't be read, or all four places are taken | "Insights unavailable" with **Retry**; the list keeps working |
| One rule takes too long | The findings of the other; without any, "Insights unavailable" with **Retry** |
| A new revision goes live | The next opening calculates again |
| The role is lost while the user waits | The server refuses, as for the list |
| The app restarts | The next opening calculates again |

Recovery: revert the change. Nothing is stored, so there is nothing to clean up.

## Project Structure

```text
code/management/
├── management_app/
│   ├── services/conversation_insights.py   # new: limits, both rules, the shared calculation
│   ├── state/conversation_insights.py      # new: the card
│   ├── state/conversations.py              # filters from a finding
│   ├── pages/conversations.py              # the card's section
│   ├── observability.py                    # conversations.insights
│   └── composition.py
└── tests/
    ├── unit/test_conversation_insights.py  # new: rules, reading, roles
    ├── unit/test_conversations_state.py    # filters from a finding
    ├── browser/test_conversations.py
    └── editor_app.py
docs/{management-frontend,testing}.md, docs/runbooks/monitoring.md
```

## Complexity Tracking

No violation to justify.
