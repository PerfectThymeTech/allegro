# Parallel features without collisions

Each issue owns its own feature number, directory, branch, and pull request,
so many people and agents can work at the same time. Feature numbers come
from issue numbers, never from a shared counter.

```mermaid
flowchart LR
    subgraph A["Alice: issue #42"]
        A1["Branch<br/>copilot/… or 042-photo-albums"] --> A2["specs/042-photo-albums/"] --> A3["PR #50"]
    end
    subgraph B["Bob: issue #57"]
        B1["Branch<br/>057-export-csv"] --> B2["specs/057-export-csv/"] --> B3["PR #61"]
    end
    subgraph S["Shared assets"]
        S1["Constitution, .specify/,<br/>tooling/, .github/"]
    end
    A3 --> M["main"]
    B3 --> M
    S1 -. "own PRs only" .-> M
```

| Collision risk | How the harness prevents it |
| --- | --- |
| Two features get the same number | The number is the issue number (`042`); without an issue, a timestamp |
| Two agents edit the same spec | One directory per issue; `SDD gates` fails a PR that edits two feature directories, or that changes behavior under another issue's (already merged) feature directory |
| Shared agent context file conflicts | The `agent-context` extension isn't installed; feature context stays inside `specs/<feature>/` |
| Lost "current feature" pointer in a new session | `resolve-feature` rebuilds the gitignored `.specify/feature.json` from the issue, branch, or branch diff |
| Constitution or tooling drift inside feature PRs | Shared assets change only in dedicated PRs (*One Issue, One Feature, One Branch, One Pull Request* in the constitution) |
| Parallel PRs edit the same file | The merge queue tests each PR on top of the ones ahead of it. The `sdd-developer` agent merges `main` into its branch when it resumes and before it ends a session, and **SDD conflicts** mentions people when a PR still conflicts (GitHub runs no checks on it then) |
| Two sessions on one checkout | Set `SPECIFY_FEATURE_NO_PERSIST=1` and `SPECIFY_FEATURE_DIRECTORY` per session, or use separate worktrees |
