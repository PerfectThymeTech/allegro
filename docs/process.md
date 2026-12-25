# The development cycle

This guide describes how a feature moves from an idea to merged code in this
repository. Agents do the specification, planning, implementation, and
reviews. People make the key decisions: they answer the questions, approve the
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
| 4 | Plan and tasks | Agent | `plan.md`, `tasks.md` and [applicable evidence](#evidence-by-scope) | Both written; required designs present |
| 5 | Analyze loop | Human ↔ agent | Fixes applied in the spec, plan, or tasks | A fresh pass finds **no** findings, and a human approves (`analyze: passed`, `approval: approved`) |
| 6 | Implement and converge | Agent | Code and tests; every task checked | `/speckit-converge` reports `Converged`; tests pass |
| 7 | Review and triage | Separate agents, triage, CI; human for escalations | PR reviews, triage decisions, checks | Every review thread resolved (applied, rejected, listed as a follow-up, or decided by a human); checks green |
| 8 | Merge | Maintainer | Squash merge closes the issue | — |

`NNN` is the issue number, zero-padded to three digits. Issue #42 becomes
`specs/042-<slug>/`.

Whenever a stage waits on a person (clarify or analyze questions, the
approval, an escalated review thread or an intake's request for more
information), a 🔔 comment @mentions the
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
| Web, with the effort you choose | On the issue, choose **Assign** → **Copilot**. In the dialog, pick the repository and branch (`main`), the `sdd-developer` custom agent, **Claude Opus 5.6**, and effort **High**. Use this instead of `sdd:ready` when you want High rather than the model's default effort. |
| GitHub Mobile | Assign the issue to **Copilot** and pick the `sdd-developer` custom agent. |
| VS Code, the Copilot CLI, or the Copilot app | In a checkout, run `/speckit-agentic-start 42`. |
| Terminal | `gh agent-task create "Run /speckit-agentic-start #42" --custom-agent sdd-developer` (preview) |

The agent runs `/speckit-agentic-start`. That command reads the gate ledger
and continues from wherever the feature stands, so the same command works for
a new feature and for resuming one.

The `sdd:ready` intake assigns Claude Opus 5.6 but runs at the model's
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
**Status** table. It shows **Stage** (including the round or pass), **Tasks**
(progress), **Next** (who acts and what to do), **Changes** (scope) and
**Evidence** (track, reason and missing items). For example, `standard —
interface; missing: contract, compatibility` points to a missing design.
`none due` means nothing is missing **at this stage**, not that checks
passed or anyone approved the change. Gate details link to supporting
documents at the checked revision.

Directly below the summary, **Gate details** is expanded by default.
The **Gate**, **State** and **Notes** table shows each gate's status and loop counts.
You can collapse it without hiding the summary or the revision, checks,
artifact links and open questions below the ledger.

Follow the revision and check links to see actual results. The block shows
up to four matching check links and calls out partial or unavailable
evidence rather than copying a pass/fail snapshot. The agent pushes after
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
done criteria) and shows the full decision list. When the feature
produces diagrams, UI, or other visual output, clarify always asks at least
one question about the structure, the layout, and what a reader should see
at a glance, even when the issue describes them (it then asks you to confirm
that reading). Fill in the optional *Expected visuals or UX* field on the
feature form to give it a starting point. Each question comes
with a recommended answer. After your answers, the loop repeats with a fresh
scan and ends only when a scan finds nothing left to settle.

### What the agent decides itself

You answer the whole first clarify round. After that, the agent settles new
clarify questions, and fixes LOW and MEDIUM analyze findings, with its own
recommendation. It still asks you when:

- the choice would change the agreed scope or outcome, contradict one of your
  answers, or weaken security or privacy;
- it has no recommendation it can defend, or you haven't answered yet;
- the choice is about the structure of visual output;
- a finding is CRITICAL, HIGH or `SIZE`, or comes back after its fix; or
- the way forward is to defer a question or accept a risk.

The agent logs each decision in `gates.md`. The approval question lists them
all with a one-line reason. Approving confirms them. To overturn one, describe
the change instead, for example `@copilot Q9: use CSV instead`.

### One decision list for clarify and analyze

The agent groups equivalent choices under a stable Q number across both
loops. Each question links the requirements and findings it covers. For
example, one choice of export encoding can direct both a plan edit and
a missing test. The list separates:

1. **Ready** — answer any or all of these IDs together. Groups of five in
   clarify and ten in analyze are for display only.
2. **Blocked** — wait for the named prerequisites and a fresh check of the
   options. A reply to the prerequisite cannot also answer its dependent.
3. **Settled** — see the earlier answer, author, source revision and why it
   applies. No reply is needed. This is context, not approval.

Only an explicit human answer for this feature, a
[decision that Copilot posts](../.github/copilot-instructions.md#decisions-that-copilot-posts)
for it, or a human-approved binding technical rule can settle the same choice.
Other project documents qualify only with verified approval of the exact rule
for that scope. The agent checks original sources, premises and consequences
again after a restart. For a delegated decision, it also checks the linked
instruction again: who wrote it, that it covers this decision and that it
hasn't been revoked.
The constitution takes precedence. A quotation or issue description isn't
policy. Missing, conflicting or stale evidence goes back to a person, as
do unresolved product intent, trade-offs, high-impact decisions and exceptions.

**How to answer:**

- **Live session** (VS Code, the CLI, or the Copilot app): reply in chat
  using the displayed presentation ID and question IDs.
- **Cloud agent** (issue assignment, `@copilot`, or an intake workflow): cloud
  sessions can't pause for input. The agent writes the round's questions to
  `specs/<feature>/questions.md`, summarizes ready questions and links
  the full list in the PR status block, sets `awaiting: human`, and
  stops. The PR and issue get the
  `sdd:needs-input` label. Answer with **one** pull request comment:

  ```text
  @copilot P42 Q1: B, Q2: yes, Q3: 15 minutes
  ```

  The comment starts a new agent session on the same branch. That session
  runs without the custom agent but follows the same rules
  (`.github/copilot-instructions.md`): it integrates the
  valid answers and keeps omitted or ambiguous items open. You can reply
  again without repeating settled answers. Copy the presentation ID (here
  `P42`) from the list. If the options change, use the new list's ID; a
  late or ambiguous reply is surfaced rather than applied to new options.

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

### Evidence by scope

Describe the behavior and what it affects, not a preferred track. The
agent records the expected outcome, source and impact facts in one
`sdd-scope` JSON block in `spec.md`. Before writing the plan it checks
the lightest track those facts justify. Neither a bug label nor a small
diff proves low risk.

- **Lightweight** restores one documented requirement internally, with
  unchanged intent and no other impact. For example, a counter returns
  two for the same ID twice in one batch instead of one. Cite the exact
  approved spec requirement (such as `specs/001-count/spec.md#FR-001`),
  its full commit SHA and why it applies. A versioned manual or contract
  is a valid requirement link too, but its authority is self-asserted, so
  without independent binding proof it selects at least standard. Keep
  the short spec, justified plan (technology, rejected
  alternatives and checks), tasks and ledger, plus applicable checklists
  and questions. Don't create research, a model, quickstart, contracts
  or diagrams, or ask questions just to fill them.
- **Standard** keeps `research.md`, `data-model.md` and `quickstart.md`.
  Add **all** applicable evidence. Keyboard navigation needs a human visual
  decision, flow, layout, reading order and accessible use. Its diagram
  and index entry stay required unless the human's recorded
  `Diagram decision:` in the spec is `not required`. An optional
  field in a shared result still needs a populated contract in `contracts/`
  and caller compatibility. Data changes need integrity and transition
  rules. Changed intent needs revised requirements and acceptance scenarios.
- **High-risk** adds impact, rollout, success and failure checks, and
  rollback or recovery to the standard plan for access, security or privacy
  boundary changes, breaking contracts, destructive writes or irreversible
  changes. Overwriting stored counts irreversibly needs both the data
  design and a recovery plan, even if it began as the internal repair.

To inspect the decision locally, substitute your feature directory:

```sh
g=.specify/extensions/agentic/scripts/python/gates.py
d=specs/042-photo-albums
python3 "$g" status --feature-dir "$d" --format json
python3 "$g" check --feature-dir "$d" --require any
```

Use `evidence.required` and `evidence.omitted` to plan, not just `missing`.
The plan records the track, reason and required items. `check --require any`
checks claimed stages; `--through plan` also checks what's needed to finish
planning. These checks validate structure and history, not the meaning of
a test or the authority of a citation. Agents and reviewers compare the
source and actual diff. Unknown impacts retain all plausible obligations;
clarify disputed intent. No track waives human decisions, CI, convergence,
independent reviews, queue checks or human merge.

> **Allegro:** these tracks decide which files a feature needs. The tracks in
> Constitution X (Compact, Standard, Enhanced) decide how deep the analysis
> goes and who reviews the design. Both apply. For example, a Compact change
> that isn't a repair still needs the Standard files; keep them short.

### Verifiable tasks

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

For repairs, the first task names the requirement anchor, test ID
(`path/to/test.py::case`), expected failure and fix task. The fix task
says `Fix` or `Restore` for the same anchor and `rerun` before the same
complete test ID; a guide-only task that repeats them doesn't count. Run that test
before the fix, after it and on the final code. Record `reproduction`
then `regression` with `gates.py log` in the repair ledger: same requirement,
test and expected outcome, checked revision, actual result and fail/pass.
An unrelated failure or a stale pass doesn't count. The whole reproducer
file is pinned, not just the named case. Even adding an unrelated test to
that file invalidates the earlier failure. Isolate the reproducer in a
stable file from the start, or rerun the changed module against the
original behavior, record a fresh failure, then verify the matching pass.
Both the working copy and staged file must match the checked module.

### When scope changes

On resume, before adding or starting follow-ups and before completion,
the agent compares the issue, authority and approved design with the full
diff, including uncommitted work. It logs the comparison and why any gates
reopen. `SDD gates` uses the PR's approval history even in the merge queue.
The queue checks each member's proof against its own head and validates
the combined checkout separately. It repeats the merge of each entry in the
live queue prefix onto the event base and requires exactly the same files.
A branch behind its base passes if it merges cleanly, even when both changed
the same file. A conflict, unexplained tree change or missing member blocks
the check: refresh the branch and its evidence on the updated base rather
than treating a queue squash as the approved head.
An approval predating scope records needs a verified ledger reassessment,
not edits to an unchanged design. It keeps at least standard evidence.
If it was reset before reassessment, retain every plausible obligation
(including repair, interface and high-risk evidence) until its original
scope is verified. Compare that grant's design and the actual changes and
commit a `reassessment` for its approval SHA with the checked snapshot.
Reapproval alone cannot supply the missing facts or erase earlier impacts.
Missing history or a deleted scope record is not permission to downgrade.

Changed or unverifiable scope reopens clarification and all later gates.
A changed plan or loss of an approved list-wide constraint reopens tasks
onward. Removing or rewording an individual approved task (including its
indented lines) reopens analysis onward. Check every transition and the
working design. Keep the strongest outstanding reset: for example, a task
edit followed by a spec change still needs clarification, even if analysis
was reopened. Record the reset with or after the relevant edit. Each reset
clears approval and invalidates affected implementation and convergence.
Get fresh human approval before resuming work. Retain every prior evidence
obligation even if the diff shrinks. Ticks and genuinely in-scope additions
alone don't reopen gates or repeat settled questions.

After generating or regenerating tasks, the agent measures the whole plan
without asking a question. `[P]` means tasks can run in parallel, not that
each delivers a usable feature. The standalone `/speckit-github-taskstoissues`
command converts tasks to issues; neither generation nor analysis invokes it.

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
Before grouping, the agent records the scanned revision, pass and all
finding IDs, including overflow. Each needs a disposition and original
source link, even when one verified answer covers several findings.
A missing or mismatched entry stops the pass. A new finding needs its own
check even if its ID appeared before. An unresolved choice looks like this:

```text
Question: How should we resolve FR-007 having no implementing task? (C1, HIGH)
Recommended: Option A: add task T019 to implement the export endpoint in phase 3.
| A | Add task T019 ... | B | Drop FR-007 from scope ... | Short | Your own resolution |
```

Each fix is applied where the problem originates: the spec, plan, or
tasks. Analysis repeats until a fresh pass reports no unresolved findings.
A citation never proves a fix worked. If a fix fails, the agent asks for
a different resolution. CRITICAL
and HIGH findings must be fixed. Except for the `SIZE` choice below,
you can accept a MEDIUM or LOW finding as a
known risk with `accept Q3: <reason>`; name the specific finding if Q3
covers several. The agent records and rechecks the reason, scope and
severity in `gates.md`.
When an answer changes the plan or the tasks, the questions still open about
the old version are marked superseded and analysis starts over on the new
one, so you're never asked about a task list that no longer exists. Open
analyze questions are superseded on task regeneration even if the ledger
already shows `analyze: pending` from a previous regeneration. This retires
stale prompts, not independent decisions. To replace an answer, explicitly
identify the original choice and source and give the new answer. On a
replacement or changed premise the agent retains the history and rechecks
only affected choices and their dependents. A material spec change goes
back through clarification before planning.

The loop ends with a separate approval question for the exact clean design and
the [agent's decisions](#what-the-agent-decides-itself).
Answer `@copilot approve` (or choose that prompt's approval option using
its actual ID) to start implementation, or describe the
changes you want. On GitHub.com, choose **Claude Opus 5.6** and **High** in the
comment box's model picker before you send the approval, so implementation
runs at high effort. The 🔔 notification for the approval says so too.

### When a feature looks too large to review

Every analysis pass measures completed and open work. **More than 40 tasks,
more than four nonempty user-story phases, or more than 15 tasks in any
phase** produces one advisory `SIZE` finding, even if several limits are
exceeded. These limits are fixed. A phase covering two stories counts once.
Shared work such as setup counts toward total and largest phase, not story
phases. Descriptive verification, documentation, integration and
remediation phases count as shared too. A phase whose `##` heading names
neither a story nor shared work, but that holds `### US1`-style headings
or `[USn]` tasks, stops measurement with a diagnostic: name the story in
the `##` heading instead. A plan at 40/4/15 gets no size question.

For example, a report export plan has **41 tasks, four story phases and
15 tasks in the largest phase (CSV)**. Only the total exceeds its limit.
The choices are **A: Split**, **B: Keep one PR with #176 checkpoints** or
**C: Trim scope**. Answer with the displayed presentation and question IDs,
for example `@copilot P42 Q3: B`.

The proposal links the parent issue and pinned specification once. Here,
decision D1 in that version defines which selected rows to export.

| Parallel group | Proposed issue and scope | Requirement and owned criterion | Needs | Integration check |
| --- | --- | --- | --- | --- |
| 1 | A: Export selected rows as CSV | FR-001 / AC1: a reader opens the CSV | None | Compare CSV row IDs with D1's selection |
| 1 | B: Export selected rows as a spreadsheet | FR-002 / AC2: a reader opens the workbook | None | Compare worksheet row IDs with D1's selection |
| 2 | C: Download both formats together | FR-003 / AC3: one download contains both files | A and B | AC4: open both files and verify identical row IDs for the same selection |

A and B must each work and merge in either order. C waits for both.
Every original criterion needs an owner or an integration check. Removing
C's check leaves AC4 uncovered. The agent explains gaps or unsafe dependencies
and proposes a correction rather than recommending an incomplete split.

- **Split:** The agent stops with a commit permalink to the proposal. A
  maintainer opens each accepted issue, links that same source for shared
  decisions and closes the draft without merging or closing the parent as
  delivered. Each issue follows normal SDD with its own spec, branch and PR.
- **Keep:** The agent verifies bounded sessions and per-task pushes on a
  fresh pass. Going from 41 to 42 tasks alone doesn't repeat the question.
  The agent shows current counts and cites the original answer. A newly
  exceeded limit (say, 16 tasks in CSV) or a material change such as B
  depending on A reopens it. Missing evidence requires confirmation.
- **Trim:** Specify what to remove. The agent revises the spec, reopens
  affected gates, regenerates the plan and tasks, and measures again.

No choice creates or assigns issues, waives a constitution conflict, or
replaces separate implementation approval, independent review or human merge.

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
continuation wait** can check that PR for up to 20 minutes without
blocking review. It asks the sweep to check again after completion, even
when project CI has another name or fails. If the wait times out or
verification fails, check the [recovery steps](setup.md#automatic-continuation)
before requesting a manual resume.

Once all tasks are checked, `/speckit-converge` verifies the original
approval and checks the time budget before each pass.

- **First pass:** Compare the implementation and tests with every requirement,
  acceptance and success criterion, plan decision, original and follow-up
  task, and applicable constitutional rule.
- **After a repair:** Recheck open gaps, changed inputs (including reversions),
  direct and indirect dependents, affected tests and likely regressions.
  A shared change stays focused if every affected use is known and limited.
  A missing baseline, broad change or uncertain impact requires a full pass.
  Proven bookkeeping alone doesn't widen the check or clear pending work.
- **Before `Converged`:** A clean focused pass always leads to a fresh full
  comparison, even across a pause. Any full pass can finish if it covers the
  whole feature on unchanged final inputs, all tasks are complete, no gaps
  remain and every applicable test and linter passes. Missing evidence
  keeps verification open. Local checks don't replace required CI.

Before marking implementation done, `gates.py check --through implementation`
checks the current scope and all due repair evidence. It does not require
proof from a future pass. On an eligible full pass, record the final
comparison using `gates.py log` with one argument, `final-reassessment`
followed by a space and JSON containing `type` (`full`), `changes`
(the actual comparison and evidence reference) and `request` (the pass's
unchanged `convergence.py` assess request). The logger and later checks
recompute the assessment from it and reject a pass that isn't an eligible
full pass with complete coverage, no repairs and every check `success`, or
whose snapshot doesn't match this feature, the active approval, the next
pass number, the current spec, plan, tasks and constitution, every task
and defined FR and SC key, and committed code identical to the code checked
now. Recorded check results remain the agent's observations; hosted runs
aren't re-queried. The logger binds the proof to the active approval, next
pass number and checked code snapshot. Run
`gates.py check --through completion` before declaring convergence.
Every track needs that proof at merge. A focused pass or an initial scope
record cannot substitute. You converge once: fixes made afterwards in review
don't invalidate the proof. A changed spec, plan, task list, approval or
constitution does, and so does a tested commit that left the history.

The report starts with the pass type and reason, compared revisions and
inputs, what was rechecked or omitted, resolved and open gaps with task IDs,
and the next action. Findings and check results follow. Earlier results are
context, not proof. Ledger history records the pass and links to any detailed
evidence in feature research or the pull request, never in `tasks.md`.

If the same outcome fails again, the agent reopens only the matching
task's checkbox, resumes its original phase and checks it again after
verifying the repair. Only genuinely new in-scope gaps get new IDs in a
new phase. A clean pass leaves `tasks.md` untouched. Changes to approved
intent reopen the affected human gates before more work starts.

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
Locally, it marks the pull request ready for review. In a cloud session, a
maintainer does it: `SDD gates` posts a 🔔 when every gate passes, and
**Ready for review** is one tap in GitHub Mobile.

## 8. Review by separate agents, then automated triage

Moving the pull request out of draft requests review. The final checks,
findings, queue validation and the human merge decision still apply.

1. **Spec-conformance review.** The agentic workflow reads the feature directory
   and the constitution. It posts one review with a requirement → code → test
   table, and labels the PR `sdd:spec-conformant` or
   `sdd:spec-changes-requested`. If a review requests changes without any
   inline comment, the workflow opens one thread on the first changed file with
   the findings that link no open thread, so they block the merge and reach
   triage like any other. It also requests Copilot code review if no request is
   pending and Copilot hasn't reviewed the pull request yet.
2. **Copilot code review.** It reviews code quality, bugs, and security using
   `REVIEW.md` and the repository instructions. When rulesets are available,
   the ruleset requests it when the pull request becomes ready, not on later
   pushes ([setup](setup.md#copilot-review-only-at-checkpoints)).
   After a triage round whose own push changed reviewable files, the workflow
   requests one review if the head still needs it. A round that only updated
   the ledger, or whose head someone else moved, requests nothing. While a
   Copilot change request is outstanding, it requests only after the head
   provably changed reviewable files since the commit it reviewed; that
   request doesn't clear the change request. The workflow stops once two
   Copilot reviews completed since the pull request became ready. People can
   always request another review.
3. **Checks.** On a pull request that isn't a draft, `SDD gates` requires
   every gate passed, every task checked, no open questions, every review
   thread resolved, and no triage in progress. A feature pull request also
   needs a completed Copilot code review that covers its content; merges of
   the base branch and the ledger's counters, date and new History lines
   don't need another one. The requirement ends when two reviews completed
   since the pull request last became ready: the check then lists the files
   that changed since the last one, and you decide whether to request another.
   Returning the pull request to draft starts the count again. A Copilot review that requests changes
   blocks until Copilot approves or a person dismisses it; a later review that
   only reports an error doesn't count, and doesn't remove earlier coverage.
   `Foundation CI` runs the harness tests and
   Allegro's application checks.

> **Allegro:** Constitution XIV requires an independent recheck of material
> changes. When `SDD gates` only lists the files changed since the last
> Copilot review, request another review if one of those changes is material.

### Automated review triage

Every submitted review starts the **SDD review triage** agentic workflow.
This covers people and the spec-conformance review (which starts triage
itself when it finishes, because reviews posted with `GITHUB_TOKEN` don't
trigger workflows). Copilot code review is the exception: GitHub holds the
runs that Copilot's review events trigger for approval (they show as
*action_required* with no jobs, and can't be approved), so the **SDD triage
sweep** starts triage for it. The sweep is a plain workflow with no AI. When
a Copilot review is requested, it checks about every 20 seconds for up to 10
minutes and then starts triage if the review left findings. It has no
schedule: if a review takes longer, add `sdd:re-triage` or
[run the sweep by hand](setup.md#copilot-code-reviews-and-the-triage-sweep).

The sweep acts for whoever requested the Copilot review (or the author or an
assignee with write access). Add `sdd:re-triage` to start triage right away.
A deterministic pre-check runs first
and starts the agent only when an unresolved thread has no triage reply yet,
or a writer's `triage: ...` instruction still needs action, including a
reject in a resolved thread. Only a later triage reply that
[links that exact decision](#how-a-decision-reaches-its-finding) and
records its outcome carries it out; when a round started doesn't matter.
The pre-check runs `triage_sweep.py --precheck` from the default branch, and the same check
runs again after the workflow takes the lock. If no work
remains, the round ends without running the agent. Triage takes each
unresolved thread and decides, using the
rubric in [`.github/agents/review-triager.agent.md`](../.github/agents/review-triager.agent.md):

| Decision | When | What happens |
| --- | --- | --- |
| ✅ **Apply** | The comment names a concrete defect, and the fix stays inside the approved spec, plan, and constitution | Triage commits the fix to the PR branch, replies with the commit, and resolves the thread |
| ❎ **Reject** | Agent reviewers only. The comment is outdated, misreads the code, contradicts the references, or is a style preference | Triage replies with evidence (file and line) and resolves the thread |
| 📌 **Follow up** | After triage's two batches of fixes, an agent reviewer's finding is minor: no wrong result (including a wrong merge or review decision), security hole, or broken main flow. If triage isn't sure, it escalates | Reply with a short reason, thread resolved; the round summary lists what remains |
| 🙋 **Escalate** | Accepting would change requirements, scope, plan decisions, the constitution, or security posture; the comment is ambiguous; or a person wrote it and triage disagrees | The thread stays open with options and a recommendation; the PR gets `sdd:needs-input` |

The references are the constitution plus the feature's spec, plan, and
tasks. For `sdd:exempt` PRs, they are `docs/process.md`, the repository
instructions, and `REVIEW.md`. Each round ends with one summary comment that
lists every decision. In feature PRs, the round is also counted in `gates.md`
(`review_rounds`). After fixing spec-conformance findings, triage adds
`sdd:re-review` so that review runs again.

**Model tiers.** Each round runs on one of two model settings (the same
review model at medium or high effort), chosen by fixed rules
before the agent starts ([setup](setup.md#models-per-agent)). A round of up
to 3 short Copilot code review threads without replies, in round 1, with
nothing security-relevant (the harness, CI, agent instructions, repository
settings, dependency manifests, or a comment about security), runs on the
**cheap** tier. Everything else runs on the **strong** tier, in particular
every round that carries out or answers your `triage:` reply, and round 2 and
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

**Answering an escalation.** The 🔔 notice shows the original reviewer
and status beside each thread link. Follow the link and reply in that
thread; a PR comment decides nothing. Only an unblocked person with current
write access can decide, and the notice doesn't count as a decision. Leave
a thread marked **No reply needed** alone: its decision is already recorded
or waiting on triage. For a blocked fix, reply `triage: apply` after the fix
lands. If the notice shows only a count, open the PR's escalated
conversations. Reply with one of these:

```text
triage: apply
triage: reject <reason>
triage: <instructions>
triage: explain <question>
```

Triage carries out your decision when it can verify the result. A
`triage: reject` is final: triage may state a doubt in its reply, but it
resolves the thread. Resolving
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

**Finishing a blocked fix.** Open the thread from the notice. The original
thread names the decision, branch, starting revision, blocker, proposed action,
verification needed and responsible maintainer. Triage posts one handoff per
thread, decision and revision; it doesn't start a runner, delegate the work or
grant itself tools. Land the change on that branch, then reply `triage: apply`
**in that thread** for a fresh check. A push or manual resolution alone doesn't
request a recheck. If the conversation is already resolved, expand it to reply.
Triage cites the verified fix there without resolving twice, or explains the
remaining blocker for the new decision.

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
A separate `request_review` job requests one Copilot review after a round that
pushed, [if the head still needs one](#8-review-by-separate-agents-then-automated-triage).
The last job starts the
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

**Reply limit.** One round can publish at most 30 thread replies. Triage takes
the oldest human requests first and fills any remaining slots with other
findings. The run summary names pending overflow. Add `sdd:re-triage` to
process the next batch; the limit never starts another round by itself.

**Loop guards.** Triage never submits reviews. While a round runs, the
workflow holds the `sdd:review-triage` label as a lock, and `SDD gates`
fails while it's set. A round that can't start its agent although a thread
needs action fails. Cleanup removes the lock even then. Rounds for the same
PR queue instead of overlapping. Replies, labels,
and reviews made with `GITHUB_TOKEN` don't trigger workflows, so triage's own
output never starts another round, and the pre-check skips the agent when
nothing needs action. After two rounds per PR, triage makes no more fixes on its
own. It records minor agent findings as follow-ups and escalates other threads
nobody has decided yet. Your decisions still get
carried out in full: `triage: apply` (it verifies and pushes the fix, or
resolves the thread with evidence of an existing fix), `triage: reject`, and
`triage: <instructions>`. A rejection is final. Triage escalates any other
decided thread again only when it can't carry the decision out (for example a
fix in `.github/workflows/`), and says why. It also answers `triage: explain` questions. Add `sdd:re-triage` to
run another round by hand.

An eligible inline `triage:` reply starts a triage run. A reply in a thread also submits
a review made of only that reply (or belongs to the review you submit it
with, also an approval), and that review event starts the run. That run uses
the triage workflow from the pull request's merge commit, so a pull request
behind `main` runs an older copy, which can miss the reply. If triage doesn't
start, add `sdd:re-triage`.

An escalated thread counts as decided when the newest `triage:` reply from a
person with write access after the escalation is a decision, not a
`triage: explain` question. When replies share a timestamp, the later reply in the
thread wins. A newer question supersedes an earlier decision even if triage
already applied or rejected the finding, and answering the question doesn't
change that. Triage resolves the thread once it carries out the decision.
Anyone else's **Resolve** doesn't decide the escalation and isn't proof that it
was carried out: usually, Copilot code review resolved its own thread because a
re-review found the comment addressed, outdated or not (seen on #88).
`SDD gates` keeps counting the thread as escalated, so the check fails and
`sdd:needs-input` stays set, until a person decides it in the thread. You don't
need to unresolve it first: triage carries out a decision in a resolved thread
too, and answers a `triage: explain`. It replies there without resolving it
again, and `SDD gates` keeps failing until that linked reply is there (#109).
That includes `triage: reject <reason>`: the resolution isn't evidence, so
triage posts a linked `Not applied: <reason>` reply (#283). Your decision
counts even before triage first replies in a thread: triage carries it out
instead of deciding itself.

### How a decision reaches its finding

Every SDD check decides each review finding with one shared rule,
`finding_state` in `tooling/ci/triage_sweep.py`, run from the trusted
default-branch harness. `SDD gates`, the sweep, the triage pre-check, the
locked snapshot and publication all call it and agree on each finding
([contract](https://github.com/PerfectThymeTech/agentic-engineering/blob/v2.0.0/specs/283-direct-review-decisions/contracts/decision-rule.md)):

| State | Meaning | Who acts |
| --- | --- | --- |
| **Needs a human** | Escalated, handed off, edited after its outcome, legacy, conflicting, or linked without the evidence a decision other than `apply` requires (unproven) | A person decides, in the thread |
| **Needs follow-through** | A valid decision that no trusted triage reply has linked with its outcome yet. An `apply` that a reply links without a verified fix stays here with the same decision | Triage (the sweep dispatches it) |
| **Handled** | A later trusted triage reply links that exact decision and carries the evidence its action requires | Nobody |

A decision is linked, not inferred. Each triage reply that acts on finding
`E<root>` names the decision it carried out in a link line,
`Decision E<root>: [decision](<pr>#discussion_r<id>)`. Publication refuses a reply without a link
line, or one that links a different decision. The time a round started, thread
resolution and a marker never decide a finding, and a request to apply isn't
proof of a fix. Publication re-reads the decision and head before it writes: a
newer, edited or superseded decision stays pending, and a repeated delivery
finds the decision already linked with its outcome and writes nothing. A linked
`apply` reply without a verified fix isn't an outcome: the same decision stays
pending and nobody decides again: a later round can still publish the fix.

**Example.** Copilot finds a missing null check in `E901`, and
triage escalates it (needs a human). You reply `triage: apply` in the
thread (needs follow-through). Triage pushes the fix and replies:

```text
Applied in `fix(parser): handle null values`.
Evidence: passed on matching patch: parser unit tests
Decision E901: [decision](https://github.com/o/r/pull/7#discussion_r905)
```

E901 is handled. A second reply of yours, posted while the round ran,
is newer than the one it links, so it stays pending for the next round.

**Escalations, invalidated replies and open threads.** An escalated
finding with no decision clears only when a later trusted triage reply
carries an explicit ``Decision E<root>: none`` line: a reply without a
link line is legacy and leaves it with a person. An edited or minimized
triage reply is no evidence: a finding without a decision whose only
reply was edited stays pending for triage. Every reader also checks that
each finding belongs to the pull request it reads. When a verified
outcome is posted but its thread is still open, the **Count review
threads** summary lists the thread for you to resolve, and the gate keeps
blocking until you do. Triage doesn't repeat the reply or close the
thread itself:

```text
- [E901](https://github.com/o/r/pull/7#discussion_r901) · outcome posted ([reply](https://github.com/o/r/pull/7#discussion_r906)): resolve the thread; triage won't repeat the reply.
```

**Legacy example.** `E801` was escalated and answered with `triage: apply`
before link lines existed, and triage replied without one. Only two lines count
as links to an old decision: the link line above and the handoff receipt, both
naming a reply in the thread. The reply's kind, its timing and a resolved
thread don't. So E801 stays blocking (needs a human, `legacy`). The **Count
review threads** step summary in `SDD gates` lists it under **Review findings
that need a person** with a link and one action:

```text
- [E801](https://github.com/o/r/pull/7#discussion_r801) · needs a human (legacy): reply `triage: <decision>` in the thread.
```

Reply `triage: apply` (or another decision) in that thread. The next triage
reply links that fresh decision, and only E801 changes. Nothing is
grandfathered and you don't need to replay the PR.

**What #283 removed.** Earlier, every reader worked out when each triage
round started from two histories of the `sdd:review-triage` label and
attributed decisions to rounds. The two histories disagreed (12 vs 19
round starts on #185, 26 vs 27 on #251), so answered findings stayed
blocked. That inference is gone, with no fallback or switch:

| Removed | Where | GitHub API read it made |
| --- | --- | --- |
| `lock_times`, `decisive_boundaries`, round logic in `awaited_decision` and `pending_escalation`, `blocked_fix`, `verified_recheck` and their `locks` parameters | `tooling/ci/triage_sweep.py` | — |
| `LABELS_QUERY` and the "missing round start" and "round starts disagree" checks | `tooling/ci/triage_sweep.py` | GraphQL `timelineItems` label events |
| Round starts from the REST timeline's `labeled` events | `tooling/ci/triage_sweep.py` | None now; the REST timeline is still read for comments |
| `edited >= max(locks)` | `validate_live_decisions` | — |
| The JavaScript pre-check rule (`starts`, `labelsQuery`, `check`, `groupSource`, `groupCompleted`) | `.github/workflows/sdd-review-triage.md` | GraphQL label `timelineItems` and the issue timeline |
| The snapshot's rule copy (`locks_q`, `round_start`, boundaries, corroboration) | `.github/workflows/sdd-review-triage.md` | GraphQL label `timelineItems` and the issue timeline |

The live `sdd:review-triage` label stays as the round's lock and is still
removed during cleanup. `round_started_since` stays in the sweep to avoid
dispatching triage twice; it doesn't attribute decisions.

You can still fix findings yourself (comment `@copilot ...` or use **Fix with
Copilot**). Triage acts on unresolved threads, and on resolved ones only to
carry out a person's decision or answer a question.

### Comparing review history

`SDD gates` counts merge blockers, not just work for the agent. An
escalation waiting on a person can block while triage has nothing to do.
If the checks disagree about a pending instruction, look for `Review history:`
in **Count review threads**, **Find review threads that need triage** and,
if the round started, **Write the review threads for the agent**. All three
run the same [decision rule](#how-a-decision-reaches-its-finding).

1. Compare `reader`, `revision` (the selected script or workflow SHA) and
   `head` (the PR commit). Check the UTC `started` and `finished` times:
   a decision or triage reply can arrive between reads without a new
   commit.
2. Compare `timeline` (`pages` and `events`) across runs. `labels` always
   reads `removed`: no reader requests lock history to decide a finding,
   so the number of lock events can't change a result.
3. Check `coverage` and `reason`. For a finding that still differs, open
   its thread and find the newest decision and the triage reply after it.
   The finding is handled only if that reply links the same decision and
   carries its evidence.

**Review history incomplete** means the check couldn't establish the
result. Check access to the timeline, review comments and decision authors'
repository permissions. Restore missing access or wait for the PR head to
stabilize, then refresh the affected check. Don't request another triage
round to repair a missing read. If the conflict persists, report the first
difference using the diagnostic fields above, not raw comments or API data.

### When CI fails after convergence

Rerun the failed jobs once. If the same build or test step fails again,
comment `@copilot repair CI` with links to the failed jobs. The implementing
agent reproduces the failure, adds a regression test and fixes the root
cause without weakening checks. If the approved design must change, it stops
for the affected human gates. The new head then needs fresh CI, but no new
converge pass.

## 9. Merge

Merging is a human decision. When every review thread is resolved and the
checks are green, a maintainer selects **Merge when ready**. Agents never
merge, enable auto-merge, or add a pull request to the merge queue, unless a
maintainer's standing instruction covers merging
([the rules](../.github/copilot-instructions.md#decisions-that-copilot-posts)).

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
| `sdd:re-triage` | Ask the review triage to run another round |
| `sdd:spec-conformant`, `sdd:spec-changes-requested` | Spec-conformance verdict |
| `sdd:exempt` | The PR doesn't change product behavior (documentation, CI, dependencies, or the harness in `.github/` and `tooling/`), so no spec is required |
| `constitution` | The PR amends the constitution |
| `assess:*` | Idea assessment: `assess:idea`, triage, phase, and outcome labels ([list](assessment.md#labels)). Assessments use `sdd:needs-input` too. |

## The gate ledger

`specs/<feature>/gates.md` is the single source of truth for progress. Its
front matter records each gate, and its history lists agent decisions. Agents
update the ledger with `gates.py` and never approve on the human's behalf.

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
| `/speckit-github-taskstoissues` | Convert existing tasks to GitHub issues separately from `SIZE` analysis |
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
- **SDD conflicts** mentions the requester and maintainers once per pull
  request and head commit. For Copilot's pull request, comment `@copilot
  merge main into this branch and resolve the conflicts`; for your own,
  merge `main` or select **Resolve conflicts**. Substitute the actual base
  branch if it isn't `main`.

**Missing notice?** A feature push checks open, non-draft pull requests
from this repository whose current head or base matches the branch exactly.
A renamed branch's old push won't follow it, and reopening a pull request
doesn't trigger a scan or reset the notice for that head. A default-branch
push checks all bases. If a push was skipped, a queue filled up, an old branch
missed the workflow, or a scan failed with unknown results, don't wait for CI:
choose
**Actions → SDD conflicts → Run workflow** on the default branch. This single
workflow checks all eligible pull requests and runs freshness independently.
Verify both jobs succeeded. See
[scan routes, queue limits and rollback](setup.md#conflict-scans-and-recovery).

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
| Runs from a Copilot code review show *action_required* | Expected: GitHub holds runs that Copilot's reviews trigger. The *SDD triage sweep* waits up to 10 minutes for a requested review and then starts triage. If the review took longer, add `sdd:re-triage` or [run the sweep by hand](setup.md#copilot-code-reviews-and-the-triage-sweep). |
| Triage escalates every fix with "automatic push unavailable" on a test PR | gh-aw's push tool refuses branches and pull requests that look like probes or experiments. Name test branches and titles like real work. |
| "No active feature found" | Run `/speckit-agentic-start <issue>`, or set `SPECIFY_FEATURE_DIRECTORY=specs/<feature>`. |
| The session ended mid-task (Actions sessions stop at 59 minutes, setup steps included: the `timeout-minutes` in `copilot-setup-steps.yml`), or the status block shows ⏸️ **Paused** | Comment `@copilot continue` (with `SDD_AUTO_CONTINUE=on` the sweep does it, unless a 🔔 said it stopped). The agent pushes each task as it finishes and pauses before the limit, so the next session resumes from the ticked tasks; at most the task in progress is lost. |
| The ledger looks wrong | Ask the agent to fix it with the human answers as evidence, or edit `gates.md` in the PR. The reviewers check it against the recorded answers. |
| Spec-conformance review didn't run | It runs when a PR leaves draft. Add `sdd:re-review` to run it again, and check the *SDD spec-conformance review* run in the **Actions** tab. |
| `Review history incomplete`, or gates and triage disagree | [Compare the reads](#comparing-review-history) and open the finding's thread. Restore access and refresh the check on a stable PR head before acting on counts. |
| `SDD gates` counts an escalated thread that I (or Copilot) resolved | Resolving a conversation isn't a decision. If still undecided, expand the thread and reply with `triage: apply`, `triage: reject <reason>`, or `triage: <instructions>`. Triage carries out an apply or instructions there without unresolving it; the thread still blocks until triage acknowledges the decision. |
| `SDD gates` says *Copilot code review required* | The last completed review doesn't cover the files it names. If no review is running, select 🔄 next to Copilot under **Reviewers**. The triage sweep refreshes the check when a requested review finishes within 10 minutes. After a slower review, a dismissed change request, or with `AGENTIC_WORKFLOWS` off, rerun `SDD gates` yourself. If it says the workflow didn't load the reviews, update the branch from `main`. |
| `SDD gates` says review threads are unresolved | Answer the escalated threads (`triage: apply` or `triage: reject <reason>`), or ask `triage: explain <question>` first. For threads that triage hasn't handled, add `sdd:re-triage`. |
| A 🔔 says the pull request runs an older copy of the review automation | Select **Update branch** on the pull request (or merge `main` into it). While a Copilot session works on it, comment `@copilot merge main into this branch` instead, so you don't push under the session. Until then, triage and the spec-conformance review follow the rules from before the change (#63). |
| A `triage:` reply got no response | Add `sdd:re-triage`. The reply's own run uses the triage workflow from the pull request's merge commit, so on a pull request behind `main` an older copy can skip it (#63). Updating the branch from `main` avoids the older copy. |
| Triage answered my `triage: explain` and nothing else happened | Expected: an explanation isn't a decision, so the thread stays escalated. Reply in the thread with `triage: apply`, `triage: reject <reason>`, or `triage: <instructions>`. |
| Triage escalates fixes it couldn't verify, or a 🔔 says it was denied a command or URL | Its agent runs unattended, so the Copilot CLI denies every shell command outside `tools.bash` in `.github/workflows/sdd-review-triage.md`, and every URL. Add your project checks' command names there (and their package ecosystem to `network.allowed`), or the hosts of the sources it should check plus `web-fetch:`, then run `gh aw compile` ([setup](setup.md#let-review-triage-run-your-checks-and-read-sources)). Answer the escalated threads as usual. |
| Triage says it couldn't finish a round | Inspect the failed step and which replies were published. For [incomplete review history](#comparing-review-history), restore the missing evidence first. If a concurrent push prevented publication and verified work remains, add `sdd:re-triage`. |
| A re-run triage run fails, saying it reused or found the thread snapshot of an earlier attempt | Expected after **Re-run failed jobs**: the round would reuse an earlier attempt's threads and model tier, so the agent and the publishing job don't run. Add `sdd:re-triage` (or use **Re-run all jobs**) instead. |
| `sdd:review-triage` is stuck on the PR | A triage run was cancelled before its last job. Check the *SDD review triage* run in the **Actions** tab, remove the label, and add `sdd:re-triage`. |
| The merge box stays blocked by a failed or cancelled `SDD gates` check, though a later one passed | The merge box counts only the runs from the pull request's own events (a push, review, label, or edit), not dispatched ones, and an older run failed (threads were still open) or a newer event cancelled it. Triage's last job reruns these after each round. Otherwise open the check from the merge box and select **Re-run jobs**. Rerun one at a time: two reruns cancel each other. |
| The merge box says *Changes requested* by `github-actions`, though every finding is resolved | A spec-conformance review from before it switched to **Comment** reviews still counts: later comment reviews never clear a change request, and *Dismiss stale pull request approvals* only dismisses approvals. Once its findings are resolved, a maintainer dismisses that review (**Dismiss review** on it in the **Conversation** tab). |
| An agentic workflow failed with `Repository secret(s) not set up` | The secret is missing or still holds its placeholder. Store a real token in it, as a repository secret or an organization secret shared with the repository; on GitHub Free, private repositories can't read organization secrets ([setup](setup.md#secrets-for-the-agentic-workflows)). Then add the label again or rerun the workflow. |
| An agentic workflow was skipped | `AGENTIC_WORKFLOWS` isn't `on` ([turn them on](setup.md#turn-on-the-agentic-workflows)), the person who added the label lacks write access, or, for an intake, the issue's author or a commenter isn't a collaborator (the issue has an `sdd-author-gate` comment). |
| Triage disagrees with you | Reply in the thread with your decision (`triage: ...`). A person's decision is final, and triage never rejects a person's comment on its own. |
