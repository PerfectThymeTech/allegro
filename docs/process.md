# The development cycle

This guide describes how a feature moves from an idea to merged code in this
repository. Agents do the specification, planning, implementation, and
reviews. People make every decision: they answer the questions, approve the
plan, and merge. You can do every human step from a laptop, the web, or
GitHub Mobile.

- [Vision and lifecycle](vision.md)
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
| SDD developer | The `sdd-developer` custom agent: a Copilot cloud agent session, or Copilot in VS Code, the CLI, or the Copilot app. Its rules are in `.github/copilot-instructions.md`, so `@copilot` follow-ups without the custom agent follow them too | Writes the spec, plan, tasks, and code; asks the questions; keeps the PR status current |
| Spec-conformance reviewer | The `SDD spec-conformance review` agentic workflow (`.github/workflows/sdd-spec-review.md`), which imports `.github/agents/spec-reviewer.agent.md` | Independent, read-only review of the PR against its spec |
| Code reviewer | Copilot code review | Bugs, security, and code quality |
| Review triager | The `SDD review triage` agentic workflow (`.github/workflows/sdd-review-triage.md`), which imports `.github/agents/review-triager.agent.md` | Applies, rejects, or escalates each review thread; never submits reviews |
| Idea assessor | The `idea-assessor` custom agent, started by the `Assess intake` agentic workflow. Its rules are in the same file | Assesses an idea with Spec Kit's `assess` extension and asks for the human verdict; never writes code |
| Gatekeeper | The `SDD gates`, `Foundation CI`, and `Assessment outcome` GitHub Actions workflows | Deterministic checks of the gate ledger, review threads, and the build; applies accepted assessment verdicts after merge |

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
| Any device, hands-off | Add the `sdd:ready` label. The **SDD intake** agentic workflow checks that a collaborator wrote the issue and that it's complete, then locks the conversation to collaborators. If information is missing, it comments with questions and adds `sdd:needs-info`. Otherwise, it assigns Copilot with the `sdd-developer` agent. With the repository variable `SDD_INTAKE_ASSIGN` set to `manual`, it posts a 🔔 asking a maintainer to assign Copilot from the issue's dialog instead ([setup](setup.md#intake-assignment)). |
| Web, with the effort you choose | On the issue, choose **Assign** → **Copilot**. In the dialog, pick the repository and branch (`main`), the `sdd-developer` custom agent, **Claude Opus 5.5**, and effort **High**. Use this instead of `sdd:ready` when you want High rather than the model's default effort. |
| GitHub Mobile | Assign the issue to **Copilot** and pick the `sdd-developer` custom agent. |
| VS Code, the Copilot CLI, or the Copilot app | In a checkout, run `/speckit-agentic-start 42`. |
| Terminal | `gh agent-task create "Run /speckit-agentic-start #42" --custom-agent sdd-developer` (preview) |

The agent runs `/speckit-agentic-start`. That command reads the gate ledger
and continues from wherever the feature stands, so the same command works for
a new feature and for resuming one.

The `sdd:ready` intake assigns Claude Opus 5.5 but runs at the model's
default effort: GitHub ignores the effort an API assignment asks for, so only
the pickers set it ([setup](setup.md#cloud-agent-model-and-effort)).

## 3. Specify

`/speckit-specify` creates `specs/<NNN>-<slug>/spec.md` from the issue,
records `**Issue**: #NNN`, creates the gate ledger `gates.md`, and opens a
draft pull request. New SDD titles use `type(scope): description`, for
example `feat(photo-albums): Share an album` or `fix(photo-albums): Keep
private albums hidden`. The scope is the feature slug without its number.
Find the PR by branch or closing issue, not its title. Locally the branch
is `<NNN>-<slug>`; cloud agent sessions keep their `copilot/*` branch.

The author writes a short **Summary** of what the change is for, not a
snapshot of the stage. `/speckit-agentic-pr` and the `SDD gates` workflow
maintain the `sdd-status` block. On mobile, start with the **Field** and
**Status** table. Its four rows show **Stage** (including the round or
pass), **Tasks** (progress), **Next** (who acts and what to do) and
**Changes** (scope).

Below the table, follow the revision and check links to see actual results;
the block never copies a pass/fail snapshot. It shows up to four matching
check links and calls out partial or unavailable evidence. Artifact links
and any open questions appear above **Gate details**. Expand it to see the
full gate ledger, which is collapsed by default. The agent pushes after
each task and round of answers, so the block can catch up even if a session
stops early.

Keep your notes and checklist outside the block. Refresh preserves custom
titles and only moves an explicitly marked final issue reference past an
appended suffix. Older PRs with just status markers get an advisory squash
preview there, not an automatic migration. Unmarked or ambiguous descriptions
are left alone. Assessment PRs [reference rather than close the idea](assessment.md).
To preview an existing PR without writing, set `GITHUB_REPOSITORY=owner/repo`
and run `python3 tooling/ci/status_block.py --ledger-dir specs/042-photo-albums --number 43 --preview`
from its clean head checkout (use your own directory and PR number).
Refresh rechecks the live head and metadata before writing and skips detected
conflicts. GitHub does not offer an atomic compare-and-set for the body:
an edit after that last read can still race. Re-read before retrying.

## 4. Clarify loop (human)

The agent scans the spec across Spec Kit's ambiguity taxonomy (scope, data,
UX, non-functional, integration, edge cases, constraints, terminology, and
done criteria) and asks up to five questions per round. When the feature
produces diagrams, UI, or other visual output, clarify always asks at least
one question about the structure, the layout, and what a reader should see
at a glance, even when the issue describes them (it then asks you to confirm
that reading). Fill in the optional *Expected visuals or UX* field on the
feature form to give it a starting point. Each question comes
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
  runs without the custom agent but follows the same rules
  (`.github/copilot-instructions.md`): it integrates the
  answers and runs the next round.

| Reply | Meaning |
| --- | --- |
| `Q1: B` | Choose option B |
| `Q2: yes` (or `recommended`) | Accept the agent's recommendation |
| `Q3: 15 minutes` | A short custom answer (five words or fewer) |
| `defer Q4: <reason>` | Defer a low-impact question. Scope, security, data, acceptance, and visual structure questions can't be deferred. |

## 5. Plan and tasks

When clarify passes, the agent runs `/speckit-plan` using the issue's
*Technical direction*, the constitution, and the conventions already in the
code. Then it runs `/speckit-tasks`.

Each task describes one push. The agent reads the project's checks and
the rules they enforce without running them. If a validator requires every
diagram to be indexed, the task adds both the diagram and its index entry.
The same applies to a citation and its registration or a setting and its
revalidation row. A task names the relevant command, where it's defined
and what to expect. If none applies, it tells you what to inspect instead.
Verification is ordinary task text, not a new checkbox or required field.

Keep the **expected** outcome in the task. If a task asks the agent to
record **observed** results, ID allocations or other evidence, it names
ledger history (`gates.py log`), the feature's `research.md` or the pull
request. `/speckit-analyze` flags instructions to put evidence anywhere in
`tasks.md`, including “beside this task” or in a separate results section.

Write tests first within the task that changes the behavior. A bug's first
task still reproduces the failure. Otherwise, push a failing test on its
own only if the project or feature explicitly requires that separate step.
Name the expected failure and the task that makes the check pass. A test
that confirms invalid input is rejected should itself pass.

If the plan or tasks change after you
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
gaps, ambiguity, and constitution conflicts. It also checks what would be
true after each push, without executing the project's commands. If T012
adds a diagram and T013 indexes it, the agent cites the rule that would
reject T012 and proposes moving the index entry into T012. An existing
entry needs no edit. Older tasks can rely on an unambiguous check and
expected result in their phase or plan.

Analysis flags unsupported commands, missing verification and unsafe
parallel work, not formatting differences. A required failing step needs
a specific failure and a follow-up fix. It doesn't excuse other failures.
In this repository **each finding becomes a question** with a recommended fix:

```text
Question: How should we resolve FR-007 having no implementing task? (C1, HIGH)
Recommended: Option A: add task T019 to implement the export endpoint in phase 3.
| A | Add task T019 ... | B | Drop FR-007 from scope ... | Short | Your own resolution |
```

Your answer is applied where the problem originates: the spec, plan, or
tasks. Then analysis runs again, until a pass reports no findings. CRITICAL
and HIGH findings must be fixed. You can accept a MEDIUM or LOW finding as a
known risk with `accept Q3: <reason>`; the agent records it in `gates.md`.
When an answer changes the plan or the tasks, the questions still open about
the old version are marked superseded and analysis starts over on the new
one, so you're never asked about a task list that no longer exists. Open
analyze questions are superseded on task regeneration even if the ledger
already shows `analyze: pending` from a previous regeneration.

The loop ends with an explicit approval question. Answer
`@copilot approve` (or `Q1: A`) to start implementation, or describe the
changes you want. On GitHub.com, choose **Claude Opus 5.5** and **High** in the
comment box's model picker before you send the approval, so implementation
runs at high effort. The 🔔 notification for the approval says so too.

## 7. Implement and converge

`/speckit-implement` works through `tasks.md` phase by phase, writing tests
first where the constitution requires them. It makes one commit per task, with
the task ticked in `tasks.md`, and pushes it right away. Each session takes
one phase, at most 10 tasks of it, and checks its time budget before each
task ([details](setup.md#session-time-limit-and-budget)). When the phase is
done, or less than 12 minutes of the session remain, it pauses cleanly: the
status block shows ⏸️ **Paused** and the task count (for example
`12/30 tasks; next T013`). Comment `@copilot continue` on the pull request to
start the next session, which resumes from the ticked tasks. With
[automatic continuation](setup.md#automatic-continuation) on
(`SDD_AUTO_CONTINUE=on`), the triage sweep posts that comment for you on
same-repository `copilot/*` pull requests, up to 8 times per approval, and
the status block shows 🔁 **Continues automatically**. Other branches keep
the manual instructions. It stops with a 🔔 at the cap, or when a session
makes no progress. Large features take several sessions this way.

If the sweep sees a recorded pause before Copilot finishes, **SDD
continuation wait** can check that PR for up to five minutes without
blocking review. It asks the sweep to check again after completion, even
when project CI has another name or fails. If the wait times out or
verification fails, check the [recovery steps](setup.md#automatic-continuation)
before requesting a manual resume. Scheduled sweeps are best effort.

Then `/speckit-converge` compares the code with the spec, plan, and tasks.
It appends a new phase for in-scope gaps without changing earlier tasks or
reopening approval. These follow-ups use the same evidence destinations as
in stage 5. The agent implements them and repeats the check. A clean pass
leaves `tasks.md` untouched and reports `Converged`.

After five nonconverging passes across sessions, the agent stops and asks
you how to proceed. Pauses don't reset the
count: answer the open question (for example, `@copilot Q1: A` for another
set of passes), rather than using the usual `@copilot continue`. If your
answer changes the scope, the agent records it in the spec and reopens
clarify, plan, tasks, analyze, and approval, so the changed design is
analyzed and approved again before anything else is built.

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
   thread resolved, and no triage in progress. `Foundation CI` runs the
   harness tests and Allegro's application checks.

**Read the review body before merging.** A spec review can request changes
in a comment without opening an inline thread. The thread count and grouped
decisions do not cover those findings. Check the reviewed revision, address
the findings or record a human dismissal with a reason, and confirm the
independent review outcome. Green checks alone are not a review verdict.

### Automated review triage

Every submitted review starts the **SDD review triage** agentic workflow.
This covers people and the spec-conformance review (which starts triage
itself when it finishes, because reviews posted with `GITHUB_TOKEN` don't
trigger workflows). Copilot code review is the exception: GitHub holds the
runs that Copilot's review events trigger for approval (they show as
*action_required* with no jobs, and can't be approved), so the **SDD triage
sweep** starts triage for it. The sweep is a plain workflow with no AI. When
a Copilot review is requested, it checks at 20-second intervals under normal
service for up to 10 minutes. A timeout still leads to a sweep. Recovery
for a missed request can't replace a newer native wait. The sweep also
runs when a person comments on an open
pull request, and when a non-Actions check or `Foundation CI`, `SDD gates`, or
`SDD review triage` completes on the head commit, which covers pushes,
`ready_for_review`, reopening, and `triage:` replies. Its 15-minute schedule
is best effort and it can be started manually.

Repeated activity for the same head or PR can replace a pending recheck
before it takes a runner. A named PR goes straight to its check; a commit
can match multiple PRs and still needs discovery. Both routes serialize
publication per PR and re-read live state. A skipped discovery job isn't
a missed decision. See [reading sweep results](setup.md#reading-sweep-results)
for manual recovery and [the replay](setup.md#offline-sweep-replay) for the
difference between workflow creation, job allocation and time spent waiting.

The sweep dispatches triage for each
eligible open pull request with an unresolved Copilot thread that triage
hasn't handled yet, acting for whoever requested the Copilot review (or the
author or an assignee with write access). It also dispatches triage for a
person's `triage:` reply that no triage reply followed, acting for that
person, once no triage run for the pull request is still going. While the
sweep waits for that run, it doesn't start another one for a newer Copilot review.
Add `sdd:re-triage` to start triage right away. A deterministic pre-check runs first
and starts the agent only when an unresolved thread has no triage reply yet,
or a person with write access answered `triage: ...` and no triage reply
followed (also in a resolved thread, unless the answer is a reject). The
same check runs again at the start of the round, after the workflow takes the
lock, so a round whose threads were resolved in the meantime ends without
running the agent. Triage takes each unresolved thread and decides, using the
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

**Model tiers.** Each round runs on one of two models, chosen by fixed rules
before the agent starts ([setup](setup.md#models-per-agent)). A round of up
to 3 short Copilot code review threads without replies, in round 1 or 2, with
nothing security-relevant (the harness, CI, agent instructions, repository
settings, dependency manifests, or a comment about security), runs on the
**cheap** tier. Everything else runs on the **strong** tier, in particular
every round that carries out or answers your `triage:` reply, and round 3 and
later. The round summary's last line names the tier and why; so does the
run's summary page.

**Features that change the harness.** A feature PR doesn't touch shared
assets (the constitution, `.specify/`, `tooling/`, `.github/`) as a side
effect. When the feature's approved `plan.md` or `tasks.md` names a shared
file, though, changing it is the feature, and triage applies fixes there like
anywhere else. Two limits remain:

- Triage's token can't push `.github/workflows/` files. It explains the
  change and includes a suggestion when the patch is safe to apply at the
  reviewed lines. Use the original branch for the fix, not a second PR.
- Generated copies (`.specify/`, `.github/skills/speckit-*`) change only
  through their sources in `tooling/speckit/`.

**Answering an escalation.** Reply in the thread with one of these:

```text
triage: apply
triage: reject <reason>
triage: <instructions>
triage: explain <question>
```

Triage carries out your decision when it can verify the result. Resolving
the conversation yourself does not supply a decision or proof of a fix.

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

**Deciding several escalations on mobile.** Find the **Review decisions**
comment on the PR. The sweep refreshes it in place, separately from the
round reports. The count and head revision come first, with a single-use
code and example when there are choices. Entries waiting on a person come
before those waiting on triage. Each links to the original thread and shows
the recommendation, evidence or limitation, decision and next actor.
The ID stays with that thread even as other entries disappear.

Post **one new top-level PR comment** with one action, 1–30 distinct
undecided IDs and the current code. These are alternatives, not three
lines to submit together. Replace the example IDs and code:

```text
triage: apply E101 E102 @0123456789ab
triage: resolve E103 @0123456789ab
triage: reject E104 E105 @0123456789ab -- the contract excludes this case
```

`apply` requests a fix. `resolve` asks triage to verify a fix that already
landed. That round never pushes, not even a ledger edit. Its record is in
the thread replies and round summary; other work waits for the next batch.
`reject` dismisses the selected
findings with one shared reason. For different reasons, instructions or
questions, reply in the individual threads instead. Triage replies under
its own name on each selected thread and links to your original comment.

Only an unblocked person with current write access can decide. Don't edit
a command, quote it, use a range or write `all`. An invalid ID, a new head
or changed decision context (even on an unselected entry) invalidates the
whole selection. If people reply before processing, only the newest
complete eligible response can win. A tie stops processing; commands are
never combined. Triage skips a confirmed read-only or blocked author, but
if it can't check a competing author's permission, it stops and reports
the lookup error instead of acting on an older command. Retry when access
data is available. If the code expires, a reply fails to publish or the
index is incomplete, review what remains and use a fresh code or reply
inline. Don't replay a consumed command. If a reply landed but the thread
still says **resolution pending**, inspect the linked evidence before
resolving it; the sweep won't repeat the fix.

**Reading the evidence.** The round summary separates two views:

- **Local verification** names the commands triage ran and their limits.
  The workspace restores trusted base versions of `.github/`, `.agents/`
  and `AGENTS.md`. A test that reads those files can exercise different
  code from CI. A denied command or missing prerequisite is not a failed
  assertion. Unexplained failures stay visible.
- **Remote checks before triage** links Harness checks, Project checks and
  SDD gates for the starting head, before the lock makes the gate fail.
  A check can be attached to the head but run on a merge. The report uses
  the job's initial repository checkout, not a later dependency checkout.
  If the log is missing or unfamiliar, the checkout is unknown. Pending,
  stale and unavailable results never count as a pass.

For example, [round 9 of #144](https://github.com/PerfectThymeTech/agentic-engineering/pull/144#issuecomment-7710654017)
reported 11 local failures. For head `325b631`, [Harness checks](https://github.com/PerfectThymeTech/agentic-engineering/actions/runs/49367256211/job/151930204269)
and [Project checks](https://github.com/PerfectThymeTech/agentic-engineering/actions/runs/49367256211/job/151930204296)
passed on **merge `131d081`**; the project job was still a placeholder.
[SDD gates](https://github.com/PerfectThymeTech/agentic-engineering/actions/runs/49367256480/job/151930204328)
failed on **head `325b631`**. None of those results verified the later
ledger push `1ac27ba` or explained all 11 failures.

To close a thread as fixed, triage cites a landed change and a relevant
passing check on that exact head or the identical patch. A local check
counts only if the restored files couldn't affect it. Otherwise, triage
needs matching remote head evidence or leaves the thread open with what
to verify on the original branch. A push doesn't inherit a previous pass.

**Finishing a blocked fix.** Follow the **handoff** link in the index.
The original thread names the decision, branch, starting revision, blocker,
proposed action, verification needed and responsible maintainer. Triage
posts one handoff per thread, decision and revision; it doesn't start a
runner, delegate the work or grant itself tools. Land the change on that
branch, then reply `triage: apply` **in that thread** for a fresh check.
A push or manual resolution alone doesn't request a recheck. If the
conversation is already resolved, expand it to reply. Triage cites the
verified fix there without resolving twice, or explains the remaining
blocker for the new decision.

**After each round.** Triage commits its fixes, and the workflow pushes them
to the PR branch with `GH_AW_AGENT_TOKEN`, after gh-aw has validated the
patch. Only that push uses the token; triage's replies, resolutions,
labels, and comments still come from `github-actions[bot]`; only gh-aw's
`Commit pushed:` link, posted with the push, appears as you. The push counts
as yours, so it starts the pull request's checks (`Foundation CI`, `SDD gates`) and
Copilot code review like any push of yours, and the merge box counts them.
Without that secret the workflow pushes with `GITHUB_TOKEN`, and in public
repositories GitHub may hold those runs for approval (`github-actions[bot]`
counts as an outside contributor); the last job then approves them when the
head is the commit that round pushed. If runs for that commit are still held
when the job ends (GitHub refused, or they appeared late), it posts a 🔔
asking you to select **Approve workflows to run** in the merge box, or to
close and reopen the pull request. In a private repository, a `GITHUB_TOKEN`
push starts no runs at all: the last job then dispatches `Foundation CI` and
`SDD gates` on the pushed commit, so its results show, and posts a 🔔
asking you to close and reopen the pull request or push a commit (the merge
box counts only the pull request's own runs) and to set the secret. If threat detection flags triage's patch,
gh-aw doesn't push it: it opens a `[review]` pull request (label
`needs-review`) into the branch instead. The round's `Applied in` replies
then describe changes that are only there, so the last job posts a 🔔
naming that pull request: merge it into the branch if the changes are
right, or close it and answer the threads again. If the Copilot CLI denied
triage a shell command or URL in the round, the `denied` job, which runs
only when threat detection passed, posts a 🔔 that names the fix for each
command or host not yet announced on the pull request
([setup](setup.md#let-review-triage-run-your-checks-and-read-sources)).
The last job also starts the
spec-conformance review again when triage added `sdd:re-review`. For
`SDD gates`, it waits for active runs on the head to finish, then reruns the
pull request's own failed or cancelled runs at most once each. The lock can
cause these runs to fail during the round, and the merge box ignores
dispatched runs. Without these reruns, a pull request whose last thread a
round resolved would stay blocked. When no person can be named for the round
(gh-aw needs a person with write access to act for), the workflow can't start
the next review for you; it comments and asks you to add `sdd:re-review`.
Rounds that the triage sweep starts act for the person who requested the
Copilot review, so they can. The same applies to starting triage after
a spec-conformance review that nobody started by hand: add `sdd:re-triage`.

**Reply limit.** One round can publish at most 30 thread replies. Triage
reserves the complete grouped selection first, then takes the oldest human
requests and fills any remaining slots with other findings. The run summary
names pending overflow. Add `sdd:re-triage` to process the next batch; the
limit never splits a grouped decision or starts another round by itself.

**Loop guards.** Triage never submits reviews. While a round runs, the
workflow holds the `sdd:review-triage` label as a lock and reruns `SDD gates`
before the agent starts, so the gate fails for the whole round. It removes the
label afterward, even when the round fails. Rounds for the same PR queue instead of overlapping. Replies, labels,
and reviews made with `GITHUB_TOKEN` don't trigger workflows, so triage's own
output never starts another round, and the pre-check skips the agent when
nothing needs action. After 3 rounds per PR, triage stops deciding on its
own and escalates threads nobody has decided yet. Your decisions still get
carried out in full: `triage: apply` (it verifies and pushes the fix, or
resolves the thread with evidence of an existing fix), `triage: reject`, and
`triage: <instructions>`. It escalates a decided thread again only when it
can't carry the decision out (for example a fix in `.github/workflows/`), and
says why. It also answers `triage: explain` questions. Add `sdd:re-triage` to
run another round by hand.

An eligible inline `triage:` reply starts a triage run. A reply in a thread also submits
a review made of only that reply (or belongs to the review you submit it
with, also an approval), and that review event starts the run. That run uses
the triage workflow from the pull request's merge commit, so a pull request
behind `main` runs an older copy, which can miss the reply. The triage sweep,
which runs from `main`, then starts triage for the reply once that run ends.

For inline replies, an escalated thread counts as decided when the newest `triage:` reply
from a person with write access after the escalation is a decision, not a
`triage: explain` question. When replies share a timestamp, the later reply
in the thread wins. A newer question supersedes an earlier decision
even if triage already applied or rejected the finding, and answering the
question doesn't change that. Triage resolves the thread once it carries out
the decision. Anyone else's **Resolve** doesn't decide the escalation:
Copilot code review, for one, resolves its own threads once a push makes them
outdated (seen on #88). `SDD gates` keeps counting such a thread as
escalated, so the check fails and `sdd:needs-input` stays set, until a person
decides it inline or through the current index. You don't
need to unresolve it first: triage carries out a `triage: apply` or
`triage: <instructions>` in a resolved thread too, and answers a
`triage: explain`. It replies there without resolving it again, and
`SDD gates` keeps failing until that reply is there (#109). A
`triage: reject <reason>` needs nothing more, since the thread is already
resolved. Your decision counts even before triage first replies in a thread:
triage carries it out instead of deciding itself.

You can still fix findings yourself (comment `@copilot ...` or use **Fix with
Copilot**). Triage acts on unresolved threads, and on resolved ones only to
carry out a person's inline or grouped decision or answer a question.

### Post-convergence CI recovery

With [automatic CI recovery](setup.md#automatic-ci-recovery) enabled, a
failed required check after a review fix can start recovery even when
review is complete. The sweep checks the actual PR, workflow, run, latest
attempt and underlying jobs. It does not rely on a completion event's
conclusion. It leaves unfinished work to automatic continuation.

1. **Retry first.** One failing platform job and its required summary are
   one incident. Retry the primary job and dependents, not an independent
   passing sibling. Retry multiple failed jobs together only if the entire
   failed set is covered. A successful retry ends the incident without an
   agent. A manual retry counts only if it actually reran the affected work.
2. **Repair only with evidence.** The same configured test or build step
   must fail twice in the same job on an assigned runner. The implementing
   agent receives one `@copilot repair CI` request with the tested revision
   and links, not raw logs. It reproduces the problem, fixes the root cause
   and adds a regression test without weakening checks. If a design change
   is needed, resolve the affected human gates before implementation resumes.
3. **Verify independently.** A push is not proof of repair. The new head
   must be attributable to a completed repair session and have fresh CI.
   After CI passes, recovery requests missing Copilot and spec reviews, one
   at a time. Active reviews and triage take priority. Old review labels,
   stale check successes and agent claims don't count. A maintainer still
   decides whether to merge.

**Read the recovery comment first.** It shows the outcome, next action,
revision, counts and available evidence. A separate mention alerts
maintainers once per distinct stop. At the next observation after 20 minutes
without a requested start or expected evidence, or two hours without
completion, inspect the queue and Actions history. Don't start a duplicate
or interrupt active work. A missing runner, uncertain write, unchanged
failure after repair and retry, no corrective push, conflicting evidence
or exhausted budget needs manual attention. If posting fails, the protected
job fails with a sanitized summary.

Before intervening, inspect the latest attempt and any active or queued
agent requests. Restore runner or permission access first. For stale merge
evidence, update the PR branch and obtain fresh PR checks. For an in-scope
regression, request a targeted fix on the PR only after confirming nothing
else is working on it. Keep tests, independent reviews and human gates
intact. Don't delete the status or tracking label to reset recovery.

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
- **Squash commit.** The template configures the PR title and body as the
  squash defaults. New SDD bodies start with `Closes #42` to close the issue,
  and end with `<!-- sdd-refs -->` on its own line followed by `Refs #42`
  after the status block, checklist and any Copilot suffix. These are inputs,
  not a guarantee about the final commit. GitHub can append `(#43)` to the
  subject and add `Co-authored-by:` trailers after the body, as happened on
  [this squash](https://github.com/PerfectThymeTech/agentic-engineering/commit/28267843420a0fa1cc3bcef6879539abef2a68ed).
  `Refs #42` is a reference line, not a Git `Key: value` trailer. Repository
  settings and [edits to the default message](https://docs.github.com/en/pull-requests/reference/pull-request-merges#merge-message-for-a-squash-merge)
  can also change the result. Preview warnings do not block merging, change
  the queue or rewrite history.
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
| `sdd:ci-tracked` | A signed CI recovery history exists. Keep the label and its status comment, even after recovery stops. |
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
| `converge_gap_passes` | Nonconverging passes across sessions since the last explicit converge decision | The converge loop |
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
| `/speckit-agentic-pr` | Create the PR or refresh its owned status and issue reference; mark it ready when all gates pass |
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

Harness fixes reach open pull requests in two ways. `SDD gates` runs its
scripts from `main`, so its fixes apply at once. Review triage, the
spec-conformance review, and the triage sweep's waiter run from the pull
request's merge commit. GitHub rebuilds that when the branch changes, but not
reliably when `main` moves (on #63 it stayed five hours old through two merges
to `main`). So after a change to one of those on `main`, **SDD conflicts** asks once to select
**Update branch** (or, while Copilot works on the pull request, to comment
`@copilot merge main into this branch`).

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
| Spec Kit version | Edit `tooling/speckit/VERSION`, or run **Spec Kit sync** from the Actions tab with a version; on the default branch it opens a PR, on another branch it commits to that branch |
| Agentic workflows (intake, reviews, triage, dashboard) | Edit `.github/workflows/<name>.md`, run `gh aw compile`, and commit the `.lock.yml` ([setup](setup.md#upgrade-gh-aw)). The triage sweep (`sdd-triage-sweep.yml`) is a plain workflow; its logic is in `tooling/ci/triage_sweep.py` |
| Labels, merge settings, ruleset | Edit `tooling/repo/`, then run `tooling/repo/setup-repo.sh` |

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Copilot didn't react to my comment | Start the comment with `@copilot`. Only people with write access can trigger the agent. Look for the 👀 reaction. |
| Checks don't run on Copilot's PR | Approve the workflow run in the PR, or turn off *Require approval for workflow runs* (see [setup](setup.md#manual-steps)). |
| Runs from a Copilot code review show *action_required* | Expected: GitHub holds runs that Copilot's reviews trigger. The *SDD triage sweep* waits up to 10 minutes for a requested review; later activity and the best-effort schedule can recover it. Check [the sweep result](setup.md#reading-sweep-results) before adding `sdd:re-triage`. |
| Triage escalates every fix with "automatic push unavailable" on a test PR | gh-aw's push tool refuses branches and pull requests that look like probes or experiments. Name test branches and titles like real work. |
| "No active feature found" | Run `/speckit-agentic-start <issue>`, or set `SPECIFY_FEATURE_DIRECTORY=specs/<feature>`. |
| The session ended mid-task (Actions sessions stop at 59 minutes, setup steps included: the `timeout-minutes` in `copilot-setup-steps.yml`), or the status block shows ⏸️ **Paused** | Comment `@copilot continue` (with `SDD_AUTO_CONTINUE=on` the sweep does it, unless a 🔔 said it stopped). The agent pushes each task as it finishes and pauses before the limit, so the next session resumes from the ticked tasks; at most the task in progress is lost. |
| The ledger looks wrong | Ask the agent to fix it with the human answers as evidence, or edit `gates.md` in the PR. The reviewers check it against the recorded answers. |
| Spec-conformance review didn't run | It runs when a PR leaves draft. Add `sdd:re-review` to run it again, and check the *SDD spec-conformance review* run in the **Actions** tab. |
| `SDD gates` counts an escalated thread that I (or Copilot) resolved | Expected: an escalated thread needs a person's decision in the thread. Expand it and reply with `triage: apply`, `triage: reject <reason>`, or `triage: <instructions>`. Triage carries out an apply or instructions there without unresolving it; the gate passes once its reply follows yours. |
| `SDD gates` says review threads are unresolved | Answer the escalated threads (`triage: apply` or `triage: reject <reason>`), or ask `triage: explain <question>` first. For threads that triage hasn't handled, add `sdd:re-triage`. |
| A 🔔 says the pull request runs an older copy of the review automation | Select **Update branch** on the pull request (or merge `main` into it). While a Copilot session works on it, comment `@copilot merge main into this branch` instead, so you don't push under the session. Until then, triage and the spec-conformance review follow the rules from before the change (#63). |
| A `triage:` reply got no response | Add `sdd:re-triage`. The reply's own run uses the triage workflow from the pull request's merge commit, so on a pull request behind `main` an older copy can skip it (#63). The triage sweep also starts triage for a reply that no triage reply followed, within minutes or by schedule (best effort). Updating the branch from `main` avoids the older copy. |
| Triage answered my `triage: explain` and nothing else happened | Expected: an explanation isn't a decision, so the thread stays escalated. Reply in the thread with `triage: apply`, `triage: reject <reason>`, or `triage: <instructions>`. |
| Triage escalates fixes it couldn't verify, or a 🔔 says it was denied a command or URL | Its agent runs unattended, so the Copilot CLI denies every shell command outside `tools.bash` in `.github/workflows/sdd-review-triage.md`, and every URL. Add your project checks' command names there (and their package ecosystem to `network.allowed`), or the hosts of the sources it should check plus `web-fetch:`, then run `gh aw compile` ([setup](setup.md#let-review-triage-run-your-checks-and-read-sources)). Answer the escalated threads as usual. |
| Triage says it couldn't finish a round | Some or all of its push and replies were rejected, usually because someone (often Copilot) pushed to the branch during the round. Threads it couldn't answer still need action. Add `sdd:re-triage` to run it again. |
| A re-run triage run fails, saying it reused or found the thread snapshot of an earlier attempt | Expected after **Re-run failed jobs**: the round would reuse an earlier attempt's threads and model tier, so the agent and the publishing job don't run. Add `sdd:re-triage` (or use **Re-run all jobs**) instead. |
| `sdd:review-triage` is stuck on the PR | A triage run was cancelled before its last job. Check the *SDD review triage* run in the **Actions** tab, remove the label, and add `sdd:re-triage`. |
| A converged PR is red and no recovery request appeared | Check the [opt-in and exact workflow policy](setup.md#automatic-ci-recovery), then the latest **Reconcile required CI** job and [manual steps](#post-convergence-ci-recovery). A missing or edited status, an unconfirmed write or unavailable history is not permission to retry. |
| The merge box stays blocked by a failed or cancelled `SDD gates` check, though a later one passed | The merge box counts only the runs from the pull request's own events (a push, review, label, or edit), not dispatched ones, and an older run failed (threads were still open) or a newer event cancelled it. Triage's last job reruns these after each round. Otherwise open the check from the merge box and select **Re-run jobs**. Rerun one at a time: two reruns cancel each other. |
| The merge box says *Changes requested* by `github-actions`, though every finding is resolved | A spec-conformance review from before it switched to **Comment** reviews still counts: later comment reviews never clear a change request, and *Dismiss stale pull request approvals* only dismisses approvals. Once its findings are resolved, a maintainer dismisses that review (**Dismiss review** on it in the **Conversation** tab). |
| An agentic workflow failed with `Repository secret(s) not set up` | The secret is missing or still holds its placeholder. Store a real token in it, as a repository secret or an organization secret shared with the repository; on GitHub Free, private repositories can't read organization secrets ([setup](setup.md#secrets-for-the-agentic-workflows)). Then add the label again or rerun the workflow. |
| An agentic workflow was skipped | `AGENTIC_WORKFLOWS` isn't `on` ([turn them on](setup.md#turn-on-the-agentic-workflows)), the person who added the label lacks write access, or, for an intake, the issue's author or a commenter isn't a collaborator (the issue has an `sdd-author-gate` comment). |
| Triage disagrees with you | Reply in the thread with your decision (`triage: ...`). A person's decision is final, and triage never rejects a person's comment on its own. |
