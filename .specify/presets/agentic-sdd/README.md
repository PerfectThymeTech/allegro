# Agentic SDD preset

A Spec Kit preset that adapts the core Spec-Driven Development commands to this
repository's human-gated, GitHub-native process. It composes with the core
commands (prepend, wrap, and section replacement) instead of forking
them, so Spec Kit upgrades keep flowing through.

| Command | Strategy | Change |
| --- | --- | --- |
| `speckit.specify` | prepend | The issue number becomes the feature number (`specs/042-slug/`). Capture `sdd-scope` from evidence. One feature per issue. Cloud agent sessions reuse their `copilot/*` branch. |
| `speckit.clarify` | wrap | Ask everything in the first round, then settle what the policy allows and repeat until a fresh scan finds nothing. Show all ready IDs in groups of five, live or in `questions.md`. For diagrams, UI or other visual output, require a human answer about structure, layout and intended reading. |
| `speckit.plan` | wrap | Select evidence before setup and verify it before updating the ledger. A plan change invalidates analysis and approval and supersedes open analyze questions. |
| `speckit.tasks` | wrap | Plan one independently verifiable push per task. Use applicable project checks to group required edits and describe the expected result. Regeneration still invalidates stale analysis and approval and supersedes open analyze questions. |
| `speckit.analyze` | wrap | Check each planned push against project rules without running validators. Distinguish broken dependencies from required failing steps and passing rejection tests. Capture all finding IDs before grouping. Fix LOW and MEDIUM findings where the policy allows, ask about the rest in groups of ten, repeat until clean, then request approval separately. |
| `speckit.implement` | wrap | Refuses to run without a clean analyze loop and approval. Each session implements one `tasks.md` phase (at most 10 tasks), pushes one commit per task, checks the session time budget before each task, and pauses cleanly (logged as `paused ...` in the ledger) when the scope or the budget is used up. The clarify, analyze, and converge loops check the budget before each round or pass too. |
| `speckit.converge` | wrap | Converge and implement repeat until `Converged`, with a five-pass safety valve. A scope change in a converge answer reopens clarify, plan, tasks, analyze, approval, implement, and converge. |
| `speckit.git.feature` | replace-section (`execution`) | Issue-linked or timestamp numbering. Never sequential, which collides in parallel work. |

Use `gates.py status --feature-dir <dir> --format json` before planning.
Only a verified internal repair with unchanged intent and no other impact
uses a short plan instead of generating supporting documents. Standard and
high-risk plans keep the full path and combine all applicable designs.
`check --through plan` validates that prospective stage without advancing it.
Neither omissions nor a passing check replace human decisions.

Clarify and analyze use the agentic [decision policy](../../extensions/agentic/templates/questions-template.md)
and `decisions.py` by default. One named reply with the displayed immutable
presentation ID can span display groups.
Retain partial answers, verify sources again on restart and show settled
choices as context. Never infer intent, risk acceptance or approval.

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
