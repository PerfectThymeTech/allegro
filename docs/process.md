# The development cycle

This guide describes how a feature moves from an idea to merged code in this
repository. Agents do the specification, planning, implementation, and
reviews. People make every decision: they answer the questions, approve the
plan, and merge. You can do every human step from a laptop, the web, or
GitHub Mobile.

- [Overview diagram](diagrams/overview.md)
- [Clarify and analyze loops](diagrams/human-loops.md)
- [Review and merge](diagrams/review-and-merge.md)
- [Parallel features](diagrams/parallel-work.md)
- [Any-device access](diagrams/any-device.md) and the [device guide](devices.md)
- [Agentic workflows: one run](diagrams/agentic-workflows.md)
- [Idea assessment](assessment.md), an optional step before stage 1
  ([diagram](diagrams/idea-assessment.md))

## Roles

| Role | Who or what | Responsibilities |
| --- | --- | --- |
| Requester | Any collaborator | Opens the issue and answers questions about intent |
| Maintainer | A person with write access | Triages, answers or delegates questions, approves implementation, merges |
| SDD developer | The `sdd-developer` custom agent: a Copilot cloud agent session, or Copilot in VS Code, the CLI, or the Copilot app | Writes the spec, plan, tasks, and code; asks the questions; keeps the PR status current |
| Spec-conformance reviewer | The `SDD spec-conformance review` agentic workflow (`.github/workflows/sdd-spec-review.md`), which imports `.github/agents/spec-reviewer.agent.md` | Independent, read-only review of the PR against its spec |
| Code reviewer | Copilot code review | Bugs, security, and code quality |
| Review triager | The `SDD review triage` agentic workflow (`.github/workflows/sdd-review-triage.md`), which imports `.github/agents/review-triager.agent.md` | Applies, rejects, or escalates each review thread; never submits reviews |
| Idea assessor | The `idea-assessor` custom agent, started by the `Assess intake` agentic workflow | Assesses an idea with Spec Kit's `assess` extension and asks for the human verdict; never writes code |
| Gatekeeper | The `SDD gates`, `CI`, and `Assessment outcome` GitHub Actions workflows | Deterministic checks of the gate ledger, review threads, and the build; applies accepted assessment verdicts after merge |

## The pipeline at a glance

| # | Stage | Who acts | Output | Gate to leave the stage |
| --- | --- | --- | --- | --- |
| 0 | Assess (optional) | Requester, `idea-assessor`, human verdict | `.specify/assessments/<NNN>-<slug>/`; on `go`, a feature issue | A human accepts `go`, `kill`, or parks the idea ([guide](assessment.md)) |
| 1 | Capture | Requester | Issue (Feature request form) | Maintainer adds `sdd:ready` |
| 2 | Specify | Agent | `specs/<NNN>-<slug>/spec.md`, draft PR, `gates.md` | Spec written |
| 3 | Clarify loop | Human ↔ agent | Answers recorded in `spec.md` | A fresh scan finds **no** questions (`clarify: passed`) |
| 4 | Plan and tasks | Agent | `plan.md`, `research.md`, `data-model.md`, `contracts/`, `tasks.md` | Both written |
| 5 | Analyze loop | Human ↔ agent | Fixes applied in the spec, plan, or tasks | A fresh pass finds **no** findings, and a human approves (`analyze: passed`, `approval: approved`) |
| 6 | Implement and converge | Agent | Code and tests; every task checked | `/speckit-converge` reports `Converged`; tests pass |
| 7 | Review and triage | Separate agents, triage, CI; human for escalations | PR reviews, triage decisions, checks | Every review thread resolved (applied, rejected, or decided by a human); checks green |
| 8 | Merge | Maintainer | Squash merge closes the issue | — |

`NNN` is the issue number, zero-padded to three digits. Issue #42 becomes
`specs/042-<slug>/`.

Whenever a stage waits on a person (clarify or analyze questions, the
approval, an escalated review thread, an intake's request for more
information, or a pull request ready for review), a 🔔 comment @mentions the
requester and the maintainers once per round, so you hear about it on any
device ([Notifications](setup.md#notifications)).

## 0. Assess an idea first (optional)

When it isn't yet clear that an idea is worth building, open an issue with
the **Idea assessment** form instead and add `assess:ready`. The
`idea-assessor` agent runs Spec Kit's `assess` pipeline (intake, research,
define, shape, decide), asks you its blocking questions on a pull request,
and proposes a verdict: `go`, `needs-clarification`, or `kill`. You accept or
override it with one comment, and merge. On a `go`, the **Assessment
outcome** workflow opens a feature request pre-filled from the assessment's
handoff, ready for your triage; on a `kill`, it closes the idea with the
reason on record. `/speckit-specify` reads the linked assessment when it
writes the spec. See [Idea assessment](assessment.md) for the full flow.

## 1. Capture the request

Open an issue with **Feature request (SDD)**. It works in the browser and in
GitHub Mobile. Describe the problem, the users, and testable acceptance
criteria. Add technical direction only if you have a preference: the plan
decides how to build it. The form adds the `sdd:feature` and `sdd:triage`
labels.

Bugs use the **Bug report** form and follow the same pipeline at a smaller
scale. The bug gets its own feature directory; its spec states the expected
behavior and names any requirement it restores (for example,
`Restores FR-003 of specs/042-photo-albums`), and its first task is a failing
test that reproduces the bug. The loops are short for a well-described bug.
Changes that don't alter the behavior of what the repository builds
(documentation, CI, dependency bumps, and the harness: agents, agentic
workflows, and scripts under `.github/` and `tooling/`) can skip SDD: open a
pull request with the `sdd:exempt` label and a reason.

## 2. Start the agent

Choose one way to start:

| Start from | How |
| --- | --- |
| Any device, hands-off | Add the `sdd:ready` label. The **SDD intake** agentic workflow checks that a collaborator wrote the issue and that it's complete, then locks the conversation to collaborators. If information is missing, it comments with questions and adds `sdd:needs-info`. Otherwise, it assigns Copilot with the `sdd-developer` agent. |
| Web or GitHub Mobile | Assign the issue to **Copilot** and pick the `sdd-developer` custom agent in the dialog. |
| VS Code, the Copilot CLI, or the Copilot app | In a checkout, run `/speckit-agentic-start 42`. |
| Terminal | `gh agent-task create "Run /speckit-agentic-start #42" --custom-agent sdd-developer` (preview) |

The agent runs `/speckit-agentic-start`. That command reads the gate ledger
and continues from wherever the feature stands, so the same command works for
a new feature and for resuming one.

## 3. Specify

`/speckit-specify` creates `specs/<NNN>-<slug>/spec.md` from the issue,
records `**Issue**: #NNN`, creates the gate ledger `gates.md`, and opens a
draft pull request titled `[#NNN] <title>` that closes the issue. Locally, the
branch is `<NNN>-<slug>`. Cloud agent sessions keep their own `copilot/*`
branch. The `git` extension commits after each phase, so progress is always
pushed.

## 4. Clarify loop (human)

The agent scans the spec across Spec Kit's ambiguity taxonomy (scope, data,
UX, non-functional, integration, edge cases, constraints, terminology, and
done criteria) and asks up to five questions per round. Each question comes
with a recommended answer. The loop repeats with a fresh scan after every
round, and ends only when a scan finds nothing left to ask.

**How you answer depends on where the agent runs:**

- **Live session** (VS Code, the CLI, or the Copilot app): the agent asks one
  question at a time. Reply in chat.
- **Cloud agent** (issue assignment, `@copilot`, or an intake workflow): cloud
  sessions can't pause for input. The agent writes the round's questions to
  `specs/<feature>/questions.md`, lists each question and any recommended
  answer in the pull request's status block, sets `awaiting: human`, and
  stops. The PR and issue get the
  `sdd:needs-input` label. Answer with **one** pull request comment:

  ```text
  @copilot Q1: B, Q2: yes, Q3: 15 minutes
  ```

  The comment starts a new agent session on the same branch. That session
  integrates the answers and runs the next round.

| Reply | Meaning |
| --- | --- |
| `Q1: B` | Choose option B |
| `Q2: yes` (or `recommended`) | Accept the agent's recommendation |
| `Q3: 15 minutes` | A short custom answer (five words or fewer) |
| `defer Q4: <reason>` | Defer a low-impact question. Scope, security, data, and acceptance questions can't be deferred. |

## 5. Plan and tasks

When clarify passes, the agent runs `/speckit-plan` using the issue's
*Technical direction*, the constitution, and the conventions already in the
code. Then it runs `/speckit-tasks`. If the plan or tasks change after you
approved them, the ledger resets the analyze gate and the approval, so you
always approve what actually gets built. `SDD gates` enforces this: while the
ledger says `approved`, it fails when `spec.md` or `plan.md` changed (or was
added or deleted), or a task was removed or reworded (including the indented
lines under it), since the commit that recorded your approval. It
compares against the history of `gates.md`; adding or removing quotes around
`approved` does not change which commit recorded the approval. Ticking tasks
off and adding new tasks (which converge does) don't count. The agent then
reopens analyze, approval, implement, and converge, asks you to approve
again, and implements and converges the changed design.

For large features, `/speckit-github-taskstoissues` turns independent task
groups into sub-issues. Each sub-issue can go to a different person or agent.

## 6. Analyze loop and approval (human)

`/speckit-analyze` checks the spec, plan, and tasks for consistency, coverage
gaps, ambiguity, and constitution conflicts. In this repository it's
interactive: **each finding becomes a question** with a recommended fix:

```text
Question: How should we resolve FR-007 having no implementing task? (C1, HIGH)
Recommended: Option A: add task T019 to implement the export endpoint in phase 3.
| A | Add task T019 ... | B | Drop FR-007 from scope ... | Short | Your own resolution |
```

Your answer is applied where the problem originates: the spec, plan, or
tasks. Then analysis runs again, until a pass reports no findings. CRITICAL
and HIGH findings must be fixed. You can accept a MEDIUM or LOW finding as a
known risk with `accept Q3: <reason>`; the agent records it in `gates.md`.

The loop ends with an explicit approval question. Answer
`@copilot approve` (or `Q1: A`) to start implementation, or describe the
changes you want.

## 7. Implement and converge

`/speckit-implement` works through `tasks.md` phase by phase, writing tests
first where the constitution requires them, and commits after each phase.
Then `/speckit-converge` compares the code with the spec, plan, and tasks. Any
gap becomes a new task, the agent implements it, and converge runs again,
until the result is `Converged`. After five passes without converging, the
agent stops and asks you how to proceed.

When every gate passes, `/speckit-agentic-pr` refreshes the status block.
(`SDD gates` also refreshes the block from the ledger when the checked-out
commit still matches the PR head, and links to artifacts at that commit.)
Locally, it marks the pull request ready for review. In a cloud session,
`SDD gates` mentions you to select **Ready for review** only if the evaluated
commit is still the draft's current head. That's one tap in GitHub Mobile.

## 8. Review by separate agents, then automated triage

Moving the pull request out of draft starts the reviews:

1. **Spec-conformance review.** The agentic workflow reads the feature directory
   and the constitution. It posts one review with a requirement → code → test
   table, and labels the PR `sdd:spec-conformant` or
   `sdd:spec-changes-requested`. It also requests Copilot code review.
2. **Copilot code review.** It reviews code quality, bugs, and security using
   `REVIEW.md` and the repository instructions. When rulesets are available,
   the ruleset requests it automatically on every push.
3. **Checks.** On a pull request that isn't a draft, `SDD gates` requires
   every gate passed, every task checked, no open questions, every review
   thread resolved, and no triage in progress. `CI` runs the harness tests
   and your project's build and tests.

### Automated review triage

Every submitted review starts the **SDD review triage** agentic workflow.
This covers people and the spec-conformance review (which starts triage
itself when it finishes, because reviews posted with `GITHUB_TOKEN` don't
trigger workflows). Copilot code review is the exception: GitHub holds the
runs that Copilot's review events trigger for approval (they show as
*action_required* with no jobs, and can't be approved), so the **SDD triage
sweep** starts triage for it. The sweep is a plain workflow with no AI. When
a Copilot review is requested, it waits up to 10 minutes for the review and
starts triage as soon as it lands. It also runs when a person comments on a
pull request, and when a non-Actions check or `CI` or `SDD gates` completes on
the head commit, which covers pushes, `ready_for_review`, and reopening. The
sweep still runs every 15 minutes and can be started manually. It dispatches triage for each
eligible open pull request with an unresolved Copilot thread that triage
hasn't handled yet, acting for whoever requested the Copilot review (or the
author or an assignee with write access).
Add `sdd:re-triage` to start triage right away. A deterministic pre-check runs first
and starts the agent only when an unresolved thread has no triage reply yet,
or a person with write access answered `triage: ...` since the last one. Triage takes each unresolved thread and decides, using the
rubric in [`.github/agents/review-triager.agent.md`](../.github/agents/review-triager.agent.md):

| Decision | When | What happens |
| --- | --- | --- |
| ✅ **Apply** | The comment names a concrete defect, and the fix stays inside the approved spec, plan, and constitution | Triage commits the fix to the PR branch, replies with the commit, and resolves the thread |
| ❎ **Reject** | Agent reviewers only. The comment is outdated, misreads the code, contradicts the references, or is a style preference | Triage replies with evidence (file and line) and resolves the thread |
| 🙋 **Escalate** | Accepting would change requirements, scope, plan decisions, the constitution, or security posture; the comment is ambiguous; or a person wrote it and triage disagrees | The thread stays open with options and a recommendation; the PR gets `sdd:needs-input` |

The references are the constitution plus the feature's spec, plan, and
tasks. For `sdd:exempt` PRs, they are `docs/process.md`, the repository
instructions, and `REVIEW.md`. Each round ends with one summary comment that
lists every decision. In feature PRs, the round is also counted in `gates.md`
(`review_rounds`). After fixing spec-conformance findings, triage adds
`sdd:re-review` so that review runs again.

**Features that change the harness.** A feature PR doesn't touch shared
assets (the constitution, `.specify/`, `tooling/`, `.github/`) as a side
effect. When the feature's approved `plan.md` or `tasks.md` names a shared
file, though, changing it is the feature, and triage applies fixes there like
anywhere else. Two limits remain:

- Triage's token can't push `.github/workflows/` files, so it escalates those
  fixes with the patch. On Copilot's pull request, reply in the thread
  `@copilot apply the suggestion in this thread`, and `triage: apply` once
  Copilot's commit lands.
- Generated copies (`.specify/`, `.github/skills/speckit-*`) change only
  through their sources in `tooling/speckit/`.

**Answering an escalation.** Reply in the thread with one of these:

```text
triage: apply
triage: reject <reason>
triage: <instructions>
triage: explain <question>
```

Triage carries out your decision and resolves the thread. You can also
resolve the thread yourself.

`triage: explain <question>` isn't a decision: it asks for more detail first.
Triage answers in the same thread (`💬 Explained:`): what each option means
and what happens with it, manual steps for you, extra review or Copilot
rounds, cost, and risk, with evidence (code and lines, docs, measurements).
It changes no files and doesn't resolve the thread, which stays escalated
with `sdd:needs-input` until you reply with a decision. An explanation isn't
a round, so it also works after the round limit. Each explain reply gets one
answer. Only replies from people with write permission
count. Triage doesn't read or act on review comments from people outside the
repository (anyone who isn't an owner, member, or collaborator): it escalates
a thread such a person started, so a maintainer can reject it or restate the
change in their own words with `triage: <instructions>`.

**After each round.** Triage commits its fixes, and the workflow pushes them
to the PR branch. Pushes with `GITHUB_TOKEN` don't start workflows, so the
workflow's last job dispatches `SDD gates` and `CI` on the PR's head branch,
and starts the spec-conformance review again when triage added
`sdd:re-review`. In public repositories the push does start the pull
request's checks, but GitHub holds them for approval (`github-actions[bot]`
counts as an outside contributor), and the merge box counts only those runs.
The last job approves them when the head is the commit that round pushed; if GitHub
refuses, it comments, and you select **Approve workflows to run** in the
merge box. When the round pushed nothing (it only replied and resolved
threads), the last job reruns the pull request's own `SDD gates` runs on the
head that failed or were cancelled, because the merge box ignores dispatched
runs. It first waits for any of those runs that are still active, and
reruns each one at most once. Without that, a pull request whose last thread a round resolved would
stay blocked. When no person can be named for the round (gh-aw needs a
person with write access to act for), the workflow can't start the next
review for you; it comments and asks you to add `sdd:re-review`. Rounds that
the triage sweep starts act for the person who requested the Copilot review,
so they can. The same applies to starting triage after
a spec-conformance review that nobody started by hand: add `sdd:re-triage`.

**Loop guards.** Triage never submits reviews. While a round runs, the
workflow holds the `sdd:review-triage` label as a lock and reruns `SDD gates`
before the agent starts, so the gate fails for the whole round. It removes the
label afterward, even when the round fails. Rounds for the same PR queue instead of overlapping. Replies, labels,
and reviews made with `GITHUB_TOKEN` don't trigger workflows, so triage's own
output never starts another round, and the pre-check skips the agent when
nothing needs action. It stops changing code after 3 rounds per PR and
escalates whatever is still open, but it still carries out your decisions
that need no code change (`triage: reject`, or `triage: apply` for a fix
that already landed) and answers `triage: explain` questions. Add
`sdd:re-triage` to run another round by hand.

You can still fix findings yourself (comment `@copilot ...` or use **Fix with
Copilot**). Triage only acts on threads that are still unresolved.

## 9. Merge

Merging is a human decision. When every review thread is resolved and the
checks are green, a maintainer selects **Merge when ready**. Agents never
merge, enable auto-merge, or add a pull request to the merge queue.

- **Merge queue.** The default branch requires a merge queue. *Merge when
  ready* adds the pull request to the queue, which runs `SDD gates`,
  `Harness checks`, `Dependency review`, and `Project checks` again on the queue's commit: the
  latest default branch plus this pull request and any ahead of it. If they
  pass, the queue squash-merges it. This keeps parallel features from
  breaking each other: two pull requests that pass alone but fail together
  never both land. A failing entry leaves the queue, and the pull request
  stays open.
- **One tap, even before the checks finish.** If the pull request isn't ready
  yet, *Merge when ready* turns on auto-merge, and GitHub adds it to the queue
  once the requirements are met. On GitHub Mobile, open the pull request and
  tap **Merge when ready**, or **Enable auto-merge**. Select **Disable
  auto-merge** or **Remove from queue** to take it back.
- **Squash commit.** The squash commit uses the PR title (`[#42] ...`), and
  `Closes #42` closes the issue.
- **Agent Merge (optional, per person).** Copilot can keep a pull request
  ready to merge: it fixes failed GitHub Actions workflows and resolves merge
  conflicts, which is useful when parallel features touch the same files.
  - Turn it on in the pull request's merge box with **Watch and fix**, or for
    every pull request you create under your profile's Settings → Copilot →
    Cloud → *Enable Agent Merge automatically for pull requests I create*.
    Copilot cloud agent's feature pull requests list you as their author.
  - To manage Agent Merge for an individual pull request programmatically,
    see GitHub's [Agent Merge REST API](https://docs.github.com/en/rest/pulls/agent-merge?apiVersion=2026-03-10).
  - Its AI credits are billed to whoever turns it on.
  - It doesn't support stacked pull requests or pull requests from forks.
  - It runs on GitHub Actions with `copilot-setup-steps.yml`, and it needs the
    repository's *Enable automations* Copilot policy. If **Watch and fix**
    doesn't appear, that policy isn't available for the repository; GitHub
    doesn't offer Automations in public repositories.
  - Its commits go through `SDD gates`, the reviews, and triage like any
    other push, and you still decide when to merge.

The feature directory stays in `specs/` as the permanent record of what was
built and why (Spec Kit's *flow-forward* persistence model). Later changes get
a new issue and a new feature directory.

## Labels

| Label | Meaning |
| --- | --- |
| `sdd:feature`, `bug` | Request type (set by the issue forms) |
| `sdd:triage` → `sdd:ready` | New request → triaged; `sdd:ready` starts the SDD intake workflow |
| `sdd:needs-info` | The intake workflow found missing information in the issue |
| `sdd:specify` … `sdd:review` | Current phase. `SDD gates` mirrors it from `gates.md` onto the PR and the issue. |
| `sdd:needs-input` | **Waiting on you**: open SDD questions, or review threads that triage escalated. Save the filter `is:open label:sdd:needs-input` in GitHub Mobile. |
| `sdd:re-review` | Ask the spec-conformance reviewer to review again |
| `sdd:review-triage` | Review triage round in progress (lock). `SDD gates` blocks merging while it's present. |
| `sdd:re-triage` | Ask the review triage to run another round |
| `sdd:spec-conformant`, `sdd:spec-changes-requested` | Spec-conformance verdict |
| `sdd:exempt` | The PR doesn't change product behavior (documentation, CI, dependencies, or the harness in `.github/` and `tooling/`), so no spec is required |
| `constitution` | The PR amends the constitution |
| `assess:*` | Idea assessment: `assess:idea`, triage, phase, and outcome labels ([list](assessment.md#labels)). Assessments use `sdd:needs-input` too. |

## The gate ledger

`specs/<feature>/gates.md` is the single source of truth for progress. Its
front matter records each gate. A human answer moves a gate forward; agents
update the ledger with `gates.py` and never on the human's behalf.

| Key | Values | Set by |
| --- | --- | --- |
| `awaiting` | `human`, `agent`, `none` | Every command; `human` means open questions |
| `clarify` | `pending`, `in-progress`, `passed` | The clarify loop, after a clean scan |
| `plan`, `tasks` | `pending`, `done` | Plan and tasks (reset when they change after approval) |
| `analyze` | `pending`, `in-progress`, `passed` | The analyze loop, after a clean pass |
| `approval`, `approved_by` | `pending`, `approved`; the approver's login | The human's approval answer. `SDD gates` fails when `spec.md`, `plan.md`, or an existing task changed after the commit that set `approved` |
| `implement`, `converge` | `pending` … `done`; `converged` | Implement and the converge loop |
| `clarify_rounds`, `analyze_passes`, `converge_passes`, `accepted_risks` | counts | The loops |
| `review_rounds` | count | The review triage, once per round |

The body records accepted risks and a dated history. To see a feature's status
anywhere, run `/speckit-agentic-status`, or read the status block in the PR.
Idea assessments have their own ledger with `kind: assess`
([keys](assessment.md#the-assessment-ledger)), managed by the same script.

## Commands

| Skill | Use |
| --- | --- |
| `/speckit-agentic-start <issue>` | Start or resume a feature and advance to the next human gate |
| `/speckit-agentic-assess <issue>` | Start or resume an idea assessment and advance to the next human gate |
| `/speckit-agentic-status [issue]` | Show the phase, gates, open questions, and next step of a feature or an assessment (read-only) |
| `/speckit-agentic-pr` | Open or refresh the PR status block; mark the PR ready when all gates pass |
| `/speckit-specify`, `/speckit-clarify`, `/speckit-plan`, `/speckit-tasks`, `/speckit-analyze`, `/speckit-implement`, `/speckit-converge` | The individual SDD stages (customized by the `agentic-sdd` preset) |
| `/speckit-checklist` | Optional requirement-quality checklists that a human signs off |
| `/speckit-github-taskstoissues` | Split a large feature's tasks into sub-issues |
| `/speckit-constitution` | Amend the constitution (in its own PR with the `constitution` label) |
| `/speckit-assess-intake`, `/speckit-assess-research`, `/speckit-assess-define`, `/speckit-assess-shape`, `/speckit-assess-decide` | The individual assessment stages from Spec Kit's `assess` extension; `/speckit-agentic-assess` runs them for you |

## Working in parallel

Many people and agents can build features at the same time because:

- Feature numbers are issue numbers, so two features never share a number.
- Each feature has its own directory, branch, and pull request. `SDD gates`
  fails a pull request that touches two feature directories, or that changes
  behavior under a feature directory belonging to an issue the PR doesn't
  close.
- The current-feature pointer (`.specify/feature.json`) is local and
  gitignored. Each session rebuilds it from the issue number, the branch name,
  or the branch diff.
- Shared assets (the constitution, `.specify/`, `tooling/`, and `.github/`)
  change only in dedicated pull requests. The one exception is an idea
  assessment's own directory, `.specify/assessments/<NNN>-<slug>/`, which its
  assessment pull request owns.
- Each requester answers their own feature's questions on that feature's pull
  request, so people don't block each other.

When two pull requests conflict in shared code, merge the first. The second
then conflicts with `main`, and GitHub runs no pull request checks on it (CI,
SDD gates) until that's resolved:

- The `sdd-developer` agent merges the latest `main` into its branch when it
  resumes and before it ends a session, so answering its next question also
  clears the conflict.
- **SDD conflicts** mentions the requester and the maintainers once per head
  commit on pull requests that aren't drafts ([notifications](setup.md#notifications)). For Copilot's pull
  request, comment `@copilot merge main into this branch and resolve the
  conflicts`; for your own, merge `main` or select **Resolve conflicts**.

## Public repositories

The same process works in a public repository, with guards against text from
strangers steering an agent ([details](setup.md#public-repositories)):

- The intakes start only on issues **written** by an owner, member, or
  collaborator, and only when every comment on the issue comes from one too
  (or from the repository's automation). Checking who added `sdd:ready` isn't enough, because the agent
  follows the issue's text. For anyone else's issue, the intake removes the
  label and asks a maintainer to re-file it: open a new issue in your own
  words and link the original. GitHub Discussions works well as the public
  channel for ideas.
- When an intake accepts an issue, it locks the conversation to
  collaborators while agents work on it.
- The agentic workflows only see content from owners, members, and
  collaborators (gh-aw's automatic `min-integrity: approved`). Copilot cloud
  agent sessions don't have that filter, so keep stranger input out of their
  issues and pull requests.
- If spam arrives anyway, use temporary interaction limits (Settings →
  Moderation options).

## Changing shared things

| Change | How |
| --- | --- |
| Project principles | Run `/speckit-constitution` in a PR with the `constitution` label; bump the version |
| SDD behavior (loops, questions, ledger) | Edit `tooling/speckit/presets/agentic-sdd/` or `tooling/speckit/extensions/agentic/`, push a branch, and let **Spec Kit sync** regenerate `.specify/` and `.github/skills/` |
| Spec Kit version | Edit `tooling/speckit/VERSION`, or run **Spec Kit sync** from the Actions tab with a version; it opens a PR |
| Agentic workflows (intake, reviews, triage, dashboard) | Edit `.github/workflows/<name>.md`, run `gh aw compile`, and commit the `.lock.yml` ([setup](setup.md#upgrade-gh-aw)). The triage sweep (`sdd-triage-sweep.yml`) is a plain workflow; its logic is in `tooling/ci/triage_sweep.py` |
| Labels, merge settings, ruleset | Edit `tooling/repo/`, then run `tooling/repo/setup-repo.sh` |

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Copilot didn't react to my comment | Start the comment with `@copilot`. Only people with write access can trigger the agent. Look for the 👀 reaction. |
| Checks don't run on Copilot's PR | Approve the workflow run in the PR, or turn off *Require approval for workflow runs* (see [setup](setup.md#manual-steps)). |
| Runs from a Copilot code review show *action_required* | Expected: GitHub holds runs that Copilot's reviews trigger, even with that setting off. The *SDD triage sweep* starts triage as soon as the requested review lands (it waits up to 10 minutes), or within minutes of the next pull request activity, or by schedule (best effort); add `sdd:re-triage` to start it now. |
| Triage escalates every fix with "automatic push unavailable" on a test PR | gh-aw's push tool refuses branches and pull requests that look like probes or experiments. Name test branches and titles like real work. |
| "No active feature found" | Run `/speckit-agentic-start <issue>`, or set `SPECIFY_FEATURE_DIRECTORY=specs/<feature>`. |
| The session ended mid-task (Actions sessions stop at 59 minutes) | Comment `@copilot continue`. The ledger and commits make resuming safe. |
| The ledger looks wrong | Ask the agent to fix it with the human answers as evidence, or edit `gates.md` in the PR. The reviewers check it against the recorded answers. |
| Spec-conformance review didn't run | It runs when a PR leaves draft. Add `sdd:re-review` to run it again, and check the *SDD spec-conformance review* run in the **Actions** tab. |
| `SDD gates` says review threads are unresolved | Answer the escalated threads (`triage: apply` or `triage: reject <reason>`), or ask `triage: explain <question>` first. For threads that triage hasn't handled, add `sdd:re-triage`. |
| Triage answered my `triage: explain` and nothing else happened | Expected: an explanation isn't a decision, so the thread stays escalated. Reply in the thread with `triage: apply`, `triage: reject <reason>`, or `triage: <instructions>`. |
| Triage says it couldn't finish a round | Some or all of its push and replies were rejected, usually because someone (often Copilot) pushed to the branch during the round. Threads it couldn't answer still need action. Add `sdd:re-triage` to run it again. |
| `sdd:review-triage` is stuck on the PR | A triage run was cancelled before its last job. Check the *SDD review triage* run in the **Actions** tab, remove the label, and add `sdd:re-triage`. |
| The merge box stays blocked by a failed or cancelled `SDD gates` check, though a later one passed | The merge box counts only the runs from the pull request's own events (a push, review, label, or edit), not dispatched ones, and an older run failed (threads were still open) or a newer event cancelled it. Triage's last job reruns these after each round. Otherwise open the check from the merge box and select **Re-run jobs**. Rerun one at a time: two reruns cancel each other. |
| The merge box says *Changes requested* by `github-actions`, though every finding is resolved | A spec-conformance review from before it switched to **Comment** reviews still counts: later comment reviews never clear a change request, and *Dismiss stale pull request approvals* only dismisses approvals. Once its findings are resolved, a maintainer dismisses that review (**Dismiss review** on it in the **Conversation** tab). |
| An agentic workflow failed with `Repository secret(s) not set up` | The secret is missing or still holds its placeholder. Store a real token in it, as a repository secret or an organization secret shared with the repository; on GitHub Free, private repositories can't read organization secrets ([setup](setup.md#secrets-for-the-agentic-workflows)). Then add the label again or rerun the workflow. |
| An agentic workflow was skipped | `AGENTIC_WORKFLOWS` isn't `on` ([turn them on](setup.md#turn-on-the-agentic-workflows)), the person who added the label lacks write access, or, for an intake, the issue's author or a commenter isn't a collaborator (the issue has an `sdd-author-gate` comment). |
| Triage disagrees with you | Reply in the thread with your decision (`triage: ...`). A person's decision is final, and triage never rejects a person's comment on its own. |
