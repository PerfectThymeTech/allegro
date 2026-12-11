# Idea assessment

Not every idea deserves a spec. Before an idea becomes a feature request, Spec
Kit's [`assess` extension](https://github.github.io/spec-kit/guides/assessment.html)
gathers evidence for and against it, defines the problem, shapes two or three
concept-level options, and renders a verdict: **go**, **needs-clarification**,
or **kill**. A `kill` with a documented reason is a successful outcome.

This repository runs the assessment through issues and pull requests, with the
same mechanics as the [SDD process](process.md): a gate ledger, questions you
answer with one `@copilot` comment from any device, separate reviewers, and
deterministic checks. After you accept the verdict and merge, a workflow
applies it. A `go` opens a linked SDD feature request, and a `kill` closes the
idea as not planned.

- [Idea assessment diagram](diagrams/idea-assessment.md)
- [The assess extension's guide](https://github.github.io/spec-kit/guides/assessment.html)
  and [reference](https://github.github.io/spec-kit/reference/agentic-assessment.html)

**When to use it.** Use it for ideas whose value, users, or feasibility are
uncertain, and for ideas from outside the team. Skip it when the problem and
the acceptance criteria are already clear: open a *Feature request (SDD)*
directly.

## The flow at a glance

| # | Stage | Who acts | Output | Gate to leave the stage |
| --- | --- | --- | --- | --- |
| 1 | Capture | Requester | Issue (*Idea assessment* form) | Maintainer adds `assess:ready` |
| 2 | Intake gate | **Assess intake** agentic workflow | Copilot assigned with the `idea-assessor` agent, or questions and `assess:needs-info` | The idea is coherent enough to assess |
| 3 | Assess | `idea-assessor` agent | `.specify/assessments/<NNN>-<slug>/`: `intake.md`, `research.md`, `problem.md`, `concept.md`, `decision.md`, `gates.md`; a draft PR | `decide` done |
| 4 | Clarification rounds | Human ↔ agent | Refined artifacts and a revised verdict | Verdict is `go` or `kill`, or you park the idea |
| 5 | Verdict acceptance | Human | `approval: approved` in `gates.md` | You accept, override, or park |
| 6 | Review | Copilot code review, spec-conformance review, review triage, `SDD gates` | Reviews and triage decisions | Threads resolved; checks green |
| 7 | Merge | Maintainer | Squash merge | — |
| 8 | Outcome | **Assessment outcome** workflow | `go`: a new feature issue; `kill` or parked: the idea is closed | — |

`NNN` is the idea issue's number, zero-padded to three digits. Issue #57
becomes `.specify/assessments/057-<slug>/`.

## 1. Capture the idea

Open an issue with **Idea assessment**. It works in the browser and in GitHub
Mobile. The form asks for:

- **The idea**: what you'd build or change, in a few sentences.
- **Who raised it and why now**: the source and the trigger.
- **Evidence and links** (optional): data, quotes, tickets, or prior art. The
  assessment fetches only links on its trusted-host list (see
  [Web research](#web-research-and-the-firewall)), so paste key facts.
- **Constraints** and **Decision needed** (optional): limits the options must
  respect, and the question the verdict must answer.

The form adds the `assess:idea` and `assess:triage` labels.

## 2. Start the assessment

| Start from | How |
| --- | --- |
| Any device, hands-off | Add the `assess:ready` label. The **Assess intake** workflow checks that a collaborator wrote the issue and that the idea can be assessed, and locks the conversation to collaborators. If it can't be assessed yet, it comments with up to three questions and adds `assess:needs-info`. Otherwise it adds `assess:running` and assigns Copilot with the `idea-assessor` agent. With `SDD_INTAKE_ASSIGN` set to `manual`, it posts a 🔔 asking a maintainer to assign Copilot from the issue's dialog instead ([setup](setup.md#intake-assignment)). |
| Web or GitHub Mobile | Assign the issue to **Copilot** and pick the `idea-assessor` custom agent. |
| VS Code, the Copilot CLI, or the Copilot app | In a checkout, run `/speckit-agentic-assess 57`. In a live session, the agent asks its questions in the chat. |
| Terminal | `gh agent-task create "Run /speckit-agentic-assess #57" --custom-agent idea-assessor` (preview) |

After answering `assess:needs-info` questions in the issue, add `assess:ready`
again.

## 3. The five stages

`/speckit-agentic-assess` runs Spec Kit's commands in order with an explicit
slug, commits after each one, and records it in the ledger:

| Stage | Command | Artifact | What it adds |
| --- | --- | --- | --- |
| `intake` | `/speckit-assess-intake` | `intake.md` | The idea normalized: source, who raised it, the raw claim |
| `research` | `/speckit-assess-research` | `research.md` | Users, market, prior art (including earlier assessments and specs in this repository), data, and evidence **against** the idea. Unsourced claims are tagged `ASSUMPTION`. |
| `define` | `/speckit-assess-define` | `problem.md` | Problem statement, users, goals, non-goals, success metrics, cost of inaction |
| `shape` | `/speckit-assess-shape` | `concept.md` | Two or three concept-level options with appetite and trade-offs; one recommendation, or none |
| `decide` | `/speckit-assess-decide` | `decision.md` | Scorecard, verdict, and, for `go`, a handoff summary for `/speckit-specify` |

`research` and `shape` can be `skipped` when the command refuses to run, but a
`go` needs both. A `go` without a recommended concept is downgraded to
`needs-clarification`. The assessment never writes code, and the agent never
creates or closes issues itself.

## 4. Answer questions (human loop)

After `decide`, the agent asks one round of up to five questions:

- **`needs-clarification`**: each blocking question from `decision.md`, with
  a recommended answer and options.
- **`go` or `kill`**: one question, *Do you accept the verdict?*

In a cloud session, the agent writes the round to `questions.md` in the
assessment directory, sets `awaiting: human`, lists the questions in the pull
request's status block, and stops. `SDD gates` adds `sdd:needs-input` to the
pull request and the issue, so the same GitHub Mobile filter
(`is:open label:sdd:needs-input`) shows ideas and features that are waiting
for you. Answer with **one** pull request comment:

```text
@copilot Q1: B, Q2: we have 40 support tickets about this in Q3, Q3: accept
```

| Reply | Meaning |
| --- | --- |
| `Q1: B` | Choose option B |
| `Q2: yes` (or `recommended`) | Accept the agent's recommendation |
| `Q3: <fact>` | Supply a fact. It's recorded as cited evidence, `[source: @you in PR #M]`. |
| `accept` | Accept the current `go` or `kill` verdict |
| `override: go <reason>` or `override: kill <reason>` | Overrule the verdict. The agent records a `## Human decision` section in `decision.md` with your login, the date, and the reason. |
| `park` | Accept `needs-clarification` as final. The idea is closed as not planned and can be reopened later. |

Answers **refine the existing artifacts in place**, as the assess guide
prescribes. The agent edits the artifact each question was about, then revises
`decision.md` (scorecard, rationale, verdict, handoff) if the new facts change
it. Stages don't rerun. The verdict can change after any round, so the loop
repeats until the verdict is `go` or `kill` and you accept it, or until you
park the idea.

When you accept, the agent sets `approval: approved` and `approved_by: <you>`
in the ledger and asks you to mark the pull request **Ready for review**.

## 5. Review and merge

Marking the pull request ready starts the same reviews as for features
([process, stage 8](process.md#8-review-by-separate-agents-then-automated-triage)):

- The **spec-conformance review** checks the assessment instead of code: every
  claim is cited or marked as an assumption, `research.md` argues against the
  idea, the verdict follows the scorecard, the handoff is complete for a
  `go`, and the human acceptance in the ledger matches the comment that gave
  it.
- **Copilot code review** reviews the Markdown.
- **Review triage** applies or rejects suggestions as usual. A suggestion that
  would change the verdict, or the evidence it rests on, is always escalated
  to you.
- **`SDD gates`** requires exactly one assessment directory and nothing else
  that changes behavior, a `Refs #<issue>` line for that idea, the required
  stages done, a verdict that matches `decision.md`, your acceptance, no open
  questions, and no unresolved review threads.

The pull request is titled `[#57] Assess: <title>` and its body references
the idea (`Refs #57`). Cloud agent sessions also append `Fixes #57`, so GitHub
may close the idea as soon as the pull request merges. That's expected: the
outcome workflow then sets the final close reason, completed for `go` and not
planned for `kill` or a parked idea.

## 6. What happens on merge

The **Assessment outcome** workflow (`.github/workflows/assess-outcome.yml`)
runs when a pull request that changes `.specify/assessments/` is merged. It
reads the ledger and `decision.md` from the merged commit and applies the
verdict you accepted:

| Verdict | Result |
| --- | --- |
| 🟢 `go` | Opens a feature issue `[Feature]: <title>` with the `sdd:feature` and `sdd:triage` labels. Its body uses the *Feature request (SDD)* headings, filled from the decision's handoff and `problem.md`, and links the assessment. The idea gets `assess:go`, a comment that links the new issue, and is closed as completed. |
| 🛑 `kill` | Comments with the decisive reason, adds `assess:kill`, and closes the idea as not planned. |
| ⏸️ parked | Comments with the blocking questions, adds `assess:parked`, and closes the idea as not planned. To resume, reopen the issue, answer the questions there, and add `assess:ready`. |

The new feature issue doesn't get `sdd:ready`. A person triages it first.
When SDD starts, `/speckit-specify` reads the linked assessment's handoff:
the problem, the chosen approach, the scope, the success metrics, and the open
questions it carries forward. The clarify loop then turns the success metrics
into testable acceptance criteria.

The assessment directory stays in the repository as the permanent record of
why the idea was built, killed, or parked. To revisit an idea later, open a
new idea issue. It gets a new directory and can cite the old one.

If the workflow failed or was skipped, run it again from the Actions tab
(**Assessment outcome** → **Run workflow** with the pull request number). It
is idempotent: for a `go`, it finds the feature issue it already opened
through a hidden `assess-handoff` marker instead of opening another.

An assessment pull request from a fork is the exception: GitHub gives its
`pull_request` run a read-only token, so the workflow stops with "PR #N came
from a fork" and a maintainer applies the verdict with that re-run
(`gh workflow run assess-outcome.yml -f pr=<N>`), which has write access.
Assessment pull requests normally come from the `idea-assessor` agent on this
repository's branches.

## Labels

| Label | Meaning |
| --- | --- |
| `assess:idea` | An idea to assess (set by the issue form) |
| `assess:triage` → `assess:ready` | New idea → triaged; `assess:ready` starts the Assess intake workflow |
| `assess:needs-info` | The intake workflow needs more detail in the issue |
| `assess:running`, `assess:clarify`, `assess:approval`, `assess:review` | Current phase. `SDD gates` mirrors it from `gates.md` onto the pull request and the issue. |
| `sdd:needs-input` | **Waiting on you**: questions or the verdict question are open |
| `assess:go`, `assess:kill`, `assess:parked` | The applied outcome, set after merge |

## The assessment ledger

`.specify/assessments/<NNN>-<slug>/gates.md` has `kind: assess`. The same
`gates.py` script manages it, so `/speckit-agentic-status` and the pull
request status block work for assessments too.

| Key | Values | Set by |
| --- | --- | --- |
| `kind`, `assessment`, `issue` | `assess`; the directory name; the idea issue | `gates.py init --kind assess` |
| `awaiting` | `human`, `agent`, `none` | Every session; `human` means open questions |
| `intake`, `define`, `decide` | `pending`, `done` | The stages |
| `research`, `shape` | `pending`, `done`, `skipped` | The stages (a `go` needs `done`) |
| `verdict` | `pending`, `go`, `needs-clarification`, `kill` | Copied from `decision.md` after `decide` and each round |
| `clarify_rounds` | count | Each answered round |
| `approval`, `approved_by` | `pending`, `approved`; the login of the person who accepted | Your `accept`, `override`, or `park` answer |
| `review_rounds` | count | Review triage |

## Any device

Every human step is an issue or pull request action:

| Step | Where |
| --- | --- |
| Capture the idea, add `assess:ready` | Issue form and labels (web or GitHub Mobile) |
| Follow progress | The pull request's status block and commits; the session log in the **Agents** tab, GitHub Mobile, or the Copilot app |
| Answer questions, accept the verdict | One `@copilot` comment on the pull request |
| Mark ready, merge | Pull request (one tap each in GitHub Mobile) |
| Continue on a laptop | `/speckit-agentic-assess <issue>` resumes from the ledger in VS Code, the Copilot CLI, or the Copilot app |

See the [device guide](devices.md) for notifications and the session views.

## Parallel assessments

The idea issue's number is the directory number, so assessments never
collide with each other or with feature numbers in `specs/`. Each assessment
has its own directory, branch, and pull request. The constitution carves
`.specify/assessments/<NNN>-<slug>/` out of the *shared assets* rule: an
assessment pull request may write only its own directory there. `SDD gates`
fails a pull request that touches two assessments, mixes an assessment with a
feature directory or code, or changes an existing assessment without
referencing its issue.

## Web research and the firewall

The assess commands follow a URL trust policy. In an unattended session they
fetch only these hosts and skip every other link with
`[UNVERIFIED — fetch skipped]`:

`github.com`, `gist.github.com`, `gitlab.com`, `bitbucket.org`,
`*.atlassian.net`, `linear.app`, `notion.so`, `*.notion.site`,
`docs.google.com`, `stackoverflow.com`, `*.stackexchange.com`

They also refuse a fetch when the tool can't confirm that it connected to a
public address, so cloud sessions may find less on the web than a live
session. The cloud agent's firewall applies on top:

1. Settings → Copilot → Cloud agent → *Internet access*: add the hosts above
   that the recommended allowlist doesn't cover, if your ideas link to them
   (for example `*.atlassian.net` or `docs.google.com`).
2. Put key evidence in the issue itself. Private documents behind sign-in
   can't be fetched either way.
3. GitHub content (issues, pull requests, code, other repositories) is
   available through the GitHub MCP server, and the agent searches this
   repository's specs and earlier assessments for prior art.

A blocked fetch never fails the assessment. It's recorded as unverified,
which lowers the evidence score, and the verdict reflects that.

## Setup

The *Assess intake* agentic workflow (`.github/workflows/assess-intake.md`)
ships with the repository. `setup-repo.sh` creates the labels
([setup](setup.md#use-this-baseline-in-a-new-repository)). Three steps are
manual:

1. Create the `COPILOT_GITHUB_TOKEN` and `GH_AW_AGENT_TOKEN` secrets and turn
   the agentic workflows on
   ([how](setup.md#secrets-for-the-agentic-workflows)). The workflow names the
   `idea-assessor` custom agent itself; no Agents-tab setting is needed.
2. The firewall allowlist, as described in
   [Web research](#web-research-and-the-firewall).
3. Cloud agent sessions read custom agents and skills from the default branch,
   so the first assessment works after this harness is merged.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `assess:ready` did nothing | Check the *Assess intake* run in the **Actions** tab. Only people with write access trigger it, and only on issues that an owner, member, or collaborator wrote (otherwise it removes the label and asks a maintainer to re-file the idea). If the issue got `assess:needs-info`, answer the questions in the issue and add `assess:ready` again. |
| The agent didn't react to my answer | Start the comment with `@copilot` and comment on the assessment pull request, not the idea issue. |
| `SDD gates` says the verdict doesn't match | The ledger's `verdict` and the `**Verdict**:` line in `decision.md` differ. Ask the agent to reconcile them: `@copilot the ledger says kill but decision.md says go; fix it`. |
| `SDD gates` says the assessment isn't referenced | The pull request body needs `Refs #<idea issue>`. |
| Merged, but no feature issue was opened | Check the **Assessment outcome** run. If the verdict wasn't accepted in the ledger, the workflow commented on the idea instead. Accept it in a small follow-up assessment pull request, or rerun the workflow with the pull request number. |
| *Assessment outcome* says the pull request came from a fork | Expected: a fork's run can't write issues. Run **Assessment outcome** from the **Actions** tab with the pull request number (`gh workflow run assess-outcome.yml -f pr=<N>`). |
| Research says every link was skipped | The host isn't on the trusted list, or the firewall blocked it. Paste the facts into the issue or answer them as a question (`Q2: <fact>`). |
| I want to rerun a stage | Ask for it explicitly in a pull request comment (for example after a wrong slug). By default, answers refine the artifacts and stages don't rerun. |
