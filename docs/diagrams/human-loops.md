# Human-in-the-loop clarify and analyze loops

Both loops repeat until a fresh pass finds nothing. A human answers every
question. The agent picks the interaction mode per session:

- **Live**: a person is in the chat (IDE, Copilot CLI, or the Copilot app), so
  the agent asks one question at a time.
- **Async**: the agent runs unattended (issue assignment, `@copilot` mention,
  or an intake workflow). It writes `questions.md`, sets `awaiting: human`, and stops.
  You answer with one pull request comment from any device.

## Clarify loop (`/speckit-clarify`)

```mermaid
flowchart TD
    S["Scan spec for ambiguity"] --> Q{"Questions left?"}
    Q -- "no" --> D["clarify: passed ✅"]
    Q -- "yes" --> M{"Human in session?"}
    M -- "live" --> L["Ask one at a time"]
    M -- "async" --> W["Write questions.md<br/>awaiting: human"]
    W --> X["PR comment<br/>@copilot Q1: B, Q2: yes"]
    X --> I["Integrate answers<br/>into spec.md"]
    L --> I
    I --> S
```

Each round asks up to five questions. Low-impact items can be deferred only
when the human explicitly agrees. Scope, security, data, and acceptance
questions can't be deferred.

## Analyze loop (`/speckit-analyze`)

```mermaid
flowchart TD
    A["Analyze pass<br/>(read-only)"] --> F{"Findings?"}
    F -- "yes" --> Q["One question per finding<br/>with recommended fix"]
    Q --> H["Human picks a fix,<br/>or accepts LOW/MEDIUM risk"]
    H --> E["Apply fix in<br/>spec / plan / tasks"]
    E --> A
    F -- "no" --> AP{"Approve for<br/>implementation? 🧑"}
    AP -- "changes" --> E
    AP -- "approve" --> OK["analyze: passed<br/>approval: approved ✅"]
```

CRITICAL and HIGH findings must be fixed; they can't be accepted.
Constitution conflicts are never accepted in a feature pull request.
