# Work from any device

All state lives on GitHub: the issue, the pull request, the agent session, and
the gate ledger in the branch. Any client can see where a feature stands and
continue it. Details are in [the device guide](../devices.md).

```mermaid
flowchart TD
    W["Web"] --> GH["GitHub<br/>issues · PRs · Agents tab"]
    MB["GitHub Mobile"] --> GH
    APP["Copilot app"] --> GH
    IDE["VS Code / JetBrains"] --> GH
    CLI["Copilot CLI"] --> GH
    GH --> CS["Copilot agent session<br/>(cloud)"]
    CS --> PR["Draft PR<br/>status block + questions"]
    PR --> L["specs/…/gates.md<br/>(source of truth)"]
    L --> R["Any new session resumes<br/>/speckit-agentic-start"]
```
