# Agentic workflows: one run

Intake, the spec-conformance review, review triage, and the dashboard are
[GitHub Agentic Workflows](https://github.github.com/gh-aw/). Each run has the
same shape: deterministic checks first, then a read-only agent, then a
separate job that applies the agent's requested writes. Details are in
[setup](../setup.md#turn-on-the-agentic-workflows) and the
[process guide](../process.md).

```mermaid
flowchart TD
    E["Event<br/>label · review · dispatch · schedule"] --> P{"Pre-activation<br/>no AI"}
    P -- "AGENTIC_WORKFLOWS off,<br/>no write access, or<br/>nothing to do" --> X["Skipped"]
    P -- "secret missing<br/>or placeholder" --> F["Fails fast:<br/>secret not set up"]
    P -- "issue author or a commenter<br/>isn't a collaborator" --> RF["Label removed,<br/>re-file comment"]
    P --> A["Activation<br/>prompt + agent file<br/>from the base branch"]
    A --> AG["Agent: Copilot engine<br/>COPILOT_GITHUB_TOKEN<br/>read-only, firewalled"]
    AG --> D["Threat detection"]
    D --> SO["Safe outputs<br/>GITHUB_TOKEN writes"]
    SO --> W["Comments, labels,<br/>reviews, replies, push"]
    SO --> AS["Assign Copilot<br/>GH_AW_AGENT_TOKEN"]
    SO --> J["Follow-up job:<br/>dispatch SDD gates, CI,<br/>triage, or spec review"]
```

| Workflow | Starts on | Pre-activation | Writes (safe outputs) | Follow-up |
| --- | --- | --- | --- | --- |
| SDD intake, Assess intake | `sdd:ready` or `assess:ready` added by someone with write access | Secrets; author gate (issue author and every comment, after locking the conversation) | Comment, labels, assign Copilot with the custom agent | — |
| SDD spec-conformance review | Ready for review, `sdd:re-review`, or dispatch | The live PR isn't from a fork (every trigger, fail-closed), secret | Review with inline comments, conformance labels, Copilot code review request | Dispatches review triage |
| SDD review triage | A review, a `triage:` reply, `sdd:re-triage`, or dispatch | The live PR isn't from a fork; threads that need triage (all pages); secret; then the lock label and a fresh `SDD gates` run | Push to the PR branch, thread replies and resolutions, labels, summary | Lock label off; dispatches `SDD gates` and `CI`, and the spec review after spec fixes |
| SDD daily dashboard | Daily (when `SDD_DASHBOARD` is `on`) or by hand | Secret | Create or update the dashboard issue | — |

The **SDD triage sweep** (`sdd-triage-sweep.yml`) isn't an agentic workflow:
it has no agent. Every 15 minutes it dispatches review triage for pull requests
whose Copilot code review threads triage hasn't handled, because GitHub
doesn't run workflows for Copilot's review events
([details](../setup.md#copilot-code-reviews-and-the-triage-sweep)).
