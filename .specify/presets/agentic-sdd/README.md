# Agentic SDD preset

A Spec Kit preset that adapts the core Spec-Driven Development commands to this
repository's human-gated, GitHub-native process. It composes with the core
commands (prepend, append, wrap, and section replacement) instead of forking
them, so Spec Kit upgrades keep flowing through.

| Command | Strategy | Change |
| --- | --- | --- |
| `speckit.specify` | prepend | The issue number becomes the feature number (`specs/042-slug/`). One feature per issue. Cloud agent sessions reuse their `copilot/*` branch. |
| `speckit.clarify` | wrap | Rounds of up to five questions repeat until a fresh scan finds nothing to ask. Questions are asked live or posted to `questions.md` for an `@copilot` reply. |
| `speckit.plan`, `speckit.tasks` | append | Update the gate ledger. A plan or task change after approval invalidates the approval. |
| `speckit.analyze` | wrap | Each finding becomes a question for the human. Answers are applied at the source, and passes repeat until clean. Ends with an explicit approval question. |
| `speckit.implement` | wrap | Refuses to run without a clean analyze loop and approval, and tracks progress in the ledger. |
| `speckit.converge` | wrap | Converge and implement repeat until `Converged`, with a five-pass safety valve. |
| `speckit.git.feature` | replace-section (`execution`) | Issue-linked or timestamp numbering. Never sequential, which collides in parallel work. |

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
