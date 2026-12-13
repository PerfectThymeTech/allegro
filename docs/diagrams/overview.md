# Overview: issue to merged pull request

The end-to-end cycle. 🧑 marks the steps where a human decides. Everything
else is done by agents or automation. Details are in [the process guide](../process.md).
An uncertain idea can go through an optional
[idea assessment](idea-assessment.md) first; a `go` verdict opens the issue
at the top of this diagram.

```mermaid
flowchart TD
    I["Issue<br/>(Feature request form)"] --> T{"Triage 🧑<br/>add sdd:ready"}
    T --> A["Intake workflow<br/>author gate, assigns Copilot"]
    A --> S["Specify<br/>spec + draft PR"]
    S --> C["Clarify loop 🧑<br/>until no questions"]
    C --> P["Plan + tasks"]
    P --> N["Analyze loop 🧑<br/>until no findings"]
    N --> AP{"Approve 🧑"}
    AP --> IM["Implement"]
    IM --> CV["Converge loop<br/>until Converged"]
    CV --> R["PR ready for review"]
    R --> RV["Reviews by separate agents<br/>code review + spec review"]
    RV --> TR["Review triage<br/>apply · reject · escalate 🧑"]
    TR --> G["SDD gates + CI"]
    G --> M["Merge 🧑"]
```

| Step | Actor | Where it happens |
| --- | --- | --- |
| Issue, triage | Requester, maintainer | Issue (web or GitHub Mobile) |
| Specify → converge | `sdd-developer` agent (Copilot cloud agent, IDE, or CLI) | Branch + draft pull request |
| Clarify, analyze, approve | Human | Pull request comments (`@copilot ...`) or a live session |
| Intake | SDD intake agentic workflow (checks the issue's author and completeness, then assigns Copilot) | Issue labels and comments |
| Reviews | Copilot code review, the spec-conformance review agentic workflow | Pull request reviews |
| Review triage | SDD review triage agentic workflow; a human answers escalated threads | Review threads (`triage: apply`, `triage: reject <reason>`, `triage: <instructions>`, or `triage: explain <question>`) |
| Gates | GitHub Actions (`SDD gates`, `CI`) | Pull request checks |
| Merge | Human | Pull request |
