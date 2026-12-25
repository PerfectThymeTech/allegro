# Agentic extension

A Spec Kit extension that connects the SDD process to GitHub issues, pull
requests, and agent sessions that can start and resume on any device.

| Command | Skill | Purpose |
| --- | --- | --- |
| `speckit.agentic.start` | `/speckit-agentic-start <issue>` | Start or resume SDD for an issue and advance until a human gate needs input |
| `speckit.agentic.status` | `/speckit-agentic-status [issue]` | Show the active feature or idea assessment, its gate ledger, open questions, and next step (read-only) |
| `speckit.agentic.pr` | `/speckit-agentic-pr` | Open or refresh the feature pull request; mark it ready when every gate passes |
| `speckit.agentic.context` | `/speckit-agentic-context` | Session-start context: restores `.specify/feature.json` and prints a one-line summary |
| `speckit.agentic.budget` | `/speckit-agentic-budget` | Session time budget after every tool call (`post_tool_use`): prints nothing while time remains, the minutes left after each push, and a stop notice under the reserve |
| `speckit.agentic.assess` | `/speckit-agentic-assess <issue>` | Run Spec Kit's bundled `assess` extension (intake, research, define, shape, decide) for an idea issue, with the same ledger and asynchronous questions, until a human accepts the verdict (see `docs/assessment.md`) |

**Hooks:** `after_specify` and `after_converge` run `speckit.agentic.pr`.
**Runtime events:** `session_start` runs `speckit.agentic.context`, and
`post_tool_use` runs `speckit.agentic.budget` after every tool call, so the
time budget is checked without the agent having to remember it. Copilot reads
`.github/hooks/speckit.json`; cloud agent sessions use it only from the default
branch. Each budget hook run leaves one line in the gitignored
`.runtime/budget-hook.log` next to this extension.

## Scripts

| Script | Purpose |
| --- | --- |
| `scripts/python/decisions.py` | Read-only clarify/analyze reconciliation (Python 3.9+). Accepts JSON on stdin, returns ready, blocked, settled and superseded choices plus finding dispositions on stdout. Invalid input or incomplete coverage stops the pass. Never fetches sources or writes gates. |
| `scripts/bash/resolve-feature.sh`, `scripts/powershell/resolve-feature.ps1` | Find the active feature in a fresh checkout. Checks, in order: `SPECIFY_FEATURE_DIRECTORY`; `ISSUE_NUMBER`; the `NNN-slug` branch name; spec directories changed against the default branch (for `copilot/*` branches). Only when no issue or `NNN-` branch names a feature does it fall back to `.specify/feature.json`, and then to the only feature that hasn't converged. A stale pointer therefore never overrides an explicit issue. |
| `scripts/python/gates.py` | Python helper (standard library only) for the gate ledger: `init`, `get`, `set`, `log`, `phase`, `status`, `check`, `progress` (tasks done and this session's scope), and `budget` (minutes left in a cloud agent session on GitHub Actions; exits non-zero under the reserve; `--format hook` is the `post_tool_use` hook's output). CI runs `check --require merge`. Two ledger kinds: SDD features (the default) and idea assessments (`init --kind assess`), each with its own keys, phases, labels, and merge rules. |

## Files per feature

| File | Owner | Purpose |
| --- | --- | --- |
| `specs/<NNN>-<slug>/gates.md` | Agent, human-gated | Ledger front matter, accepted risks, and history |
| `specs/<NNN>-<slug>/questions.md` | Agent | Open questions and, for clarify/analyze, the decision list, presentation ID, partial replies and scan inventory. Answer with that ID and named ready IDs together in chat or one `@copilot` PR comment. |
| `.specify/assessments/<NNN>-<slug>/gates.md`, `questions.md` | Agent, human-gated | The same for an idea assessment (`kind: assess`), next to the `assess` extension's artifacts |

The [question template](templates/questions-template.md) defines the input
fields and shared policy. Before applying replies and after a full scan,
verify original human sources and run
`python3 .specify/extensions/agentic/scripts/python/decisions.py` from the
repository root. On restart reload the independent scan and versioned
answers, not an old verification result. Keep approval separate.

## Install or update

```bash
specify extension add --dev tooling/speckit/extensions/agentic
```

The `Spec Kit sync` workflow runs this command for you.
