# The development cycle

This guide follows one feature from an issue to merged code. Agents write the
specification, the plan, and the code, and review them. People answer the
questions, approve the plan, and merge, from a laptop, the web, or
[GitHub Mobile](devices.md).

The stages below are all you need for a normal feature. The
[reference](#reference) after them has the details, and
[troubleshooting](#troubleshooting) lists what can go wrong. To see it as a
picture, open the [overview](diagrams/overview.md),
[clarify and analyze loops](diagrams/human-loops.md), or
[review and merge](diagrams/review-and-merge.md) diagram.

| Stage | You | Agents and automation |
| --- | --- | --- |
| [0. Assess](#0-assess-an-idea-first-optional) (optional) | Accept `go` or `kill` | Research the idea |
| [1. Capture](#1-capture-the-request) | Open an issue | — |
| [2. Start](#2-start-the-agent) | Add `sdd:ready` | Check the issue and handle assignment |
| [3. Specify](#3-specify) | — | Write the spec, open a draft pull request |
| [4. Clarify](#4-clarify-loop-human) | **Answer questions** | Ask until nothing is open |
| [5. Plan and tasks](#5-plan-and-tasks) | — | Write the plan and the task list |
| [6. Analyze](#6-analyze-loop-and-approval-human) | **Decide findings, approve** | Check that spec, plan, and tasks agree |
| [7. Implement](#7-implement-and-converge) | Continue after a pause | Write tests and code, compare them with the spec |
| [8. Review](#8-review-by-separate-agents-then-automated-triage) | Mark ready, **decide escalations** | Review, fix or reject findings |
| [9. Merge](#9-merge) | **Merge when ready** | Test again in the merge queue |

Whenever something waits on you, the pull request's 🔔 comment mentions you
([notifications](setup.md#notifications)) and the issue and pull request get
the label `sdd:needs-input`.

## 0. Assess an idea first (optional)

If you aren't sure that an idea is worth building, open an **Idea assessment**
issue instead and add `assess:ready`. An agent researches the idea, asks you
its questions, and proposes a verdict. If you accept `go`, merging the
assessment opens the feature issue for you. See
[Idea assessment](assessment.md).

## 1. Capture the request

Open an issue with the **Feature request (SDD)** form. Describe the problem,
the users, and acceptance criteria that can be tested. Add technical direction
only if you have a preference.

- **Bugs** use the **Bug report** form and the same stages at a smaller scale.
  Their spec names the behavior to restore, and their first task is a failing
  test that reproduces the bug.
- **Changes that don't alter what the repository builds**, such as
  documentation, CI, dependencies, and the harness in `.github/` and
  `tooling/`, skip all this: open a pull request with the `sdd:exempt` label
  and a reason.

## 2. Start the agent

| From | How |
| --- | --- |
| Any device | Add `sdd:ready`. If something is missing, **SDD intake** asks and adds `sdd:needs-info`. Otherwise, it assigns Copilot or, in [manual mode](setup.md#intake-assignment), asks a maintainer to assign Copilot from the issue |
| Web, to choose the model and effort | **Assign** → **Copilot**, with the `sdd-developer` agent, **Claude Opus 5.6**, and effort **High**. `sdd:ready` [can't set the effort](setup.md#intake-assignment) |
| VS Code, the Copilot CLI, or the Copilot app | Run `/speckit-agentic-start 42` in a checkout |

To start an issue over, close Copilot's pull request and add `sdd:ready` again.
While that pull request is open, the intake only links it and removes the label.

The same command resumes a feature: it reads the feature's
[ledger](#the-gate-ledger) and continues at the first open stage.

## 3. Specify

The agent writes `specs/<NNN>-<slug>/spec.md`, where `NNN` is the issue number
with three digits, and opens a draft pull request that closes the issue. Its
title looks like `feat(photo-albums): Share an album`.

The status block in the description shows where the feature stands: the
**Stage**, the **Tasks** done, what comes **Next** and who does it, and which
**Evidence** is missing at this stage. Automation keeps it current, so put
your own notes outside the block. The summary above it describes the finished
feature, so it doesn't need an update at each stage.

## 4. Clarify loop (human)

The agent looks for gaps in the spec and asks about them, each with a
recommended answer. It repeats this until a fresh scan finds nothing to ask.
For diagrams, UI, and other visual output it picks the layout that it
recommends and names it. It asks only when no option is clearly better.

Answer in the chat if you have a live session. Otherwise, answer with one pull
request comment:

```text
@copilot P42 Q1: B, Q2: yes, Q3: 15 minutes
```

`P42` is the ID of the list that you're answering; copy it from there. You can
leave it out for the first list of a pull request. If the list changed in the
meantime, the agent asks again instead of guessing.

| Reply | Meaning |
| --- | --- |
| `Q1: B` | Option B |
| `Q2: yes` or `Q2: recommended` | The agent's recommendation |
| `Q3: 15 minutes` | Your own short answer |
| `defer Q4: <reason>` | Decide later. Not possible for scope, security, data, acceptance, and visual structure |
| `accept Q5: <reason>` | Accept a LOW or MEDIUM analyze finding as a known risk |

An agent can post your answers, approvals and `triage:` decisions from your
account if the comment says that you decided or gave a standing instruction.
[Who decided](../REVIEW.md#who-decided) says what counts.

You can answer some questions now and the rest later. **Blocked** questions
wait for another answer first, and **Settled** ones need no reply.

### What the agent decides itself

You answer the whole first round. After that, the agent settles new questions
and LOW and MEDIUM analyze findings with its own recommendation. It still asks
you when:

- the choice changes the agreed scope or outcome, contradicts one of your
  answers, or weakens security or privacy;
- it has no recommendation it can defend, or you haven't answered yet;
- no layout for visual output is clearly better;
- a finding is CRITICAL, HIGH, or `SIZE`, or comes back after its fix; or
- the way forward is to defer a question or accept a risk.

The approval question lists all these decisions, and approving confirms them.
To overturn one, say what you want instead, for example
`@copilot Q9: use CSV instead`.

## 5. Plan and tasks

The agent writes `plan.md` and `tasks.md`, plus the design documents that
[the change needs](#evidence-by-scope). Each task is one commit that leaves the
checks passing.

## 6. Analyze loop and approval (human)

The agent checks that the spec, plan, and tasks agree with each other and with
the constitution. You decide the important findings in the same way as in
stage 4. CRITICAL and HIGH findings must be fixed. The check repeats until
nothing is open.

Then the agent asks for your approval. Read the plan and the agent's own
decisions, and comment `@copilot approve`, or describe what to change. You don't
need to repeat how the agent works: put your project's own rules once under
*This project's working rules* in
[`copilot-instructions.md`](../.github/copilot-instructions.md). On
GitHub.com, first pick **Claude Opus 5.6** and **High** in the comment box's
model picker. No code is written before you approve.

If the plan or an approved task changes later, the approval no longer counts
and the agent asks again ([details](#when-scope-changes)).

### When a feature looks too large to review

More than 40 tasks, more than four user-story phases, or more than 15 tasks in
one phase leads to one `SIZE` question. The numbers are advice, not a limit:

- **Split:** the agent proposes smaller issues that each work on their own,
  and stops. You open the ones you want and close the draft. Each becomes its
  own feature.
- **Keep:** go on with one pull request. The agent asks again only if another
  limit is exceeded or the plan changes materially.
- **Trim:** say what to remove. The agent revises the spec and plans again.

## 7. Implement and converge

The agent works through the tasks, tests first, and pushes after each one. Only the
last one waits for the result of converge, so the full CI run happens once. A
session goes on, also with converge, until its
[time](setup.md#session-time-limit-and-budget) is nearly up. Then it pauses,
and the status block shows ⏸️ **Paused**. Comment `@copilot continue` to start
the next session, or turn on
[automatic continuation](setup.md#automatic-continuation).

When every task is done, the agent compares the code with the whole spec
(*converge*) and adds tasks for whatever is missing, until a full comparison
finds no gaps and all tests pass. If you name a required check of CI as your full
suite under *This project's working rules* in `.github/copilot-instructions.md`,
the agent doesn't wait until that check is finished, because the merge does. After
five passes that still find gaps, it asks you how to go on. Answer that question;
`continue` isn't enough.

When every gate has passed, a 🔔 asks you to mark the pull request **Ready for
review**. A local session does it for you. CI can still fail after that: nothing
notifies you again, so look at the checks
([what to do](#when-ci-fails-after-convergence)).

## 8. Review by separate agents, then automated triage

Marking the pull request ready starts two reviews and the final check:

- **Spec-conformance review** compares the pull request with its spec and
  posts a table of requirements, code, and tests. Read its notes before you
  merge: they block nothing and get no thread.
- **Copilot code review** looks for bugs and security problems. It must cover
  the final content of a feature pull request, until
  [two reviews](setup.md#copilot-review-only-at-checkpoints) have completed.
- **`SDD gates`** passes when every gate has passed, every task is done,
  every review thread is resolved, and that review is there.

`Harness checks`, `Project checks`, and `Dependency review` don't run again: they
ran for the last commit while the pull request was a draft, and that result counts.

### The next review after fixes

When every finding is closed, `SDD gates` removes
`sdd:spec-changes-requested` and starts what is missing by itself:

| Since the last review | Next |
| --- | --- |
| Code changed after the spec-conformance review requested changes | One follow-up spec-conformance review |
| Code changed and no Copilot review covers it | One new Copilot review |
| No code changed | No new review |
| The pull request became ready during a conflict | Its first review, once the conflict is resolved |
| A first review didn't start, because the pull request was opened as ready | That review |

**The follow-up review is smaller than the first one.** It checks whether the
[reported cases still happen](../REVIEW.md#how-serious-a-finding-is), what the
pull request changed since the last spec-conformance review, and what those
changes break. Merging the default branch
doesn't count as a change. Anything else it notices is a note. For a complete
review, add `sdd:re-review`.

A new review waits until Copilot's session has ended. A session on your own
computer can't be seen, so finish pushing there before you close the last
finding.

**After two automatic reviews of a kind, you decide.** The count starts again
when the pull request becomes ready again. If code changed after the second
spec-conformance review requested changes, a 🔔 says so, unless you answered all
its findings with `triage: fixed` or `triage: reject`. For Copilot, the
`SDD gates` summary lists the files that changed since. Add `sdd:re-review`, or
re-request Copilot under **Reviewers**, whenever you want another review.

> **Allegro:** Constitution XIV requires an independent recheck of material
> changes. The limit of two includes the first review, so only one review
> after fixes starts by itself, and an approved spec-conformance review isn't
> repeated. If a change that no review saw is material, request another review
> before you merge.
>
> XIV also asks for a full review when the impact of a change is uncertain. The
> spec-conformance review after fixes is only a follow-up, so add
> `sdd:re-review` in that case. If its notes name a problem that XIV says must
> block the merge, such as a security issue, don't merge until it's settled.

### Automated review triage

After each review, the **SDD review triage** workflow takes every open thread
and decides, following its [rubric](../.github/agents/review-triager.agent.md).
If both reviews run at the same time, one round after the spec-conformance
review handles the findings of both.

| Decision | When | Result |
| --- | --- | --- |
| ✅ **Apply** | A real defect whose fix stays inside the approved design | Triage pushes the fix and resolves the thread |
| ✅ **Already fixed** | The fix is on the branch, and a check of the pull request passed | Triage cites both and resolves the thread |
| ❎ **Reject** | An agent's comment is wrong, outdated, or only about style | Triage replies with evidence and resolves the thread |
| 📌 **Follow up** | An agent's finding is minor, and triage already pushed two rounds of fixes in a row | Triage lists it in the round summary and resolves the thread |
| 🙋 **Escalate** | The fix would change the design, the scope, or security; the comment is unclear; or triage disagrees with a person | The thread stays open for you, with options and a recommendation |

After two rounds of fixes in a row, triage makes no more on its own until you
decide a finding or someone else pushes. It still carries out your decisions.
It never submits reviews and never rejects a person's comment by itself. A
round answers at most 30 threads. If more are left, the next one starts by
itself. A repository can also start triage
[only on request](setup.md#review-triage-on-request).

You can reply and push while a round runs. A thread that changed is left out
until the next round. If that thread's answer was a fix, no fix of the round is
pushed. If the branch moved, the whole round starts again on the new commit.

**Answer an escalation** in its own thread. A comment on the pull request
decides nothing. If you only resolve a thread, `SDD gates` doesn't notice it by
itself, so add a reply.

| Reply | Meaning |
| --- | --- |
| `triage: apply` | Make the recommended change, or check the fix that you pushed |
| `triage: fixed <commit or reason>` | The finding was right and is fixed. Leave the thread open if you want triage to verify the fix, as for `apply`. If the thread is already resolved, the reply is handled without a triage round |
| `triage: reject <reason>` | The finding is wrong or not wanted: don't change anything. This is final. Resolve the thread before you reply, and it's done without a triage round. A fix that triage already pushed stays until you revert it or ask for that with `triage: <instructions>` |
| `triage: <instructions>` | Do this instead |
| `triage: explain <question>` | Not a decision: triage answers in the thread, and it stays open |

[Who decided](../REVIEW.md#who-decided) says whose replies count, also when an
agent posts your decisions for you. The agent uses
[the script below](#an-overview-and-many-answers-at-once) for every finding that
you rejected or whose fix you've verified. It leaves threads open when triage
still needs to verify the fix. The next spec-conformance review checks a fixed
finding in the code and can report it again.

If triage can't push a fix, for example in `.github/workflows/`, it says what
to change. Push the change to the same branch and wait until the pull request's
checks have passed. To have triage verify the fix and close the thread, leave it
open and reply `triage: fixed <commit>` or `triage: apply`. If you've verified
the fix yourself, you can resolve the thread and reply `triage: fixed <commit>`
without starting a round. To start another round yourself, add `sdd:re-triage`.

You can also fix findings yourself, or ask with `@copilot`. Add "Work directly on
this branch, don't open another pull request", because Copilot sometimes does.

### An overview and many answers at once

An agent that looks after several pull requests uses one script. You can too, but
the pull request page is enough for a few. It needs Python and the GitHub CLI:

```bash
python3 tooling/repo/pull_requests.py status
python3 tooling/repo/pull_requests.py answer 42 --head <commit> replies.json
```

- **`status`** only reads. For each open pull request, it says whether it's ready to
  merge or shows its place in the merge queue. It also reports what's missing,
  even for queued pull requests, and lists open findings with their IDs.
- **`answer`** settles findings without a triage round. `replies.json` has one
  `triage: fixed` or `triage: reject` per finding:
  `{"5083748231": "triage: fixed 1a2b3c4"}`. The script resolves the threads, then
  posts all replies in one review. It stops if the head commit isn't the one you
  name or while a triage round runs. If it breaks off, run it again: it posts
  nothing twice.

It never merges, queues, approves or cancels anything.

### When CI fails after convergence

Rerun the failed jobs once. If the same build or test step fails again, comment
`@copilot repair CI` with links to the failed jobs. The agent adds a regression
test and fixes the cause without weakening the checks.

If the failure has nothing to do with the change, for example a test that fails
at random, queue the pull request again and file a bug with links to the run and
the test. The bug first asks whether the product or the test is at fault.

## 9. Merge

When the checks are green and every thread is resolved, a maintainer selects
**Merge when ready**. Agents never merge, turn on auto-merge, or add a pull
request to the queue.

- The **merge queue** runs the required checks again on the latest default
  branch plus everything ahead in the queue, then squash-merges. A pull request
  that fails there leaves the queue and stays open. A 🔔 names the failed check
  and what to do.
- You can select **Merge when ready** before the checks finish. GitHub then
  queues the pull request once they pass. **Disable auto-merge** or **Remove
  from queue** takes it back.
- When GitHub rebuilds the queue, it starts new test runs, and
  [Queue cleanup](../.github/workflows/queue-cleanup.yml) stops the older runs
  of the same pull request. They end as cancelled or failed, which is no fault.
  One can still show as running for some minutes without using a runner,
  because its short last job, `Project checks`, waits for one. The runs of a
  pull request that left the queue go on. You can cancel them under
  **Actions**.
- The pull request's title and description become the commit message, and the
  merge closes the issue.
- **Optional:** with GitHub's Agent Merge (**Watch and fix** in the merge box),
  Copilot fixes failed checks and conflicts while you wait, on your AI
  credits. It isn't offered in public repositories. You still decide when to
  merge.

The feature directory stays in `specs/` as the record of what was built and
why. Later changes get a new issue and a new directory.

## Reference

### Roles

| Role | Who | Does |
| --- | --- | --- |
| Requester | Any collaborator | Opens the issue, answers questions about intent |
| Maintainer | A person with write access | Answers or delegates questions, approves, merges |
| Developer | `sdd-developer`, in the cloud, VS Code, the CLI, or the Copilot app | Writes the spec, plan, tasks, and code |
| Reviewers | The spec-conformance review and Copilot code review | Review with a different model than the developer's |
| Triager | The SDD review triage workflow | Applies, rejects, or escalates findings |
| Assessor | `idea-assessor` | Assesses ideas, never writes code |
| Gatekeeper | `SDD gates` and `Foundation CI` | Check the ledger, the threads, and the build, without AI |

### Evidence by scope

The spec records what a change affects in one `sdd-scope` block. The agent
derives the lightest track that these facts justify, not from a label or the
size of the diff:

| Track | When | Documents besides spec, plan, tasks, and ledger |
| --- | --- | --- |
| **Lightweight** | Repairs one fault without any other impact. Every requirement it breaks is in an approved spec, and the scope cites one by file, anchor, and commit | None. Don't create placeholders |
| **Standard** | Everything else | `research.md`, `data-model.md`, `quickstart.md`, and whatever applies: `contracts/` with compatibility for interfaces, a diagram with its index entry and accessibility for visual output, transition rules for data |
| **High-risk** | Changes to access, security, or privacy boundaries, breaking contracts, destructive writes, or anything irreversible | The standard ones, plus impact, rollout, success and failure checks, and recovery |

- If an impact is unknown, its evidence is required until someone clarifies it.
- A diagram for visual output is required unless the spec records
  `Diagram decision: not required`. The approval confirms that choice.
- No track skips a human decision, a check, or a review.
- A cited requirement may move within its file, but its text must stay the same. For a
  citation by line numbers, the text has to be at these lines or exactly once elsewhere.

> **Allegro:** these tracks decide which files a feature needs. The tracks in
> Constitution X (Compact, Standard, Enhanced) decide how deep the analysis
> goes and who reviews the design. Both apply. For example, a Compact change
> that isn't a repair still needs the Standard files; keep them short.

A repair's first task is a failing test, and a later task fixes it and names
the same test. The ledger records the failure before the fix (`reproduction`)
and the pass after it (`regression`). Keep that test in its own file: any
change to the file invalidates the recorded failure.

### When scope changes

An approval covers exactly the design that was approved. `SDD gates` compares
the pull request with it, and the agent reopens what a change affects:

| Change after approval | Reopens |
| --- | --- |
| `spec.md`, or a scope that can't be verified | Clarify and everything after it |
| `plan.md`, or a rule that applies to the whole task list | Tasks, analyze, and approval |
| Removing or rewording a task | Analyze and approval |
| Ticking a task, or adding one within the approved scope | Nothing |
| Only where code lives or what it is called, with the reason in `gates.md` and `plan.md` left as it is ([limits](../REVIEW.md#sdd-pull-requests)) | Nothing |

Implementation and convergence reopen too if they had started. Test results
and other notes belong in the ledger or `research.md`, never in `tasks.md`.
Evidence that was required once stays required, even if the change gets
smaller. Fixes from review don't undo convergence.

### How a decision reaches its finding

`SDD gates` and triage use the same rule (`finding_state` in
`tooling/ci/triage_sweep.py`) for every finding from a review:

| State | Meaning | Who acts |
| --- | --- | --- |
| **Needs a human** | Escalated without a decision, or the reply that answered it is unclear, edited, or lacks evidence | You, in the thread |
| **Needs follow-through** | You decided, and triage hasn't reported the result yet | Triage |
| **Handled** | A later triage reply links your decision and shows the result, or the thread was resolved (see below) | Nobody |

A thread also counts as handled when its own reviewer or a person with write
access resolved it, with one exception: a `triage: apply` or
`triage: <instructions>` in it still blocks until triage has carried it out, or
until you reply `triage: fixed` or `triage: reject`.
Copilot closing its own valid finding as "won't fix" doesn't count, because
accepting a risk is a person's decision. A person's `triage: fixed` or
`triage: reject` settles a resolved thread, whoever resolved it.

The newest `triage:` reply counts. Triage's answer links the decision that it
carried out, for example:

```text
Applied in `fix(parser): handle null values`.
Evidence: passed on matching patch: parser unit tests
Decision E901: [decision](https://github.com/o/r/pull/7#discussion_r905)
```

The summary of the **Count review threads** step in `SDD gates` lists every
finding that still needs a person, with a link and the reply to give. If it
says that the outcome is posted, only resolve the thread.

### Comparing review history

If `SDD gates` and triage disagree about a finding, compare the
`Review history:` lines in their logs. A different `head` or `revision` means
that they read different versions, and the `started` and `finished` times show
whether a reply arrived in between. Then open the finding's thread and check
whether triage's last reply links the newest decision.

**Review history incomplete** means that a check couldn't read everything.
Restore the missing access, or wait until the branch stops changing, and rerun
the check. Another triage round doesn't help.

### Working in parallel

Many features can move at once, because each has its own issue number,
directory, branch, and pull request, and its requester answers there. `SDD
gates` rejects a pull request that edits another feature's directory. Shared
files (the constitution, `.specify/`, `tooling/`, `.github/`) change only in
their own pull requests, unless changing them is what the approved feature is
about.

A feature can build on another open pull request. Merge that one's branch into
yours and don't edit its feature directory. The status block then names it under
**Builds on**, so that reviewers leave its files alone. If one of the two has no
feature directory, write `Builds on #123` in the description yourself. As long
as yours is a draft, `SDD gates` only names the other pull request. A ready one
stays blocked until the other has merged and you merge `main` into yours.

When two pull requests change the same code, merge one first. The other then
conflicts, and GitHub runs no checks on it until that's resolved. A 🔔 tells
you what to do: comment
`@copilot merge main and resolve the conflicts. Work directly on this branch,
don't open another pull request.`, or resolve them yourself. No 🔔 comes while
a Copilot session runs, because the session merges `main` itself. If the
conflict is still there when it ends, automatic continuation starts the next
session, or the 🔔 comes then. If neither happens,
[run the scan by hand](setup.md#conflict-scans-and-recovery).

After an upgrade or another change to the review automation on `main`, merge
`main` into open pull requests yourself, for example with **Update branch**.
Reviews and triage run from the pull request's own copy, and only a 🔔 that is
already open reminds you. `SDD gates` always uses the scripts on `main`.

### Labels

| Label | Meaning |
| --- | --- |
| `sdd:feature`, `bug` | Kind of request, set by the issue form |
| `sdd:triage` → `sdd:ready` | New → ready; `sdd:ready` starts the intake |
| `sdd:needs-info` | The issue lacks information |
| `sdd:specify` … `sdd:review` | Current stage, copied from the ledger |
| `sdd:needs-input` | **Waiting on you** |
| `sdd:re-review`, `sdd:re-triage` | Run the spec-conformance review or triage again |
| `sdd:review-triage` | Triage is running. Blocks merging |
| `sdd:spec-conformant`, `sdd:spec-changes-requested` | Result of the spec-conformance review |
| `sdd:exempt` | No product behavior changes, so no spec is needed |
| `constitution` | Changes the constitution |
| `assess:*` | [Idea assessments](assessment.md#labels) |

### The gate ledger

`specs/<feature>/gates.md` is the single source of truth for a feature's
progress, with a dated history of decisions. Agents update it with `gates.py`
and never approve on their own. Idea assessments have
[their own](assessment.md#the-assessment-ledger).

| Key | Values |
| --- | --- |
| `awaiting` | `human` (questions are open), `agent`, `none` |
| `clarify`, `analyze` | `pending`, `in-progress`, `passed` |
| `plan`, `tasks` | `pending`, `done` |
| `approval`, `approved_by` | `pending` or `approved`, and the approver's login |
| `implement` | `pending`, `in-progress`, `done` |
| `converge` | `pending`, `in-progress`, `converged` |
| `clarify_rounds`, `analyze_passes`, `converge_passes`, `accepted_risks` | Counts |
| `converge_gap_passes` | Passes that found gaps since your last decision about them |

### Commands

| Command | Use |
| --- | --- |
| `/speckit-agentic-start <issue>` | Start or resume a feature |
| `/speckit-agentic-assess <issue>` | Start or resume an idea assessment |
| `/speckit-agentic-status [issue]` | Show the stage, open questions, and next step |
| `/speckit-agentic-pr` | Create the pull request or refresh its status block |
| `/speckit-constitution` | Change the constitution, in its own pull request with the `constitution` label |
| `/speckit-checklist`, `/speckit-github-taskstoissues` | Optional: quality checklists, and tasks as separate issues |

The first two run the individual stages (`/speckit-specify`,
`/speckit-clarify`, and so on) for you. To change how any of this works, see
[Change the harness](setup.md#change-the-harness).

## Troubleshooting

**Agents and sessions**

| Symptom | Fix |
| --- | --- |
| Copilot didn't react to a comment | Start the comment with `@copilot`. Only people with write access can start it. It reacts with 👀 |
| The session ended in the middle of a task | Comment `@copilot continue`. At most the task in progress is lost |
| "No active feature found" | Run `/speckit-agentic-start <issue>` |
| The ledger looks wrong | Ask the agent to correct it, and point to your answers as evidence |

**Workflows**

| Symptom | Fix |
| --- | --- |
| No checks run on Copilot's pull request | Approve the run, or change [manual step 1](setup.md#manual-steps). If the pull request has a conflict, resolve it first |
| An agentic workflow was skipped | [Turn the workflows on](setup.md#turn-on-the-agentic-workflows). For an intake, also check that you have write access and that only collaborators wrote in the issue ([why](setup.md#public-repositories)) |
| `Repository secret(s) not set up` | Store [the token](setup.md#secrets-for-the-agentic-workflows), then add the label again or rerun the workflow |
| *exceeded daily AI credits budget* | Wait, or [raise the limit](setup.md#daily-ai-credit-budget), then add the label again or rerun the workflow |
| A run from a Copilot review shows *action required* | Expected. The [triage sweep](setup.md#copilot-code-reviews-and-the-triage-sweep) handles the review |
| The spec-conformance review didn't run | Add `sdd:re-review` |

**Reviews and triage**

| Symptom | Fix |
| --- | --- |
| Copilot *couldn't run its full agentic review* | No runner was free in time, so the review is less thorough. If the change is risky, select 🔄 next to Copilot under **Reviewers** |
| Triage didn't start, or a `triage:` reply got no answer | Add `sdd:re-triage`. If the branch is behind `main`, update it first |
| Triage escalates fixes that it couldn't verify, or was denied a command | [Allow your project's commands](setup.md#let-review-triage-run-your-checks-and-read-sources), then answer the threads |
| Triage couldn't finish a round, or a rerun says that it found an earlier attempt's snapshot | Read the reason in triage's comment, or open the failed step. Fix what it names, then add `sdd:re-triage` instead of rerunning failed jobs |
| `sdd:review-triage` stays on the pull request, but no triage runs | The next triage sweep removes it. To go on at once, remove it yourself. For a new round, add `sdd:re-triage` |
| Triage opened a `[review]` pull request into your branch | Its safety check stopped the push. Merge that pull request if the changes are right. Otherwise close it and answer the threads again |
| Triage says *automatic push unavailable* on a test pull request | Name test branches and titles like real work. The push tool refuses those that look like experiments |

**Merging**

| Symptom | Fix |
| --- | --- |
| `SDD gates` counts a thread that is already resolved | Rerun the check first: a reply starts it, but resolving a thread doesn't. If it still counts the thread, [a change is open there](#how-a-decision-reaches-its-finding): expand the thread and answer it |
| *Copilot code review required* | Select 🔄 next to Copilot under **Reviewers**. If the review took longer than 10 minutes, or you dismissed one, rerun `SDD gates` afterwards |
| A failed or cancelled `SDD gates` run blocks the merge box | Rerun the newest `pull_request` run or, if that one is green, the newest `pull_request_review` run. When it passes, it reruns the other one if needed. Older ones don't count |
| *Changes requested* stays although every finding is resolved | Wait for the reviewer's approval, or dismiss the review as a maintainer |
| The merge queue rejects a branch that conflicts or whose approval it can't verify | Merge `main` into the branch and queue it again |
