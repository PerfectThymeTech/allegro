# Idea assessment: idea issue to verdict

An optional step before the SDD pipeline. 🧑 marks the steps where a human
decides. Details are in [the assessment guide](../assessment.md).

```mermaid
flowchart TD
    I["Idea issue<br/>(Idea assessment form)"] --> T{"Triage 🧑<br/>add assess:ready"}
    T --> A["Assess intake workflow<br/>assigns idea-assessor"]
    A --> S["intake → research → define<br/>→ shape → decide"]
    S --> V{"Verdict"}
    V -- "needs-clarification" --> Q["Questions on the PR 🧑<br/>@copilot Q1: ..."]
    Q --> RF["Refine artifacts<br/>revise decision.md"]
    RF --> V
    Q -- "park" --> AC
    V -- "go or kill" --> AC{"Accept verdict 🧑<br/>accept · override"}
    AC --> R["Reviews + triage<br/>SDD gates"]
    R --> M["Merge 🧑"]
    M --> O{"Assessment outcome<br/>workflow"}
    O -- "go" --> F["Feature issue<br/>sdd:feature + sdd:triage"]
    O -- "kill or parked" --> C["Idea closed<br/>as not planned"]
    F --> SDD["Triage 🧑, then<br/>the SDD pipeline"]
```

| Step | Actor | Where it happens |
| --- | --- | --- |
| Idea, triage | Requester, maintainer | Issue (web or GitHub Mobile) |
| Five stages, refinement | `idea-assessor` agent (cloud agent, IDE, or CLI) | `.specify/assessments/<NNN>-<slug>/` on a branch + draft pull request |
| Questions, verdict acceptance | Human | Pull request comments (`@copilot ...`) or a live session |
| Reviews, gates | Separate agents, review triage, `SDD gates` | Pull request |
| Outcome | `Assessment outcome` workflow | The idea issue and, for `go`, a new feature issue |
