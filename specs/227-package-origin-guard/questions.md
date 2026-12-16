---
feature: 227-package-origin-guard
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Background for all three questions is in the [spec's Context](spec.md#context).
One finding matters for Q1: a cloud agent's Git configuration redirects hooks
to its own directory, which chains only the commit-message hook. A
conventionally installed pre-commit or pre-push hook is therefore skipped by
agent checkpoints today.

## Q1: Guard before a commit leaves the workspace

**Question:** How should the staged-content and outbound-history guard be enforced for cloud-agent checkpoints and contributor commits? (FR-005)

Why it matters: It decides whether an agent checkpoint can still publish a private origin, and how much every checkpoint slows down.

**Recommended:** Option A: a guard-only hook takes seconds, works through the agent's redirected hook chain, and keeps the slower lint and type checks where they are today; CI stays the backstop.

| Option | Description |
| --- | --- |
| A | Dedicated guard-only Git hooks (on commit and on push), installed by the cloud-agent setup and by the documented contributor setup, wired so the agent's redirected hook chain still runs them. |
| B | The full pre-commit suite (lint, types, Terraform, secrets and the guard) installed as Git hooks for agents and contributors; more coverage, but checkpoints take minutes. |
| C | No hooks: the instructions require agents and contributors to run an explicit guard command before each checkpoint; CI catches anything missed. |
| Short | Provide a different short answer (<=5 words) |

## Q2: Frontend generation and the frontend lock

**Question:** Should frontend generation and the management tests run against an isolated copy so the tracked frontend lock is never rewritten, or keep running in place and verify and restore only the tool-owned files afterwards? (FR-007, FR-008)

Why it matters: Running in place leaves a window, as long as a build or test suite, in which the tracked lock holds the mirror origin and a concurrent commit can capture it.

**Recommended:** Option A: isolation removes the window itself instead of relying on the commit guard to catch it, and it can't overwrite a contributor's edit because the tracked files are never touched.

| Option | Description |
| --- | --- |
| A | Isolate: generation writes the private-mirror lock only into an ignored, disposable location; the tracked lock stays byte-identical during and after the run, and the tool only reports a difference. |
| B | Verify and restore in place: keep today's save-and-restore, but restore only when a file still holds exactly what the tool wrote, otherwise keep the contributor's edit and report a conflict; the commit guard (Q1) covers the window during the run. |
| C | Isolate frontend generation (`ci.py frontend`), but verify and restore in place for the management tests. |
| Short | Provide a different short answer (<=5 words) |

## Q3: Contaminated intermediate commits in a pull request

**Question:** When a pull request's final tree is clean but one of its commits introduced a private origin, should the CI check fail and block the merge, or only warn? (FR-009)

Why it matters: Blocking forces the manual history repair (or a fresh branch) before merge; warning lets the pull request merge while the contaminated commit stays reachable from the pull request's published history.

**Recommended:** Option A: the contaminated commit is already published on the pull request, and a blocking check makes sure a maintainer decides on the recovery before merge instead of discovering it later.

| Option | Description |
| --- | --- |
| A | Fail the required check on drafts and ready pull requests alike, with a fixed diagnostic that names the commit and links the recovery procedure. |
| B | Report a non-blocking warning on the pull request; only the final-tree and full-history checks keep blocking. |
| C | Warn on drafts, fail once the pull request is ready for review. |
| Short | Provide a different short answer (<=5 words) |
