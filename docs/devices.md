# Work from any device

You can track and continue any feature from a laptop, the web, or your phone.
Continuity doesn't depend on reopening one particular agent session. The
state of every feature is committed to its branch and shown on its pull
request:

- **Branch**: the spec, plan, tasks, code, the gate ledger `gates.md`, and
  open questions in `questions.md`.
- **Pull request**: a status block with the phase, the gates, and the open
  questions (`SDD gates` rewrites it from the ledger on every run); the
  conversation; reviews; checks.
- **Issue**: phase labels (`sdd:clarify`, `sdd:analyze`, …) and
  `sdd:needs-input` when the agent is waiting on you.

Any new session on any device runs `/speckit-agentic-start <issue>`, reads
that state, and resumes exactly where the last session stopped. See the
[diagram](diagrams/any-device.md).

## What each client can do

| Task | Web | GitHub Mobile | Copilot app | VS Code / JetBrains | Copilot CLI |
| --- | --- | --- | --- | --- | --- |
| Open a feature request (issue form) | ✅ | ✅ | — | ✅ (GitHub extension) | `gh issue create` |
| Start the agent (`sdd:ready`, or assign Copilot with `sdd-developer`) | ✅ | ✅ | ✅ (cloud session) | ✅ (delegate to cloud) | `/delegate`, `gh agent-task create` |
| Watch session logs | ✅ Agents tab | ✅ native logs | ✅ | ✅ Agents view | `gh agent-task view --follow` |
| Steer a running cloud session | ✅ prompt box | ✅ follow-up | ✅ | ✅ | `copilot --resume` / `/resume` |
| Answer questions asynchronously (`@copilot P42 Q1: B …`) | ✅ | ✅ | ✅ | ✅ | `gh pr comment` |
| Answer questions live (one reply across groups) | — | via CLI remote control | ✅ local session | ✅ agent mode | ✅ |
| Review, request changes, merge (**Merge when ready** adds it to the merge queue) | ✅ | ✅ | ✅ (via GitHub) | ✅ | `gh pr merge` |
| Get notified when you're needed (a 🔔 comment @mentions you once per waiting round; see [Notifications](setup.md#notifications)) | ✅ | ✅ push notifications | ✅ | — | — |

## Two kinds of cloud sessions

Copilot runs agent sessions in two kinds of GitHub-hosted environments:

| | Cloud sandbox | Actions-based |
| --- | --- | --- |
| Started by | The Copilot tab (web or Mobile), the Copilot app, `/delegate` and `--cloud` in the CLI | Assigning an issue to Copilot, including by the intake workflows |
| Continue on another device | Yes: web, Mobile, the Copilot app, `/resume` in the CLI | Follow logs anywhere; steer from the web or with `@copilot` PR comments |
| Environment | No setup file; needs only bash, git, and python3 | `.github/workflows/copilot-setup-steps.yml` (installs the Specify CLI) |
| Time limit | Session-based | 59 minutes per session, setup steps included (`timeout-minutes` in the setup file); comment `@copilot continue` to resume |

Both kinds can run the full SDD pipeline, and neither can pause mid-session to
wait for your answer. That's why questions go to `questions.md` and the pull
request, and you answer with a comment whenever it suits you.

## Recipes

### Capture an idea on your phone

1. GitHub Mobile → repository → **Issues** → **New** → **Feature request (SDD)**.
2. Fill in the problem, users, and acceptance criteria, then add the
   `sdd:ready` label.
3. The intake workflow assigns Copilot. Within minutes, you get a
   notification for the draft pull request.

### Answer questions while away from your desk

1. Open the pull request from the 🔔 mention notification (the agent's
   questions, an approval, or an escalated review thread mentions you and the
   maintainers once per round), or from your saved filter
   `is:open label:sdd:needs-input`.
2. Read the **SDD status** block. It lists each question with the recommended
   option. The full context is in `specs/<feature>/questions.md`.
3. For clarify or analyze decisions, copy the presentation ID from the list
   and comment `@copilot P42 Q1: B, Q2: yes, Q3: 30 days`. A 👀 reaction
   confirms that the agent started. Approval uses `@copilot approve` instead.
4. For an escalated review thread, reply in that thread instead, from the
   **Files changed** tab or the conversation: `triage: apply`,
   `triage: reject <reason>`, or `triage: <instructions>`, or ask
   `triage: explain <question>` first. Review triage carries out a decision
   and resolves the thread. An explanation leaves it open with
   `sdd:needs-input`; reply with a decision afterward
   ([answer formats](process.md#automated-review-triage)).

### Answer clarify questions live from your phone

Some people prefer a live interview over batched questions:

1. On a laptop or in a Codespace, start `copilot` in the repository and run
   `/remote on`. Enable incoming connections in `/environments` first, and
   use `/keep-alive` so the machine stays awake.
2. Run `/speckit-agentic-start 42`. The CLI session is live, so the agent
   shows all ready, blocked and settled choices together and waits for one
   reply naming the presentation ID and any ready question IDs.
3. Open the session on GitHub Mobile (or scan the QR code) and answer the
   ready questions in one reply.

### Continue at your desk

```bash
gh pr checkout 50            # or: git switch 042-photo-albums
copilot                      # or VS Code agent mode, or the Copilot app
> /speckit-agentic-status    # where are we, and what is waiting?
> /speckit-agentic-start 42  # continue live from the current gate
```

When you push, the pull request status block and the labels update, so
everyone else, including you on your phone, sees the new state.

### Merge from your phone with one tap

1. Open the pull request in GitHub Mobile once the reviews are done and every
   thread is resolved.
2. Tap **Merge when ready** (or **Enable auto-merge**). You can do this before
   the checks finish: GitHub waits for them, adds the pull request to the
   merge queue, and squash-merges it after the queue's checks pass. You get a
   notification when it merges or if a check fails in the queue.
3. Changed your mind? Tap **Disable auto-merge**, or **Remove from queue** on
   the web.

Merging stays your decision: agents never merge, enable auto-merge, or
enqueue a pull request unless your standing instruction covers it. To let
Copilot fix failed checks or merge conflicts while the pull request waits, turn on **Watch and fix** (Agent Merge) in the
merge box on the web ([details](process.md#9-merge)).

### Hand off from a local session to the cloud

In the Copilot CLI, run `/delegate continue the SDD pipeline for #42`, or
start the prompt with `&`. The CLI commits your work to a branch, opens a
draft pull request, and a cloud session continues from the ledger.

### See everything that needs you

- Issue filter: `is:open label:sdd:needs-input` (save it in GitHub Mobile).
- Agents tab or the Mobile **Copilot** tab: all running and finished sessions.
- Optional **SDD daily dashboard** workflow: one issue that lists waiting,
  in-progress, and stalled features. Turn it on with the repository variable
  `SDD_DASHBOARD=on`, or run it from the **Actions** tab.
