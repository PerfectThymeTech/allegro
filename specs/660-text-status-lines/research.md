# Decisions

## Progress reports of agents

- **Decision**: agents in text lose `report_progress` in every version. Decided by @marvinbuss (Q3).
- **Rationale**: each report costs the request that writes it and another one to go on. The issue measured 1.2 to
  5.7 seconds for each turn. Only without the tool is this ruled out.
- **Alternatives**:
  - Only change the default rules: published versions keep the old rules, and agents would still use the tool.
  - Run the report next to the answer: the model answers one call after the other, so it still needs two requests.

## An agent that calls the missing tool

- **Decision**: only that message fails, with the existing code `progress_unavailable`.
- **Rationale**: voice does the same since #582, so one path covers both.
- **Alternatives**: answer the call and go on: that is again an extra request, the fault of this issue.

## The rules for text

- **Decision**: one new rule in the default text rules, and one added sentence for texts that still
  mention the tool. The sentence for text has its own words, because the one for voice speaks of calls.
- **Rationale**: @marvinbuss wants agents to still say what they need and what failed (Q3).
- **Alternatives**:
  - Rewrite stored texts: published versions never change.
  - Add the sentence always: longer instructions for every agent without a benefit.
  - Count the sentence towards the size limit: a version at the limit would stop loading.

## The start and the end of a tool

- **Decision**: a new event `tool.status` with the ID of the tool and `started` or `ended`, only for a client
  that sets `toolStatus`. Decided by @marvinbuss (Q2).
- **Rationale**: the page learns about a tool today only when the turn is over (`turn.timing`). The ID is the one of
  `turn.timing`, so the page already has its name.
- **Alternatives**:
  - Use `turnTiming` as the switch: a console from before this feature sets it already and would end the test
    at an event that it doesn't know.
  - Send names: other clients would get internal names (Q2).
  - Reuse `progress`: it carries a sentence, and clients show it as a line.
  - Reuse `request.status`: it is for voice and has no tool.

## The handover while it happens

- **Decision**: use `agent.changed`, which the runtime already sends when a handover is applied.
- **Rationale**: it arrives before the next agent starts, also when Welcome hands over to Routing after the greeting. A
  refused handover sends nothing, as the spec wants.
- **Alternatives**: a new event for handovers: the same information twice.

## The place of the cue

- **Decision**: the last line inside the conversation, put back after each change of a row.
- **Rationale**: the answer appears there, and the line scrolls with the conversation.
- **Alternatives**:
  - Below the scrolling area: always visible, but away from the place of the answer.
  - A normal row: it would count towards the page's limit of rows and stay in saved turns.

## The clock

- **Decision**: the seconds count from the time the message was sent. If an earlier message was still being
  answered, they count from the end of that answer. The greeting isn't an answer to a message, so it
  doesn't restart them.
- **Rationale**: FR-006 names exactly these two starts.
- **Alternatives**: a new start at each handover or tool: it hides how long the person has waited.
