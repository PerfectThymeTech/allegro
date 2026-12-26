# Human-in-the-loop clarify and analyze loops

Both loops repeat until a fresh pass finds nothing. A human answers the first
clarify round and every serious choice. The agent settles
[the rest](../process.md#what-the-agent-decides-itself). It picks the
interaction mode per session:

- **Live**: a person is in the chat (IDE, Copilot CLI, or the Copilot app), so
  the agent shows every ready, blocked and settled choice together and waits
  for one reply naming any ready IDs.
- **Async**: the agent runs unattended (issue assignment, `@copilot` mention,
  or an intake workflow). It writes `questions.md`, sets `awaiting: human`, and stops.
  You answer with one pull request comment from any device.

## Clarify loop (`/speckit-clarify`)

```mermaid
flowchart TD
    S["Scan spec for ambiguity"] --> Q{"Questions left?"}
    Q -- "no" --> D["clarify: passed ✅"]
    Q -- "yes" --> G{"May the agent<br/>decide?"}
    G -- "yes, after round 1" --> AD["Agent applies and<br/>logs its choice"]
    AD --> S
    G -- "no" --> M{"Human in session?"}
    M -- "live" --> L["Show all ready choices<br/>one reply across groups"]
    M -- "async" --> W["Write questions.md<br/>awaiting: human"]
    W --> X["PR comment<br/>@copilot Q1: B, Q2: yes"]
    X --> I["Integrate answers<br/>into spec.md"]
    L --> I
    I --> S
```

Each round shows every question that needs a human. Groups of five are for display
only; one reply can answer ready questions across groups. Low-impact items
can be deferred only when the human explicitly agrees. Scope, security,
data, and acceptance questions can't be deferred.

## Analyze loop (`/speckit-analyze`)

```mermaid
flowchart TD
    A["Analyze pass<br/>(read-only)"] --> F{"Findings?"}
    F -- "yes" --> G{"May the agent<br/>decide?"}
    G -- "yes, LOW/MEDIUM" --> AD["Agent chooses the fix<br/>and logs it"]
    AD --> E
    G -- "no" --> Q["Questions for the rest<br/>with recommended fixes"]
    Q --> H["Human picks a fix,<br/>or accepts LOW/MEDIUM risk"]
    H --> E["Apply fix in<br/>spec / plan / tasks"]
    E --> A
    F -- "no" --> AP{"Approve design and<br/>agent decisions? 🧑"}
    AP -- "changes" --> E
    AP -- "approve" --> OK["analyze: passed<br/>approval: approved ✅"]
```

Findings that one answer fully resolves share a question. Groups of ten are
for display only; one reply can answer ready questions across groups.
CRITICAL and HIGH findings must be fixed; they can't be accepted.
Constitution conflicts are never accepted in a feature pull request.
