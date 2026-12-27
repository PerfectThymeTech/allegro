# Review, triage, and merge

The implementing agent never reviews its own work. When the pull request leaves
draft, two separate agents review it. A third agent, the review triage,
decides what happens to each review comment. Deterministic checks gate the
merge. The reviewer and the triage are GitHub Agentic Workflows: read-only
agents whose replies, labels, and commits go through safe outputs. Because
those writes use `GITHUB_TOKEN`, which doesn't trigger workflows, the
workflows start the next step themselves (dashed arrows).

```mermaid
flowchart LR
    R["PR: Ready for review"] --> CR["Copilot code review"]
    R --> SR["Spec-conformance<br/>review"]
    CR -. "sweep" .-> T{"Review triage<br/>per thread"}
    SR --> T
    T -- "apply" --> AP["Fix pushed,<br/>thread resolved"]
    T -- "reject" --> RJ["Evidence reply,<br/>thread resolved"]
    T -- "escalate" --> ES["sdd:needs-input 🧑<br/>triage: apply / reject /<br/>instructions / explain"]
    ES --> T
    SR -. "dispatch" .-> T
    G -. "code changed" .-> SR
    G -. "code changed" .-> CR
    AP -. "dispatch" .-> G["SDD gates + CI<br/>0 open threads"]
    RJ --> G
    G --> H["Human: Merge when ready 🧑"]
    H --> Q["Merge queue<br/>checks again, squash"]
```

| Actor | Does | Trigger |
| --- | --- | --- |
| Copilot code review | Reviews bugs, security, and code quality, using `REVIEW.md` and the repository instructions | The ruleset (when available), the triage sweep, or a manual request |
| Triage sweep (`sdd-triage-sweep.yml`, no AI) | Dispatches review triage for a PR with unresolved Copilot threads that triage hasn't handled, and starts the [next review](../process.md#the-next-review-after-fixes), acting for the person who requested the review | A requested Copilot review (it waits up to 10 minutes for it), `SDD gates` finding such a thread, a finished session or a due review, or by hand, because GitHub doesn't run workflows for Copilot's review events |
| Spec-conformance review (`sdd-spec-review.md`) | Checks requirement and test coverage, scope, tasks, plan, gate ledger, and constitution | The PR is marked ready for review, the `sdd:re-review` label is added, or the triage sweep starts it after fixes, then [only for the changes](../process.md#the-next-review-after-fixes) |
| Review triage (`sdd-review-triage.md`) | Applies, rejects, or escalates each unresolved thread; never submits reviews; fixes on its own for two rounds in a row; then reruns `SDD gates` and `CI` | A person's review, a `triage:` reply in a thread, the `sdd:re-triage` label, or a dispatch from the spec-conformance review or the triage sweep. A deterministic pre-check skips the agent when no thread needs action |
| `SDD gates` check | Checks that the ledger is complete, all tasks are checked, no questions are open, **every review thread is handled**, triage isn't running, and the PR has one feature | Every PR update, review, and label change, after every triage round, and in the merge queue |
| `CI` checks | Runs the harness unit tests, ShellCheck, the action-pin check, actionlint, the agentic workflow lock check, and your project's build and tests | Every PR update, after a triage push, and in the merge queue |
| Merge queue | Runs the three required checks again on the latest default branch plus the queued pull requests, then squash-merges. Agents never add pull requests to it | A maintainer selects **Merge when ready** |
