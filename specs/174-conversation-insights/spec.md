# Feature Specification: Console v2 · Conversations: insights

**Feature Branch**: `copilot/feature-console-v2-insights`

**Issue**: #174

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Console v2 · Conversations: insights](https://github.com/PerfectThymeTech/allegro/issues/174): the Conversations page shows one conversation per row, so a pattern over many of them stays hidden, for example an agent that callers interrupt more often since the last release.

An **Insights** card shows at most three findings. Two fixed rules calculate them from stored numbers; no model reads conversations.

```sdd-scope
{
  "repair": false,
  "expected": "The Conversations page has an Insights card with at most three findings from two fixed rules: an agent interrupted more often on the live revision than on the one before, and conversations that Routing sent to one community and that moved on to another. Each finding holds only names and numbers and leads to the matching conversations or to the Routing agent",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see a new card on the Conversations page"},
    "intentChanged": {"value": "yes", "fact": "The page only lists single conversations today; the card adds findings over many of them"},
    "interaction": {"value": "yes", "fact": "Adds a card with the actions Show conversations, Open Routing and Retry"},
    "interface": {"value": "no", "fact": "Uses the existing reads of conversation records and published revisions; no route or setting changes"},
    "data": {"value": "no", "fact": "Findings are calculated from stored records and kept in memory only; no stored form changes"},
    "access": {"value": "no", "fact": "The roles of the Conversations page apply to the findings, and the access to Studio stays as it is"},
    "security": {"value": "no", "fact": "Adds no input from users and no permission; the server checks the role also for a shared result"},
    "privacy": {"value": "no", "fact": "Findings hold only counts and names of agents and communities, and logs hold no conversation ids"},
    "breaking": {"value": "no", "fact": "The list, its filters, the details and the export keep working as today, also when the card fails"},
    "destructive": {"value": "no", "fact": "The rules only read"},
    "irreversible": {"value": "no", "fact": "Nothing is stored, so reverting the change restores today's page"}
  }
}
```

Acceptance scenarios: new cases for both rules at their limits, too little data, the choice of three findings, nothing found, a failed calculation, a skipped rule and the roles, listed under the user stories below.

Visual decision: one card over the full width between the page header and the filters, because the filters don't change it. It reads from top to bottom: the heading "Insights" with "Last 7 days", then one row per finding with a small icon for its rule, the sentence, and its action at the right. On a narrow screen the action is below the sentence. "Nothing unusual in this week's conversations." or "Insights unavailable" with **Retry** takes the place of the rows, and "Looking for patterns…" while the findings are calculated. The second lines of the issue's image are left out, because they say what callers talked about.

Diagram decision: not required

The card uses the reads of conversations and revisions that the existing diagrams show.

## Clarifications

### Session 2026-12-28

Copilot decided the answers to Q1 to Q3 and the rule for reading in the maintainer's local Allegro Project, under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). His account
posted them in [this comment](https://github.com/PerfectThymeTech/allegro/pull/508#issuecomment-8162916443). They aren't
personal decisions of the maintainer.

- Q: Which conversations of the revision before are compared with the last seven days of the live revision? → A: Those from the seven days before the live revision was published, as long as these records exist. (Q1, FR-001)
- Q: Are an agent's interruptions divided by the voice conversations it took part in, or by all of the revision? → A: By those it took part in, with at least 50 of them on each side. (Q2, FR-001)
- Q: How are findings of the two rules ranked? → A: By one number for both: the additional interruptions of this week, or the conversations that moved on. (Q3, FR-005)
- The same comment decides how the card reads: in pages with pauses, as the export does, and never with more than one of the runtime's four places for reads. The read is shared by everybody and doesn't count for a person's limit (#502). If a week has more records than a rule can read in its time, the rule is skipped. (FR-012)
- Q: Is a skipped rule tried again within the hour? → A: Not when the page opens, because the week won't have fewer records a minute later. Only **Retry** tries again, and it shows only when there is no finding. (agent decision Q4, FR-010, FR-011)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See that callers interrupt an agent more often (Priority: P1)

An editor sees that callers interrupt the Billing agent more often since R13 and looks at these conversations.

**Why this priority**: It shows a side effect of a release that no single conversation shows.

**Independent Test**: Store voice conversations on two revisions with known interruptions and handovers, open the page and follow the action.

**Acceptance Scenarios**:

1. **Given** R13 is live and an agent is interrupted 12 % more often per voice conversation than on the revision before, with at least 50 voice conversations on each side, **When** the page opens, **Then** the card says "Interruptions on Billing Desk up 12% since R13".
2. **Given** an increase of exactly 10 % with exactly 50 voice conversations on each side, **Then** there is a finding. **Given** a smaller increase or 49 on one side, **Then** there is none.
3. **Given** two agents spoke in a conversation, **When** a caller interrupts, **Then** the interruption counts for the agent that was speaking with the caller at that time.
4. **Given** the finding, **When** the user selects **Show conversations**, **Then** the list shows the conversations of the last seven days for the agent's community and the live revision.

### User Story 2 - See that Routing's choice often doesn't last (Priority: P1)

An editor sees that conversations sent to Billing often move on to Technical Support, and opens Routing to improve it.

**Why this priority**: It points at the one agent that can be improved.

**Independent Test**: Store conversations with known handovers, open the page and follow the action.

**Acceptance Scenarios**:

1. **Given** 9 conversations of the last seven days that Routing sent to Billing and that then moved on to Technical Support, **When** the page opens, **Then** the card says "9 conversations moved from Billing to Technical Support".
2. **Given** 5 such conversations, **Then** there is a finding. **Given** 4, **Then** there is none.
3. **Given** the finding, **When** a user who can open Studio selects **Open Routing**, **Then** Studio opens with the Routing agent.
4. **Given** a user who can't open Studio, **Then** the finding has no **Open Routing** button.

### User Story 3 - Trust the card (Priority: P2)

Users can tell "nothing found" from "not calculated", and the list never depends on the card.

**Why this priority**: A wrong all-clear is worse than no card.

**Independent Test**: Open the page with too little data, with a failed read, with a rule that takes too long, and without the role.

**Acceptance Scenarios**:

1. **Given** more than three findings, **Then** the three with the largest effect are shown.
2. **Given** both rules ran and found nothing, also because there was too little data, **Then** the card says "Nothing unusual in this week's conversations."
3. **Given** the numbers can't be read, **Then** the card says "Insights unavailable" with **Retry**, and the list keeps working.
4. **Given** one rule takes too long, **Then** it is skipped and the findings of the other are shown. Without any, the card says "Insights unavailable" and not that nothing is unusual.
5. **Given** a user who can't read conversations, **Then** the server refuses the findings as well, also when a result is already there.

### Edge Cases

- There is only one published revision: the interruption rule finds nothing.
- An agent is missing in one of the two revisions, or was never interrupted on the revision before: there is no percentage, so there is no finding.
- An agent belongs to no community, such as Welcome or Routing: **Show conversations** opens the list for the agent and the revision.
- A conversation used several revisions: it doesn't count for the interruption rule.
- A record holds only a part of its handovers or interruptions: it isn't counted by a rule that needs them.
- A refused handover isn't a move.
- A conversation went from Billing back to Routing and then to Technical Support: it moved on to Technical Support. One that returned to Billing didn't move on.
- A conversation moved on several times: it counts once, for the first community and the next one.
- An agent or community was renamed: the finding shows the name in the live revision. One that isn't in the live revision gives no finding.
- A new revision goes live within the hour: the card never compares with a wrong "since" revision; the result is calculated again.
- Many people open the page at once: the findings are calculated once.
- The records of the revision before were deleted, because it was replaced long ago: there is too little data, so there is no finding.
- The runtime is busy with other reads and refuses one: the numbers can't be read, and the card offers **Retry**.

## Requirements *(mandatory)*

### Functional Requirements

**Rules**

- **FR-001 Interruptions**: There is a finding for each agent whose interruptions per voice conversation on the live revision are at least 10 % higher than on the revision published before it, with at least 50 voice conversations on each side. It says "Interruptions on {agent} up {n}% since {live revision}".
  - The live side is the last seven days. The other side is the seven days before the live revision was published.
  - Only voice conversations the agent took part in count, both for the rate and for the 50. It took part if it started the conversation or got it by an applied handover.
- **FR-002 Interrupted agent**: An interruption counts for the agent that had the conversation at that time, according to the applied handovers in the record.
- **FR-003 Moves**: There is a finding for each pair of communities with at least 5 conversations in the last seven days that Routing sent to the first one and that then moved on to the second. It says "{n} conversations moved from {first} to {second}".
- **FR-004 Which conversations**: As soon as the compared period holds a real conversation, test conversations are left out. Console tests, simulated callers and quality runs are test conversations. Conversations that tested a draft never count.
- **FR-005 Selection**: At most three findings are shown, those with the largest effect first. The effect of an increase is the number of additional interruptions of this week: those on the live revision minus those expected at the rate before. The effect of a move is the number of conversations.
- **FR-006 Limits**: The limits (10 %, 50, 5, three findings) are fixed, kept in one place and documented. They apply to the exact values; only the shown percentage is rounded.

**Card**

- **FR-007 Content**: A finding holds only names of agents, communities and revisions, and numbers. It never says what a caller talked about.
- **FR-008 Actions**: **Show conversations** sets the list to the agent's community, the live revision and the last seven days. **Open Routing** opens Studio with the Routing agent and is there only for users who can open Studio.
- **FR-009 Nothing found**: The card says "Nothing unusual in this week's conversations." only if both rules ran.
- **FR-010 Failure**: If the numbers can't be read, or a rule was skipped and there is no finding, the card says "Insights unavailable" with **Retry**. The list, its filters and the details don't wait for the card.

**Operation**

- **FR-011 Shared result**: The server calculates the findings at most once an hour for the same live revision and shares them between all users. A failure isn't kept, so the next request calculates again. A result with a skipped rule is kept like any other; only **Retry** calculates it again before the hour is over.
- **FR-012 Reading**: The calculation reads in pages with a pause after each and never has more than one read at the runtime at a time. Each rule has a time limit. A rule that can't read all its records in that time is skipped and never judges a part of them; the other one still counts.
- **FR-013 Roles**: The roles of the Conversations page apply. The server checks them for each request, also when the result is already there.
- **FR-014 Logs**: Logs hold the rule, the number of findings and the duration, and never conversation ids.
- **FR-015 Availability**: The card exists only in v2.
- **FR-016 Accessibility**: Everything works with the keyboard, in both themes and at 320 px.
- **FR-017 Documentation**: `docs/management-frontend.md` describes the card, both rules and the limits.

### Key Entities

- **Finding**: the result of one rule: its names and numbers, its effect and its action. It is never stored and refers to no conversation.
- **Conversation record** (#118): the stored events and timings of one conversation, including revision, channel, origin, handovers and interruptions.

## Success Criteria *(mandatory)*

- **SC-001**: With prepared conversations, every finding at a limit appears, and none below it.
- **SC-002**: From a finding, a user reaches the matching conversations or the Routing agent with one action.
- **SC-003**: The rows of the list appear as fast as without the card, also when the card fails.
- **SC-004**: However many people open the page, the findings are calculated at most once an hour while they succeed.
- **SC-005**: No finding and no log entry holds conversation text, caller data or a conversation id.

## Scope

**In**: the card and the two rules.

**Out**: findings from a model, findings from quality runs (#172), more rules, hiding a finding, and notifications.

## Assumptions

- "Since R13" names the live revision, because the issue speaks of the time since the last release.
- "Moved on" means the next other community, whoever handed the conversation over. The numbers can't tell a wrong choice of Routing from a caller with a second request, so the card only says that conversations moved.
- The page's filters don't change the card.
- The issue decides the data, the hourly calculation, how the interrupted agent is found, and the limits.
- The Conversations page (#133), the link that opens an agent in Studio (#134) and the conversation records (#118) are on `main`.
