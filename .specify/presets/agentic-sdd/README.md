# Agentic SDD preset

A Spec Kit preset that adapts the core Spec-Driven Development commands to this
repository's human-gated, GitHub-native process. It composes with the core
commands (prepend, append, wrap, and section replacement) instead of forking
them, so Spec Kit upgrades keep flowing through.

| Command | Strategy | Change |
| --- | --- | --- |
| `speckit.specify` | prepend | The issue number becomes the feature number (`specs/042-slug/`). One feature per issue. Cloud agent sessions reuse their `copilot/*` branch. |
| `speckit.clarify` | wrap | Rounds of up to five questions repeat until a fresh scan finds nothing to ask. Questions are asked live or posted to `questions.md` for an `@copilot` reply. When the feature produces diagrams, UI, or other visual output, at least one question covers its structure, layout, and intended reading. |
| `speckit.plan` | append | Update the gate ledger. A plan change invalidates analysis and approval and supersedes open analyze questions. |
| `speckit.tasks` | wrap | Plan one independently verifiable push per task. Use applicable project checks to group required edits and describe the expected result. Regeneration still invalidates stale analysis and approval and supersedes open analyze questions. |
| `speckit.analyze` | wrap | Check each planned push against project rules without running validators. Distinguish broken dependencies from required failing steps and passing rejection tests. Each finding goes to the human; repeat until clean, then ask for approval. |
| `speckit.implement` | wrap | Refuses to run without a clean analyze loop and approval. Each session implements one `tasks.md` phase (at most 10 tasks), pushes one commit per task, checks the session time budget before each task, and pauses cleanly (logged as `paused ...` in the ledger) when the scope or the budget is used up. The clarify, analyze, and converge loops check the budget before each round or pass too. |
| `speckit.converge` | wrap | Converge and implement repeat until `Converged`, with a five-pass safety valve. A scope change in a converge answer reopens clarify, plan, tasks, analyze, approval, implement, and converge. |
| `speckit.git.feature` | replace-section (`execution`) | Issue-linked or timestamp numbering. Never sequential, which collides in parallel work. |

Both `speckit.tasks` and `speckit.converge` keep checks and expected outcomes
in the task. When a task requires recording results or allocations, it names
ledger history (`gates.py log`), the feature's `research.md` or the pull request.
`speckit.analyze` flags directions to put evidence anywhere in `tasks.md`,
even if the instruction just says “beside this task”. If an approved task
already says that, `speckit.implement` records the evidence in one of the
three places above and changes only the checkbox, not the approved text.

The preset requires the bundled `git` extension and this repository's
[`agentic` extension](../../extensions/agentic/README.md).

## Install or update

The `Spec Kit sync` workflow (`.github/workflows/speckit-sync.yml`) installs
this preset. To install it by hand from the repository root:

```bash
specify preset add --dev tooling/speckit/presets/agentic-sdd --priority 5
```

After editing files here, reinstall: `specify preset remove agentic-sdd`, then
run the add command again. Alternatively, run the sync workflow.

After sync, compare the SHA-256 of each changed skill with its entry in
`.specify/integrations/copilot.manifest.json`. Use the committed bytes, for
example `git show HEAD:.github/skills/speckit-implement/SKILL.md | sha256sum`
in Bash. Spec Kit 1.4.7 can record the previous composition's digest before
the preset update, making the new skill look locally modified.
