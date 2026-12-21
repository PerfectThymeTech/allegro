# Setup and configuration

> **Allegro:** this page comes from the
> [agentic-engineering](https://github.com/PerfectThymeTech/agentic-engineering)
> template (see [versioning](versioning.md) for the adopted commit). Where it
> says "this repository" and lists dates or applied settings, it describes the
> template. In Allegro, keep `SDD_INTAKE_ASSIGN=manual` (select the agent,
> **Claude Opus 5.5** and **High**) and `SDD_AUTO_CONTINUE=on`. Leave
> `SDD_AUTO_FIX_CI` unset or `off`. No settings change or setup script run is
> needed for [the 1.6.0 upgrade](versioning.md#upgrade-notes).
> The workflow called `CI` below is **Foundation CI** in Allegro; its
> `Project checks` job aggregates other jobs, so review their commands
> manually when the doctor reports `UNKNOWN`.
> Allegro's own development environment is described in
> [development setup](development-setup.md).

This page lists what is configured for this repository, the steps that only
work in the web UI, and how to reuse the baseline in a new repository.

## Read-only setup and upgrade preflight

Run the optional doctor from the repository root before activation, and
before and after applying a template update. It needs Python 3.10+ (standard
library only). Use a trusted checkout and trusted tools on `PATH`.

```bash
python3 -I tooling/repo/doctor.py
python3 -I tooling/repo/doctor.py --compile --repo owner/repo
python3 -I tooling/repo/doctor.py --github --repo owner/repo
```

Use **your repository's exact owner and name**, not the template's: gh-aw
seeds scheduled workflows with that identity. You can combine both flags.
Each line reports `VERIFIED` for the named check only, `FAILED` for a
detected problem, or `UNKNOWN` when the check needs more evidence, with a
next step. Exit status is `1` if any check failed, `0` otherwise (including
unknowns), `2` for invalid arguments. This is not a required check. A
missing or mismatched local tool matters for maintaining the harness, not
necessarily for using the committed skills.

- **Default, offline:** checks local tools, the Specify and CI gh-aw pins,
  generated Spec Kit metadata and helpers, cloud setup and budget hooks,
  agent profiles, assignments, review tiers, activation references and lock
  headers. It compares simple, literal `project` job commands with local
  tool names and [triage's shell and package rules](#let-review-triage-run-your-checks-and-read-sources).
  It never runs project commands. This is a check of the template's YAML
  layout, not a YAML or shell interpreter. Review custom actions, wrappers,
  dynamic steps, package scripts, private mirrors and runner images manually.
  `poetry run` uses the existing environment. `uv run` can sync dependencies;
  `--no-sync` skips that step, but `--with` can still add dependencies.
  Script names such as `install` in `npm run install` don't prove a download.
  For `pip install --no-index`, verify the sources manually: local wheels
  may need no network, but direct URLs and `--find-links` can still use it.
  If the [local template tag](versioning.md#upgrade-a-repository-created-from-the-template)
  is available, the doctor flags differences in high-conflict files to
  preserve, not changes to overwrite. It doesn't fetch tags or apply updates.
- **`--compile`:** with the matching gh-aw extension (currently v1.4.8),
  recompiles the five framework workflows in a temporary Git repository
  using the working files, including uncommitted edits. Only those sources,
  locks, four agent profiles, `aw.json` and the actions lock are copied.
  No project history, credentials or remote configuration is copied.
  The doctor compares the generated files byte for byte and discards the
  copy. The compiler may need network access for uncached references.
  Unsupported imports, extra profiles or a failed compiler can leave the
  comparison unknown. This doesn't replace CI's `--validate` checks. For
  drift, [recompile separately](#upgrade-gh-aw) and review **all** locks.
- **`--github`:** uses your authenticated `gh` for GitHub.com GET requests
  only. Checks the two required Actions secret **names**, including shared
  organization secrets, default-branch lock names, Actions enablement and
  repository switches. An unreadable scope is not proof a secret is missing.
  An `off` switch can be intentional. For `SDD_AUTO_CONTINUE` only, the
  doctor accepts `on`, `true`, `1`, `yes` and `off`, ignoring case and
  surrounding whitespace like the runtime. Use `on` or `off` with
  `setup-repo.sh`. No secret values are requested and
  no settings, permissions, Automations or workflows are changed.

Even a clean report cannot confirm token validity, organizational access,
model availability, actual effort, hook execution or package downloads.
Check [both model catalogs](#models-per-agent) under the relevant accounts,
review the [manual steps](#manual-steps) and verify a controlled live run
after activation. The doctor never activates workflows or installs tools.

## What is configured

These settings were applied to this repository on 2026-12-03, while it was a
private repository on a personal account. Re-applying them is safe: the
scripts in `tooling/repo/` are idempotent, and they find the repository from
the `gh` context or the `owner/repo` argument.

| Area | Setting | Applied by |
| --- | --- | --- |
| Repository | Marked as a template repository (**Use this template**) | `gh repo edit --template` |
| Labels | 20 `sdd:*` labels (including `sdd:ci-tracked` to guard CI recovery history), 11 `assess:*` labels, `constitution`, and `dependencies` ([list](../tooling/repo/labels.txt)) | `tooling/repo/setup-repo.sh` |
| Merging | Squash only; the commit title is the PR title and the message is the PR body; merged branches are deleted; *Update branch* and auto-merge are allowed. The default branch requires a merge queue ([ruleset](#default-branch-ruleset-and-merge-queue)); maintainers merge with **Merge when ready** ([stage 9](process.md#9-merge)) | `setup-repo.sh` |
| Discussions | On, with the *Ideas* (with a form, `.github/DISCUSSION_TEMPLATE/ideas.yml`) and *Q&A* categories for outside ideas and questions. Agents never act on Discussions; maintainers re-file accepted ideas as issues ([contributing](../CONTRIBUTING.md)) | `setup-repo.sh` |
| Actions | Read-only default `GITHUB_TOKEN`; workflows may open pull requests (used by **Spec Kit sync**). All actions are allowed, but every action must be **pinned to a full-length commit SHA** (`sha_pinning_required`); GitHub fails any run that uses a tag or branch ref ([details](#actions-pinned-to-commit-shas)) | `setup-repo.sh` |
| Copilot code review | Uses repository instructions (`.github/copilot-instructions.md`, `.github/instructions/`, `REVIEW.md`). The *SDD agents' rules* section of `copilot-instructions.md` tells it to ignore that section; review effort **Adaptive** (more effort on larger or riskier changes), capped at **Balanced** ([manual step 9](#manual-steps)) | `setup-repo.sh`; the cap in the UI |
| Tags and releases | Only repository admins create, move, or delete tags ([tag ruleset](#tag-ruleset-and-immutable-releases)). Releases are **immutable** once published: their tag and assets can't change | `setup-repo.sh` |
| Code scanning | CodeQL default setup with the **extended** query suite (actions and Python) | `setup-repo.sh` |
| Automations → agentic workflows | The five Copilot Automations are replaced by GitHub Agentic Workflows in `.github/workflows/*.md` (compiled to `*.lock.yml`): **SDD intake**, **Assess intake**, **SDD spec-conformance review**, **SDD review triage**, **SDD daily dashboard**. They stay off until `tooling/repo/enable-agentic-workflows.sh` sets `AGENTIC_WORKFLOWS=on` and disables the Automations ([cutover](#turn-on-the-agentic-workflows)) | gh-aw v1.4.8 (`gh aw compile`) |
| Triage sweep | **SDD triage sweep** checks for requested Copilot reviews, responds to pull request activity and has a best-effort 15-minute fallback ([why](#copilot-code-reviews-and-the-triage-sweep)). No AI; off unless `AGENTIC_WORKFLOWS=on` | `.github/workflows/sdd-triage-sweep.yml`, `tooling/ci/triage_sweep.py` |
| Spec Kit | 1.4.7 with the Copilot integration (skills), the `git`, `github`, and `assess` extensions, the `agentic` extension, and the `agentic-sdd` preset | **Spec Kit sync** workflow |
| Idea assessment | The *Idea assessment* issue form, the `idea-assessor` agent, `.github/instructions/assessments.instructions.md`, and the **Assessment outcome** workflow ([guide](assessment.md)) | Files |
| Custom agents | `sdd-developer` (implements), `spec-reviewer` (reviews, read-only), `review-triager` (applies, rejects, or escalates review comments). The review workflows import the last two. The `sdd-developer` and `idea-assessor` profiles point to their rules in `.github/copilot-instructions.md` ([one source](#one-source-for-the-agents-rules)) | `.github/agents/` |
| Instructions | `.github/copilot-instructions.md` (with the agents' rules, for every cloud agent session), `.github/instructions/specs.instructions.md`, `.github/instructions/workflows.instructions.md`, `REVIEW.md` | Files |
| Agent environment | `copilot-setup-steps.yml` installs the Specify CLI for Actions-based sessions (in Allegro it also prepares the uv environments, Node.js and Terraform) and records the session start for the [time budget](#session-time-limit-and-budget). With `SDD_AUTO_CONTINUE=on`, paused implementation [continues automatically](#automatic-continuation). Its `timeout-minutes: 59` (the maximum) limits the whole agent session, setup steps included | File |
| Session context and budget | `.github/hooks/speckit.json` runs `speckit.agentic.context` at session start and `speckit.agentic.budget` after every tool call ([time budget](#session-time-limit-and-budget); cloud agent: default branch only) | Spec Kit runtime events |
| Checks | `SDD gates`, `Harness checks`, `Dependency review`, `Project checks` | `.github/workflows/` |
| Dependency review | The required `Dependency review` job in `ci.yml` runs GitHub's dependency review action on pull requests and fails when they add or update a dependency with a known high or critical vulnerability; the log and job summary name the package and the advisory. On merge-queue commits the job reports success without re-running the review, so the queue doesn't wait for it. It needs the dependency graph, which is on for public repositories. To resolve a finding, update to a fixed version or replace the dependency. If a maintainer confirms an advisory doesn't apply, document the exception by adding its GHSA ID to the action's `allow-ghsas` input; dismissing a pull-request review does not suppress this check | `.github/workflows/ci.yml` |
| Dependencies | Weekly grouped GitHub Actions updates, labeled `sdd:exempt`, at least 3 days after a release (`cooldown`). Dependabot bumps the pinned SHAs and their `# vX.Y.Z` comments | `.github/dependabot.yml` |
| PowerShell lint | `Harness checks` runs PSScriptAnalyzer over the PowerShell scripts under `tooling/` and prints each finding with its rule name, file, and line. Errors fail the check, warnings are only reported. The generated copies under `.specify/` aren't linted: fix findings in their sources under `tooling/speckit/` or upstream. To silence a false positive, add `[Diagnostics.CodeAnalysis.SuppressMessageAttribute()]` with a reason to the script | `.github/workflows/ci.yml` |
| Pinned actions | Every `uses:` points to a full commit SHA, including the compiled `*.lock.yml` files and the steps in agentic workflow sources. `Harness checks` runs `tooling/ci/check_action_pins.py` and rejects tags or branches; actionlint runs at a pinned commit. `Harness checks` also fails when a lock file doesn't match `gh aw compile --validate` | `.github/workflows/`, `.github/instructions/workflows.instructions.md` |
| Code owners | `.github/`, `tooling/`, `.specify/`, and the constitution request the owner's review | `.github/CODEOWNERS` |
| Stranger-input guards | The intakes start only on issues written by an owner, member, or collaborator, and lock the issue's conversation to collaborators ([public repositories](#public-repositories), [one run](diagrams/agentic-workflows.md)) | `tooling/ci/author_gate.py`, the intake workflows |
| Artifact retention | Agentic workflow runs keep their artifacts (logs, prompts, safe-output payloads) for 7 days | `.github/workflows/aw.json` |

### Default-branch ruleset and merge queue

The ruleset `main: SDD protection`
([`tooling/repo/rulesets/main.json`](../tooling/repo/rulesets/main.json)) is
applied since the repository became public (2026-12-07). It:

- requires a pull request with resolved review threads and squash merges;
- requires the `SDD gates`, `Harness checks`, `Dependency review`, and `Project checks` checks;
- turns on automatic Copilot code review on every push;
- requires a **merge queue**: squash, up to 5 entries built and merged
  together, at least 1, a 1-minute wait for more, and a 60-minute timeout
  for the checks (the template uses 30; Allegro's native checks allow
  55 minutes on Windows and 45 on Ubuntu). Only pull requests whose own
  checks passed are merged (`ALLGREEN`).

For existing installations, once CI produces the `Dependency review` check,
reapply the updated ruleset with `tooling/repo/setup-repo.sh <owner>/<repo>`.

It requires no approvals or code-owner reviews, so a single maintainer can
always merge. Two actors can bypass it, both only through a pull request
(`bypass_mode: pull_request`):

- **Repository admins** (`RepositoryRole` 5), so the owner can merge when a
  check is stuck.
- **Copilot cloud agent** (`Integration` 1143301, the `copilot-swe-agent`
  app), as GitHub suggests, so the ruleset can never block or disable the
  agent. The rule targets only the default branch, which the agent doesn't
  push to; it can't merge pull requests either. Not `exempt`: exempt actors
  get no automatic Copilot code review, and the agent's feature pull
  requests should get one. Not `always`, which would let the agent push to
  the default branch directly.

**The merge queue and the checks.** All four required checks report on
`merge_group` events too, on the queue's commit. `Dependency review` succeeds
without re-running the review. `SDD gates` has no pull
request in that event: it takes the number from the queue branch
(`gh-readonly-queue/<base>/pr-<number>-<sha>`), loads the pull request live
(labels, body, review threads), and checks the ledger in the queued commit.
That commit also contains the entries ahead of it, so the ownership and scope
rules (one feature or assessment directory) use the pull request's own changed
files from the API, not `merge_group.base_sha..head_sha`. It doesn't sync
labels from the queue.
Any new workflow that produces a required check needs a `merge_group` trigger,
or the queue waits for it until the timeout.

**In a private copy of this template,** rulesets need GitHub Pro or Team (the
API returns `403 Upgrade to GitHub Pro or make this repository public`), and
merge queues need a public organization repository or GitHub Enterprise Cloud.
`setup-repo.sh` applies the ruleset without the merge queue when GitHub
refuses the queue, and prints a manual step when it refuses the ruleset.
Without the ruleset, enforcement is social: the checks still run and show red
or green, the spec-conformance review workflow requests Copilot code review,
and `SDD gates` already enforces resolved review threads. Consider turning on
*Require review from Code Owners* once you have more than one maintainer: the
admin bypass keeps a single owner able to merge.

The review triage workflow pushes fixes to the pull request branch with
`GITHUB_TOKEN`. GitHub doesn't start workflows for those pushes, so the
triage's `finish` job dispatches `SDD gates` and `CI` on the pull request's
head branch (`workflow_dispatch` is the one event `GITHUB_TOKEN` may start).
The checks attach to the head commit. No extra token is needed. The triage's
`lock` job also runs `SDD gates` right after adding the `sdd:review-triage`
label and waits for it, so the gate shows the round as in progress before the
agent starts. A pull request branch created before this change lacks the
`workflow_dispatch` triggers; update the branch, or rerun the checks from the
pull request.

When one agentic workflow starts another (the spec-conformance review starts
the triage, and the triage restarts the spec review after fixing its
findings), it passes gh-aw's `aw_context` with the pull request, its head
commit, and the person who started the first run. gh-aw checks out the pull
request for a dispatched run only on behalf of a person with write access. If
no person can be named, the workflow comments instead and asks you to add
`sdd:re-triage` or `sdd:re-review`.

### Tag ruleset and immutable releases

The ruleset `tags: admins only`
([`tooling/repo/rulesets/tags.json`](../tooling/repo/rulesets/tags.json))
covers every tag (`~ALL`) and blocks creating, moving, and deleting tags.
Repository admins (`RepositoryRole` 5) bypass it with `bypass_mode: always`
(tag rulesets have no pull request mode), so a maintainer's
`gh release create vX.Y.Z` still creates the tag. Nothing else in this
repository creates tags: `GITHUB_TOKEN`, Dependabot, and Copilot don't match
the bypass. If you add a workflow that tags releases, add the GitHub Actions
app (`Integration` 15368) as a bypass actor. Verified on 2026-12-07: an
admin created and deleted a probe tag through the API.

**Immutable releases** are on (`PUT /repos/{owner}/{repo}/immutable-releases`).
Once a release is published, its tag is locked (it can't be moved or deleted
while the release exists, and a deleted release's tag name can't be reused),
and its assets can't be added, replaced, or removed. Its title and notes stay
editable. `gh release create` works as before; attach any assets in the same
command (it uploads them to a draft and then publishes) or publish a draft
only after uploading them. The setting isn't retroactive: **v1.0.0** was
published before it and stays mutable (`immutable: false`); it's still
protected by the tag ruleset. Releases from v1.0.1 on are immutable.

### Actions pinned to commit SHAs

The repository's Actions policy allows all actions but requires every action
to be **pinned to a full-length commit SHA** (`sha_pinning_required: true`);
GitHub fails a run that references a tag or branch, also inside composite
actions. `setup-repo.sh` only adds the pinning requirement: it keeps a
repository's allowed-actions policy (a new repository allows all actions).
If Actions are off or the script cannot read the current policy, it leaves
the policy unchanged and prints a manual step. `Harness checks` already
rejects unpinned references in this repository's workflows
(`tooling/ci/check_action_pins.py`), and Dependabot
updates the SHAs. Local actions, reusable workflows, and CodeQL default setup
aren't affected. Verified on 2026-12-07, with the setting on: `CI`, `SDD gates`,
the SDD triage sweep, the gh-aw workflows (intake, daily dashboard, spec
review, review triage), CodeQL default setup, Copilot cloud agent sessions,
and Copilot code review all ran, and so did Dependabot after its
configuration changed (run 47814771562). To roll back only the pinning
requirement, clear **Require actions to be pinned to a full-length commit SHA**
under **Settings > Actions > General > Actions permissions** without changing
whether Actions are enabled or which actions are allowed.

### Code scanning merge protection (not enabled)

A `code_scanning` rule in the default-branch ruleset would hold back pull
requests with high or critical CodeQL alerts. It isn't added: CodeQL default
setup doesn't analyze merge queue commits (no analyses exist for any
`gh-readonly-queue/*` ref after the first queued merges, 2026-12-07), and
GitHub documents that code scanning merge protection doesn't apply to merge
queue groups, so it can only gate a pull request before it enters the queue.
Default setup analyzes every pull request, so CodeQL alerts still show on the
pull request and in the Security tab. To gate pull requests on them, add the
rule (`{"type": "code_scanning", "parameters": {"code_scanning_tools":
[{"tool": "CodeQL", "security_alerts_threshold": "high_or_higher",
"alerts_threshold": "errors"}]}}`) and verify that a queued merge still
completes.

### Copilot code reviews and the triage sweep

GitHub holds the workflow runs
that Copilot code review's events trigger (`pull_request_review`,
`pull_request_review_comment`) for approval. They end as *action_required*
with no jobs, the approval API refuses them, and turning off *Require approval
for workflow runs* (manual step 1) doesn't change this; it was verified on a
test pull request. So a Copilot review can't start `SDD review triage` or
`SDD gates` itself. The **SDD triage sweep** (`sdd-triage-sweep.yml`, logic in
`tooling/ci/triage_sweep.py`) fills the gap without AI and without another
secret:

- It runs when `AGENTIC_WORKFLOWS` is `on`, on pull request activity and on a
  schedule.
- When a Copilot review is requested (by a person, or by the ruleset when a
  pull request becomes ready or receives a push), a `wait` job polls the pull
  request for up to 10 minutes. Under normal service it starts checks at
  most 20 seconds apart, counting read time. It ends early on a visible
  review or a closed or draft PR. A timeout still leads to a fresh sweep
  (a failed or superseded wait does not). Runner queue time is separate. This
  `review_requested` run isn't held: GitHub attributes the request to the
  person who requested it, or for the ruleset's requests to the pull request's
  author, not to Copilot. Verified live in #56 for a pull request becoming
  ready, a push by a person, and a push by review triage (`GITHUB_TOKEN`). Like
  every `pull_request` run, it uses the workflow file from the pull request's
  merge commit (its branch merged into `main`). Fork and draft pull requests
  are skipped; Dependabot's runs get the permissions each job declares.
- Some review requests start no run: GitHub doesn't run pull request
  workflows while a pull request still counts as conflicted, for example
  right after a push that resolves the conflict. The next activity or
  scheduled sweep catches that: when Copilot's review was requested more than
  a minute ago, hasn't landed, and no waiting run exists for it, the sweep
  dispatches one. Native waits are named `SDD triage sweep: wait for PR #N`.
  Recovery waits append `requested <UTC time>` and use a separate group for
  that PR and request. A delayed recovery can't cancel a newer native wait.
  If a review landed before the recovery run was created, the waiter can
  finish immediately only when the latest request matches, Copilot reviewed
  it, and the live PR shows no outstanding Copilot request. Otherwise the
  run creation time remains the cutoff. Waiting and dispatched sweeps never
  start new waits, so a review that never lands can't loop.
- The other activity triggers are a person's comment on a pull request, and a
  check or a `Foundation CI`, `SDD gates`, or `SDD review triage` run completing on its
  head commit. These run the workflow from the default branch, and the
  completions cover pushes, `ready_for_review`, reopening, and `triage:`
  replies (a reply's review event runs `SDD gates` and `SDD review triage`).
  Runs that the sweep dispatches with the `GITHUB_TOKEN` start no sweep. `pull_request_target` is not used:
  GitHub's [default policy](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target#default-policy-for-pull_request_target)
  blocks it on public repositories (since 2026-12-02), and its runs end as
  *startup_failure*. `Running Copilot Code Review` completions aren't used
  either: their runs are held like Copilot's review events. Review and label
  events are not triggers.
- **Before allocation:** equivalent completion signals share a group by
  commit, open-PR comments by PR, and scheduled scans their own group.
  A newer pending check replaces an interchangeable one, not a running
  publication. The surviving check reads current threads and decisions;
  comments needn't match a command. Manual runs, review waits and continuation
  handoffs don't compete for those pending slots.
- **Routing:** a numbered dispatch (plain positive decimal), open-PR
  comment or successful review wait goes straight to the PR job. A scan,
  legacy spelling such as `#14`, or commit completion uses read-only
  `resolve` first. Even a single suggested PR isn't proof that no other PR
  shares the revision. Discovery checks every page for matching open heads.
  Failed checks and incomplete PR lists still count: the event may be the
  only signal after a missed review request or a pause.
- **Publication:** both routes use the same per-PR lock. The writer checks
  current eligibility, revision and active triage before acting. Distinct
  writers use [the larger Actions queue](https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues/)
  (`queue: max`, up to 100 pending jobs per group). Don't rely on arrival
  order. If GitHub cancels excess jobs, recheck affected PRs manually.
  A job that dispatched triage keeps its
  slot until GitHub lists a run for that pull request with an ID not seen
  before dispatch (up to 30 seconds). This prevents a recent failed run from
  counting as its own retry.
  Deduplication stays best-effort if GitHub lists the run later than that.
  Fork PRs cannot start triage or continuation. Privileged helpers are
  checked out from the default branch, never from the PR head.
- The schedule (every 15 minutes) is the fallback; it checks every open pull
  request. You can also run it from the **Actions** tab, optionally for one pull
  request.
- It picks open, non-draft pull requests from this repository's branches that
  have an unresolved Copilot thread without a triage reply. It skips a pull
  request while `sdd:review-triage` or `sdd:re-triage` is set, after a triage
  round already started since the latest Copilot review, and after it already
  dispatched triage since then (the triage's run name carries the pull request
  number). A dispatch that failed before its round started is retried, up to
  3 times per review.
- It also dispatches triage, acting for the person, when a person with write
  access (not in `GH_AW_GITHUB_BLOCKED_USERS`) replied `triage: ...` in a
  thread and no triage reply followed: the same rule as the triage's
  pre-check and thread snapshot (`awaited_decision` in
  `tooling/ci/triage_sweep.py`), including the round that wrote the thread's
  last triage reply and answered `triage: explain` questions. A reply counts
  also before triage's first reply in the thread, and in a resolved thread
  unless it's `triage: reject` (resolving already did that). The reply's own run usually
  handles it, but it uses the triage workflow from the pull request's merge
  commit, and on a pull request behind `main` an older copy can skip it
  (seen on #63). The sweep waits while a triage run for the pull request is
  still going (that run's completion starts a sweep), and skips after a
  round started or a dispatch is visible since the reply.
- `SDD gates` counts review threads with the same rules
  (`triage_sweep.py --count-review-threads`). An escalated thread waits on a
  person until somebody with write access (and not blocked) replies with a
  `triage:` decision since the round that wrote the latest escalation started
  (as in the triage's pre-check); a newer `triage: explain` waits again, even
  after triage answers it. An escalation resolved without such a decision
  (Copilot code review resolves its own threads once a push makes them
  outdated, and a person's **Resolve** doesn't decide either) still counts as
  unresolved and escalated. The workflows' `GITHUB_TOKEN` can't unresolve a
  thread that someone else resolved, so it's flagged instead of reopened. A
  resolved thread with a decision that triage hasn't carried out yet (any
  but `triage: reject`) also counts as unresolved, until a triage reply
  follows it (#109). The step also logs count evidence: timeline page sizes
  (a short page before the last one raises a warning, as lock events may be
  missing), the latest triage lock times, and for each counted thread its
  root, pending decision, last triage reply and waiting escalation comment
  IDs and the decision cutoff. It never logs comment bodies or logins.
- While a thread waits on a person but `sdd:needs-input` isn't set (no event
  runs `SDD gates` when Copilot resolves a thread, or a dispatch was lost),
  the sweep refreshes `SDD gates`, which sets the label and mentions the
  people it waits on. The sweep defers if a gates run is active or it can't
  confirm the PR head is unchanged. Otherwise, it reruns the oldest failed
  or cancelled PR-triggered gates run, or dispatches one if none qualifies.
  A failed refresh is retried on the next sweep while the label is missing.
- It dispatches triage with `aw_context` naming the first person with write
  access among: whoever requested the Copilot review, the author, an assignee,
  and the people whose review was requested. If there's nobody, it comments
  once and asks for `sdd:re-triage`.
- The triage's own guards still apply: its roles check, pre-check, lock label,
  and 3-round limit. Its lock job also reruns `SDD gates`, which replaces the
  held gate run.

Public repositories don't pay for GitHub-hosted Actions minutes, so the sweep
runs every 15 minutes, and the `wait` job can wait up to 10 minutes for each
Copilot review. In a private repository that wait bills up to about 10 Actions
minutes per review (usually 2 to 5, how long a review at the Balanced cap
takes). At this cadence there are about 2,900 scheduled opportunities
per month, before delays or dropped runs. Budget for discovery and a job
per matching PR, not one minute per workflow. Consider changing the `cron`
line to hourly (`23 * * * *`, about 720 opportunities per month) in private
copies of this template. GitHub can take hours to start a new schedule,
especially in a new private repository (in this repository, no scheduled run
had started 2 hours after the merge). GitHub also runs schedules on a
best-effort basis: after the move to the public organization the hourly
sweep started about every 8 hours, and the 15-minute schedule hadn't started
at all 2 hours after it was merged (2026-12-07). Until it does, and whenever you don't
want to wait, run **SDD triage sweep** from the **Actions** tab (optionally
for one pull request), or add `sdd:re-triage` to the pull request.

#### Reading sweep results

| What you see | What it means |
| --- | --- |
| No new run for a `gh-readonly-queue/**` workflow completion | The subscription excludes synthetic merge-queue revisions, not the PR's own head. |
| Skipped job or replaced pending activity | No runner for that job. Closed-PR comments, bot or issue comments, Actions checks, identified queue checks and completions without a head can't evict eligible work. A skipped `resolve` is normal on a direct route. |
| PR summary says `skip` | A runner checked current state. It may have found no outstanding work, a changed head, an active round or an existing dispatch. Check that round before retrying. |
| Review wait timed out | The final sweep still checks for a review. If the review arrives later, use normal activity, the schedule or a manual sweep. See [continuation recovery](#automatic-continuation) for a paused session. |

For a manual recheck, use **Actions → SDD triage sweep → Run workflow** on
the default branch. Enter the PR number, leave `handoff` and `requested_at`
blank and `wait` off. An empty PR field scans all open PRs. Don't cancel
an active writer to make room for another check.

#### Offline sweep replay

Run `python3 -m unittest discover -s tooling/tests -p 'test_sweep_replay.py' -v`
from the repository root. This compares a frozen `c698dfee` model with the
current workflow's routing rules and Python helpers using synthetic events,
simulated time and local GitHub responses. The trace deliberately overlaps
events while a writer is busy. It includes a shared head, unrelated checks,
one queue completion, one closed-PR comment and two shutdown races.

| Measure | Baseline | Current |
| --- | ---: | ---: |
| Framework workflow runs created, including skipped and replaced runs | 48 | 47 |
| Of those: sweep runs / separate continuation waits | 31 / 2 | 30 / 2 |
| Sweep-family jobs allocated (discovery + PR checks + waits) | 55 (29 + 22 + 4) | 36 (11 + 21 + 4) |
| Redundant executions with unchanged state and no new work | 9 | 1 |
| Runner-held seconds (review + shutdown + dispatch visibility) | 920 (680 + 210 + 30) | 320 (80 + 210 + 30) |
| Triage dispatches / notices / continuation requests | 6 / 1 / 2 | 6 / 1 / 2 |

The replay counts the first negative lookup as necessary, not redundant.
Eight fewer repeated executions (**88.9%**) beat the proposed 75% reduction.
One fewer workflow creation (**2.1%**) misses the proposed 50% reduction:
coalescing happens after creation, and the denominator also includes nine
upstream runs and six downstream triage runs. The six dispatches cover two
human decisions, a new review, a changed head, and early and delayed reviews.
Both shutdown races still request the next session once (sessions 3 and 8).

The **65.2%** drop in held time comes from a single already-landed review
that formerly waited 600 seconds. The trace assumes five seconds for each
dispatch to appear. These figures are not production savings: neither
runner setup nor queue latency, billing, agent execution or service outages
are simulated. Faster allocation cannot be inferred from fewer jobs.

## Secrets for the agentic workflows

The agentic workflows run on your own Copilot license: the Copilot engine
authenticates with a personal token, not with organization billing
(`copilot-requests: write` isn't used). Store two fine-grained personal
access tokens as repository secrets, or once as organization secrets that
several repositories share
([organization secrets](#share-the-secrets-across-an-organization)). Nobody
else can create the tokens for you, because they act as you.

**Placeholders.** In this repository both secrets already exist with a
placeholder value (`PLACEHOLDER_...`, created 2026-12-05), so you only
replace their values. The workflows treat a value that starts with
`PLACEHOLDER` as not set up and stop before any AI runs. In a repository
created from this template, you can create the same placeholders with
`gh secret set <NAME> --body PLACEHOLDER`, or create the secrets directly with
real tokens.

**Steps** (once per token, using the table below):

1. Open the token's *create it pre-filled* link. It fills in the name,
   description, and permissions.
2. Check the **Resource owner**, choose an **Expiration** (for example
   90 days), and set **Repository access** as the table says.
3. Check the permissions against the table, select **Generate token**, and
   copy the value. GitHub shows it only once.
4. Store it in the repository secret with the same name:
   - Web: Settings → Secrets and variables → Actions → *Repository secrets*,
     select the pencil next to the secret (**New repository secret** if it
     doesn't exist), paste the value, and save.
   - CLI: `gh secret set <NAME> --repo <owner>/<repo>`, then paste the value at
     the prompt (this keeps it out of your shell history).
5. Check that both secrets show a new *Updated* date:
   `gh secret list --repo <owner>/<repo>`.

| Secret | Used by | Token | Permissions | Owner and access |
| --- | --- | --- | --- | --- |
| `COPILOT_GITHUB_TOKEN` (required) | All five workflows: Copilot inference, and the threat-detection pass that checks the agent's output | Fine-grained personal access token ([create it pre-filled](https://github.com/settings/personal-access-tokens/new?name=COPILOT_GITHUB_TOKEN&description=GitHub+Agentic+Workflows+-+Copilot+engine+authentication&user_copilot_requests=read)) | **Account permissions → Copilot Requests: Read**. No repository permissions | **Resource owner: your user account**, not an organization. **Repository access: Public repositories** (read-only; the token needs no repository access). The account needs an active Copilot license; its premium requests pay for the runs |
| `GH_AW_AGENT_TOKEN` (required) | SDD intake and Assess intake: assigning Copilot (with the `sdd-developer` or `idea-assessor` custom agent) to the issue. Review triage: pushing its validated fixes, so the pull request's checks start and count in the merge box (its replies stay `github-actions[bot]`'s) | Fine-grained personal access token ([create it pre-filled](https://github.com/settings/personal-access-tokens/new?name=GH_AW_AGENT_TOKEN&description=GitHub+Agentic+Workflows+-+Agent+assignment&actions=write&contents=write&issues=write&pull_requests=write)), or a classic token with `repo`. GitHub App tokens are rejected by the assignment API | **Repository permissions: Actions, Contents, Issues, and Pull requests: Read and write** (Metadata: Read is added automatically) | **Resource owner: your user account** (for an organization-owned repository, the organization). **Repository access: only this repository** (as an organization secret: every repository that shares it). Copilot cloud agent sessions start as you |

For both tokens:

- **Expiry.** Pick an expiration date your policy allows (for example
  90 days) and set a reminder. An expired `COPILOT_GITHUB_TOKEN` fails at the
  Copilot step with an authentication error; an expired `GH_AW_AGENT_TOKEN`
  leaves the issue unassigned, fails review triage's push (the round
  comments that its push was rejected), and the run reports
  `Bad credentials`. Replace
  the value with `gh secret set <NAME>`.
- **Format.** gh-aw rejects OAuth tokens (`gho_...`), such as the one
  `gh auth token` prints. Use a personal access token.
- **Missing or placeholder secrets fail fast.** Every workflow checks its
  secrets in the pre-activation job, before any AI runs, and fails with
  `Repository secret(s) not set up: <NAME> (missing)` or
  `... (still the placeholder value)` and a link back here. Verified: a run
  without `COPILOT_GITHUB_TOKEN` (2026-12-04) and a run with the placeholder
  (2026-12-05) each failed within seconds with that message, and nothing else
  ran.
- **`enable-agentic-workflows.sh` can't read secret values.** It checks that
  both secrets exist, so it also accepts the placeholders. Replace them before
  you turn the workflows on.

No other secret is needed. In particular, `GH_AW_CI_TRIGGER_TOKEN` isn't: the
review triage reruns the checks with `workflow_dispatch` instead of pushing an
extra commit with a personal token.

### Share the secrets across an organization

In an organization, you can store both tokens once as **organization
secrets** and share them with each repository that uses this baseline,
instead of repeating them per repository. The workflows read them the same
way (`secrets.<NAME>`), and `enable-agentic-workflows.sh` accepts them.

- **Private repositories need a paid plan.** On GitHub Free, organization
  secrets reach public repositories only. A private repository in a Free
  organization needs repository secrets (or the organization moves to GitHub
  Team).
- **Repository secrets win.** A repository secret overrides the organization
  secret with the same name. After sharing, delete the repository copies:
  `gh secret delete <NAME> --repo <owner>/<repo>`.
- **`COPILOT_GITHUB_TOKEN`** is the same token for every repository: it has an
  account permission only and no repository access. Secrets can't be read
  back, so for an existing token, select **Regenerate token** on its settings
  page to get a value to store (the old value stops working). Every
  repository that shares it runs on your Copilot license.
- **`GH_AW_AGENT_TOKEN`** needs the organization as **resource owner** and
  repository access to every repository that shares it. Prefer **Only select
  repositories** and keep that list the same as the secret's; **All
  repositories** is simpler, but then the token can write to every repository
  in the organization as you.

Create each secret: Organization settings → Secrets and variables → Actions →
**New organization secret** → *Repository access*: **Selected repositories**.
Or with the CLI, which needs the `admin:org` scope
(`gh auth refresh -h github.com -s admin:org`) and prompts for the value:

```bash
gh secret set COPILOT_GITHUB_TOKEN --org <org> --visibility selected --repos <repo>
gh secret set GH_AW_AGENT_TOKEN --org <org> --visibility selected --repos <repo>
```

To add another repository later, add it to `GH_AW_AGENT_TOKEN`'s repository
access (the token's settings page → **Edit**) and share both secrets with it.
`--repos` replaces the whole list, so add one repository with the API instead:

```bash
id="$(gh api repos/<org>/<repo> --jq .id)"
for name in COPILOT_GITHUB_TOKEN GH_AW_AGENT_TOKEN; do
  gh api -X PUT "orgs/<org>/actions/secrets/$name/repositories/$id"
done
```

## Turn on the agentic workflows

The workflows ship turned off. Each one checks the repository variable
`AGENTIC_WORKFLOWS` and skips every event unless it's `on`. Until then, the
Copilot Automations keep handling the events, so the two never run on the
same event.

After this change is merged to the default branch and both secrets exist:

```bash
tooling/repo/enable-agentic-workflows.sh owner/repo
```

The script checks the secrets and the lock files on the default branch,
**disables** the five Copilot Automations (SDD intake, Assess intake, SDD
spec-conformance review, SDD review triage, SDD daily dashboard), carries the
dashboard's on/off state over to the `SDD_DASHBOARD` variable, and sets
`AGENTIC_WORKFLOWS=on`. If it can't list the Automations (for example, an
authentication error or a rate limit), it stops without changing anything, so
the old and new automation never run side by side. In a repository without
Copilot Automations (for example, a public one), add `--skip-automations`. Once the workflows have run well for a while, delete
the Automations with `--delete-automations`. The Automation definitions that
used to live in `tooling/repo/automations/` were removed with this change;
the workflows replace them, and the disabled Automations remain in the
Agents tab until you delete them.

Kill switch: `tooling/repo/enable-agentic-workflows.sh --off` sets
`AGENTIC_WORKFLOWS=off`, and every agentic workflow skips its events (to roll
back, also re-enable the Automations in the Agents tab).

The daily dashboard runs on its schedule only when `SDD_DASHBOARD` is `on`.
You can always run it from the Actions tab.

## Models per agent

Every agent names its model explicitly, so a review is always done by a
different model family than the work it checks: everything that develops
(the implementing agents, the intakes that start them, and the dashboard)
runs on Anthropic's Claude Opus 5.5, and every agent that reviews their work
runs on OpenAI's GPT-6.2 Sol (maintainer's choice, 2026-12-21; until then the
implementing agents ran on GPT-6.3 Astra and the reviewers on Claude, #143).
Every model that can take an effort runs at **high**, except review triage's
cheap tier (**medium**). The IDs are exact catalog IDs: `gh aw models` (its
*AWF Model Inventory* lists what the `COPILOT_GITHUB_TOKEN` account can use)
lists `claude-opus-5.5` and `gpt-6.2-sol`; the cloud agent's
`claude-opus-5.5` is in the assigning user's catalog (the Assign dialog's
model picker, or `GET https://api.githubcopilot.com/models` with that user's
token, which also lists each model's effort levels).

| Agent | Runs in | Model | Why | Change it in |
| --- | --- | --- | --- | --- |
| `sdd-developer` | Copilot cloud agent | `claude-opus-5.5`, effort **high** (the Assign dialog and the comment model picker set it; an automated assignment runs the model's default, [see below](#cloud-agent-model-and-effort)) | Development: specify, plan, and implement on the strongest Claude model, a different family than the GPT-6.2 Sol reviewers (maintainer's choice, 2026-12-21) | `model:` in `.github/agents/sdd-developer.agent.md`, and `assign-to-agent.model` and `reasoning-effort` in `.github/workflows/sdd-intake.md` |
| `idea-assessor` | Copilot cloud agent | `claude-opus-5.5`, effort **high** (as for `sdd-developer`) | Development: it writes the assessment artifacts for the go or kill decision; the same model as `sdd-developer` (maintainer's choice, 2026-12-21) | `model:` in `.github/agents/idea-assessor.agent.md`, and `assign-to-agent.model` and `reasoning-effort` in `.github/workflows/assess-intake.md` |
| SDD spec-conformance review (`spec-reviewer`) | gh-aw | `gpt-6.2-sol?effort=high`, threat detection the same | Review: a different family (OpenAI) than the developer (Anthropic), so the review is independent, at high effort for a careful review (maintainer's choice, 2026-12-21) | `engine.model` in `.github/workflows/sdd-spec-review.md` (and `model:` in the agent file for IDE use) |
| SDD review triage (`review-triager`) | gh-aw | Two tiers, chosen per round ([see below](#review-triage-model-tiers)): **strong** `gpt-6.2-sol?effort=high`, **cheap** `gpt-6.2-sol?effort=medium`; threat detection always strong | Review: judges review comments on the developer's work, so also the OpenAI family; the strong tier for decisions, security-relevant changes, and late rounds; the cheap tier for a few short Copilot findings | `TIERS` in the thread snapshot step of `.github/workflows/sdd-review-triage.md` (and the agent file's `model:` for IDE use); the fallback in `engine.model` and `safe-outputs.threat-detection` stay on the strong tier |
| SDD intake, Assess intake | gh-aw | `claude-opus-5.5?effort=high`, threat detection the same | Development: a completeness check and the assignment that starts the developer, on the strongest Claude model at high effort (maintainer's choice, 2026-12-14, #143). It costs 20 to 40 times as much per token as the former Claude Haiku 5.5 at low (20× on cached input, 40× otherwise), and high effort uses more tokens: expect about 35–50 AIC per run instead of 0.8 | `engine.model` in `sdd-intake.md` and `assess-intake.md` |
| SDD daily dashboard | gh-aw | `claude-opus-5.5?effort=high` | Development (it reports open work, reviews nobody's output): the same model as the intakes (maintainer's choice, 2026-12-14, #143): about 45–60 AIC per run instead of 1.1 (43 AIC measured on 2026-12-14), so about 1,300–1,800 AIC a month with `SDD_DASHBOARD=on` | `engine.model` in `sdd-dashboard.md` |
| Copilot code review | GitHub | GitHub's choice, effort **Adaptive** with a maximum of **Balanced** | The model isn't configurable; the effort is (Settings → Copilot → Code review, or `review_effort` in the API). The maximum is UI-only ([manual step 9](#manual-steps)) | `setup-repo.sh` |

How the settings apply:

- **gh-aw workflows** pass `engine.model` to Copilot CLI as `COPILOT_MODEL`
  (check the compiled `.lock.yml`); threat detection uses the same model,
  except in review triage, which pins it to the strong tier.
  A `?effort=low|medium|high` suffix becomes Copilot CLI's
  `--reasoning-effort` (gh-aw v1.4.8 accepts only those three; for `xhigh`,
  use `engine.args: ["--reasoning-effort", "xhigh"]`).
  gh-aw ignores `model:` in imported agent files. `model-routing: false`
  stays set. An unavailable ID fails the run at its first inference request,
  so trigger one cheap live event after a change.
- **IDE use of the custom agents:** a profile's `model:` picks the model
  when you choose the agent in an IDE (`spec-reviewer` and `review-triager`
  name `gpt-6.2-sol`, `sdd-developer` and `idea-assessor`
  `claude-opus-5.5`), but a profile can't set the reasoning effort. Pick
  **High** in the IDE's model or effort picker (exception approved by the
  maintainer on #144).
- **Copilot cloud agent sessions:** see
  [Cloud agent model and effort](#cloud-agent-model-and-effort).
- To change a model, edit the files in the table and this table, run
  `gh aw compile` (a changed agent profile changes every lock file, because
  gh-aw lists each profile's model in it), and run the harness tests:
  `AgentModelTest`, `ModelDocsTest`, and `TriageWorkflowTest` check that the
  settings agree with each other and with this table, and that every
  reviewer stays on a different model family than `sdd-developer`. Then open
  an `sdd:exempt` pull request. Usage bills to the account behind
  `COPILOT_GITHUB_TOKEN` (workflows) or the assigning user (cloud agent).

### Review triage model tiers

Review triage picks a model per round with fixed rules, so a few short
Copilot findings don't pay for the strongest model. After the workflow takes
the lock, the `lock` job writes the round's thread snapshot (`threads.json`)
and routes the round from it, before gh-aw's activation and agent jobs start.
When no thread needs action any more, neither runs.

| Tier | Model | When |
| --- | --- | --- |
| Cheap | `gpt-6.2-sol?effort=medium` | All of these: at most 3 threads need action; each is a Copilot code review thread without replies, with at most 1,000 characters of prose outside code blocks (4,000 in all, so a suggestion block fits); no thread is security-relevant; the round is round 1 or 2 |
| Strong | `gpt-6.2-sol?effort=high` | Everything else, in particular: a person's `triage:` reply waits (a decision or `triage: explain`), in an unresolved or a resolved thread; round 3 (the last before the limit) and later; a thread that a person or the spec-conformance review started; a security-relevant thread |

A thread is **security-relevant** when its path, or a path or file name in
its comments, is in `.github/`, `.specify/`, `.agents/`, `tooling/ci/`,
`tooling/repo/`, or `tooling/speckit/`, is `AGENTS.md`, `CODEOWNERS`, a
`Dockerfile`, or a dependency manifest or lock file; when such a path or file
name has a part naming auth, security, secrets, crypto, credentials, or
permissions (for example `src/auth/` or `crypto.ts`); or when a comment
mentions security, secrets, credentials, permissions, injection,
vulnerabilities, exploits, or a CVE. Threat detection always runs on the
strong tier. The run's summary page and the round summary comment's last line
name the tier and why.

Why `gpt-6.2-sol` at medium effort for the cheap tier (maintainer's choice,
2026-12-21): every review runs on GPT-6.2 Sol, in the OpenAI family,
independent of the developer's Claude family, and the cheap tier keeps its
medium effort. Medium effort saves only 15 to 37% on Sol (below), because
input tokens, not reasoning, dominate a round's cost. From 2026-12-14 to
2026-12-21 the tiers were `claude-opus-5.5` at high and `claude-sonnet-5.5`
at medium (#143).

How the earlier tiers were chosen (2026-12-11, when the developer ran on
Claude and the tiers were `gpt-6.2-sol` at high and `gpt-6.1-terra` at
medium): in offline replays of four past rounds (local Copilot CLI with the
workflow's prompt and profile), `gpt-6.1-terra` made the same or better
decisions than `gpt-6.2-sol` at high effort for 5 to 10 AIC instead of 21 to
38. `gpt-6-luna` and `gpt-5.6-luna` cost 1 to 4 AIC but applied suggestions
literally: they relabeled measured costs to the wrong model and changed a
diagram that needed a person's check. `gpt-6.2-sol` at medium effort saved
only 15 to 37%.

To change a tier, edit `TIERS` (and the limits next to it) in the thread
snapshot step of `.github/workflows/sdd-review-triage.md`, keep the strong
tier equal to the fallback in `engine.model` and to
`safe-outputs.threat-detection`, update the *Models per agent* table, run
`gh aw compile`, and run the harness tests (`TriageWorkflowTest` and
`ModelDocsTest`). A change to the **strong** tier also changes the
spec-conformance review: set `engine.model` in
`.github/workflows/sdd-spec-review.md` to the same value (with its effort),
and `model:` in `.github/agents/spec-reviewer.agent.md` and
`review-triager.agent.md` to its model ID; `TriageWorkflowTest` checks all
of them. A change to the cheap tier alone touches only `TIERS` and the table.

### Let review triage run your checks and read sources

Review triage verifies a fix before it pushes it, with the repository's
checks (procedure step 4 in `.github/agents/review-triager.agent.md`). Its
agent runs unattended (`--no-ask-user`), so the Copilot CLI denies every
shell command that isn't in `tools.bash`, and every URL, with
`Denied, no one to approve …`. The template allows only its own stack:
`git`, `python3`, and `python`. With checks in another language, triage
can't verify its fixes and escalates them instead (#131).

> **Allegro:** every Allegro check starts with `uv`, so triage also allows
> `"uv:*"`, installs uv with the version and pinned action that CI uses (the
> runner image has none), installs CI's pinned Node.js 24.22.3 in a pre-agent
> step, and allows the `python`, `node`, `github`, `terraform`, and
> `playwright` ecosystems for the packages, the managed Python builds,
> Terraform, and Chromium that the checks download, plus `local`, because the
> browser tests drive the management app on localhost. The maintainers
> approved this allowlist on 2026-12-14. A misled agent could install a package
> outside the hashed locks; threat detection, the read-only token, the patch
> size limit, and the protected files (`uv.lock`, `pyproject.toml`,
> `package.json`) still limit what triage can push. Checks that need Docker or
> Windows stay CI-only ([CHANGELOG](../CHANGELOG.md)).

**Your project checks.** For each command your `Project checks` job runs
(`.github/workflows/ci.yml`), add its name to `tools.bash` in
`.github/workflows/sdd-review-triage.md`, for example `"npm:*"`,
`"pwsh:*"`, `"dotnet:*"`, `"go:*"`, or `"make:*"`. The CLI matches rules
on the command name only: `shell(pwsh -File tools/check.ps1)` never
matches, and `"pwsh:*"` allows any `pwsh` command. That grants no more
than `"python3:*"` already does inside the sandbox; the firewall, the
read-only token, threat detection, and the safe outputs stay the limits.
The runner image already has the common toolchains (`node`, `dotnet`, `go`,
`java`, `pwsh`). When a check installs packages (`npm ci`,
`dotnet restore`, `go mod download`), also allow its registry with an
ecosystem identifier in `network.allowed` (`node`, `python`, `dotnet`,
`go`, `java`, …; see gh-aw's
[network reference](https://github.github.com/gh-aw/reference/network/)):

```yaml
network:
  allowed: [defaults, node]
tools:
  bash: ["git:*", "python3:*", "python:*", "npm:*"]
```

**External sources.** When reviews should be checked against external
documentation, add those hosts to `network.allowed` and uncomment
`web-fetch:` under `tools` (the workflow has a commented example).
`web-fetch` is gh-aw's fetch tool: GET only, and the firewall re-checks
redirects. Don't add `curl`: `network.allowed` doesn't make it work (gh-aw
passes no `--allow-url`, so the CLI still asks to approve each URL), and it
could also send data. A domain also covers its subdomains. Fetched pages are
untrusted data, like review comments.

After either change, run `gh aw compile` and commit both workflow files.
The spec-conformance review needs neither: it reads the diff and the
artifacts with read-only commands, checks citations rather than sources, and
never runs checks.

**When something is denied.** After each round, a step in the agent job
scans its log for what the CLI denied, and the `denied` job posts one 🔔 on
the pull request that names the fix for each command or host, once per pull
request ([notifications](#notifications)). It reads the CLI's denial blocks
(`Denied, no one to approve shell command (…)` or `… URL (…)`, which Copilot
CLI 1.0.115 and later print; gh-aw 1.4.8 pins 1.0.115, while 1.0.103 didn't
name what it denied) and needs a structured denial in the session's events
too. For `curl` or `wget` it points to `web-fetch` instead, and for `gh` it
explains that the sandbox has no GitHub token. Shell built-ins and file or
text utilities (`cd`, `rm`, `sed`, …) get no notice: the CLI names them
when it denies a compound command such as `cd dir && …`, they aren't
project checks, and triage has its own file tools. They stay in the step
summary and the `denied` job's log. The names are suggestions
from the agent's run: allow a command only when it really is one of your
checks. If GitHub refuses the comment, the `denied` job fails with the
request's method, path, HTTP status, GitHub's reason, and the token
permissions the endpoint accepts, never the comment itself.

### Cloud agent model and effort

The implementing agents run on `claude-opus-5.5` at **High** effort
(maintainer's choice, 2026-12-21). From 2026-12-14 to 2026-12-21 they ran on
GPT-6.3 Astra (#143); the evidence below was gathered on Claude Opus 5.5 and
still describes how GitHub picks a session's model and effort.

Verified live on 2026-12-08 (throwaway issue #64 and its pull requests,
compared with the sessions of #37 to #40 and #61). Each cloud agent session
runs as an Actions run (**Running Copilot cloud agent** for an assignment,
**Addressing comment on PR #N** for an `@copilot` comment). Its log shows what
the session got, for example (a Claude Opus 5.5 session from that day):

```text
[cca-engine] Model resolution: env="sweagent-capi:claude-opus-5.5" settings="sweagent-capi:claude-opus-5.5" → resolved="claude-opus-5.5"
[cca-engine] Reasoning effort resolution: env="" settings="(not set)" → resolved="medium"
```

`GET /agents/repos/<owner>/<repo>/tasks/<task-id>` (the agent tasks API) also
lists each session's `model` and `usage` (AI credits × 10⁹).

| Entry point | Model | Effort |
| --- | --- | --- |
| SDD intake or Assess intake assigns the agent (gh-aw `assign-to-agent`, `SDD_INTAKE_ASSIGN=auto`) | `assign-to-agent.model`: `claude-opus-5.5`. It overrides the agent profile's `model:` | **The model's default** (medium for Claude Opus 5.5). gh-aw forwards `reasoning-effort: high` as `agent_assignment.reasoning_effort`, but GitHub ignores it (also as `reasoning_level`). It stays set so it applies once GitHub honors it. Workaround: the Assign dialog (below) |
| `@copilot` comment on the pull request, including the automatic continuation's `@copilot continue` | The model of the task it joins (`claude-opus-5.5` from the intake or the dialog), but **without the custom agent**: every such session logs "Proceeding without custom agent." So the agents' rules live in `.github/copilot-instructions.md`, which every cloud agent session gets in its prompt, and the profiles only point there ([one source for the rules](#one-source-for-the-agents-rules)). A comment posted through the API can't choose a model, so a task started on GPT-6.3 Astra before 2026-12-21 continues on Astra until a person picks Claude Opus 5.5 and High in the comment box's model picker | The task's effort: **high** after a dialog start at High (#81), the model's default after an intake start |
| `@copilot` comment that starts a new task (seen after someone reassigned Copilot in the UI without choosing a model or agent) | **Auto** (for example `gpt-6-luna`), without the custom agent | The default. Workaround: pick Claude Opus 5.5 and High in the comment box's model picker |
| Assign to Copilot dialog, the model picker below the pull request comment box, the Agents tab, or GitHub Mobile | What you pick | What you pick |

Verified on #81 (2026-12-08, on Claude Opus 5.5): a dialog assignment with
`sdd-developer`, Claude Opus 5.5, and High logged
`Selecting custom agent "sdd-developer"` and `resolved="high"`; a later
`@copilot` comment without a model choice logged
`Proceeding without custom agent.` and `resolved="high"`. Earlier follow-ups
on intake-started tasks (#63, #65) also ran without the custom agent, at
medium.

To get high effort, start or continue the work yourself in one of the
pickers. Two paths are verified (2026-12-08):

- **Start a feature:** on the issue, choose **Assign** → **Copilot**. The
  dialog has pickers for the repository, the branch, the custom agent, the
  model, and the effort (up to **Extra High**). Pick `sdd-developer` (or
  `idea-assessor` for an idea), **Claude Opus 5.5**, and **High**, instead of
  adding `sdd:ready` (or `assess:ready`).
- **Implementation:** answer the approval question on GitHub.com with
  `@copilot approve`, and choose **Claude Opus 5.5** and **High** in the comment
  box's model picker before you send it. The approval's 🔔 notification
  repeats this.

The automated `sdd:ready` and `assess:ready` intakes run at the model's
default effort, because GitHub ignores the effort an API assignment asks for.
When you reassign Copilot in the UI, pick the model and agent again, or later
`@copilot` comments run on Auto.

**Cost.** Claude Opus 5.5 costs half as much per token as GPT-6.3 Astra
($4 input, $20 output per million tokens, against $8 and $40): #81's first
Opus session at High cost about 95 AIC, and a near-empty one 30–34 AIC.
The one measured GPT-6.3 Astra session at High (throwaway #145,
2026-12-14: specify up to the first clarify gate, about 3 minutes) cost
109 AIC. Earlier, Claude Sonnet sessions cost 18–58 AIC (11 sessions in the
first feature run). Check the agent tasks API before you plan a budget.

### One source for the agents' rules

`@copilot` follow-ups and automatic continuations run without the custom
agent, so the `sdd-developer` and `idea-assessor` rules live in one place
that every Copilot cloud agent session gets in its prompt: the
*SDD agents' rules* section of
[`.github/copilot-instructions.md`](../.github/copilot-instructions.md). It
has one part per agent: *Implementing an SDD feature* and *Assessing an
idea*.

- **The profiles are thin.** `.github/agents/sdd-developer.agent.md` and
  `idea-assessor.agent.md` keep their front matter (name, description,
  model, tools), which the Assign dialog and the intakes use, and their body
  only points to their part. The automatic continuation's
  `@copilot continue` comment names it too.
- **Why not a separate file.** A path-specific file
  (`.github/instructions/*.instructions.md`, even with `applyTo: "**"`)
  reaches a cloud agent session only when the model chooses to read it: the
  session gets a list of such files and reads them before changing code.
  Seen live on throwaway #120 (2026-12-11): one follow-up read the file and
  followed it, and the next one, which only replied, never opened it.
  `copilot-instructions.md` is always in the prompt.
- **The files are explicitly requested.** A cloud agent session writes new
  Markdown files only when they're explicitly requested. On #120, follow-ups
  without the custom agent (on Auto) stopped before planning and asked for a
  request naming `plan.md` and `tasks.md`, even when the rules said to create
  them without asking. So the rules say the repository explicitly requests
  every Spec Kit and assessment artifact by path. With that wording, the next
  follow-up resumed from the ledger, planned, ran analyze, and stopped at a
  human gate.
- **Who else reads it.** Copilot code review and Copilot CLI in the agentic
  workflows (the intakes, the spec-conformance review, review triage, and
  the dashboard) load the same file, so the section opens with a scope
  guard: they follow their own instructions and ignore it.
- **Profiles load from the default branch.** A session started with a
  custom agent uses the profile on the default branch, even when the
  assignment's `baseRef` (or the agent tasks API's `base_ref`) names another
  branch; its checkout, and so `copilot-instructions.md`, comes from that
  other branch. Seen live on 2026-12-11 (throwaway #122 and #125): both logs
  showed `Using "sdd-developer" (sdd-developer <default branch commit>)`.
  A profile change takes effect only after it merges.
- **One marked block.** The section sits between `<!-- sdd-agents:start -->`
  and `<!-- sdd-agents:end -->`, so a [template upgrade](versioning.md)
  replaces it as a unit. Keep a repository's own instructions outside the
  markers.
- **To change a rule,** edit only that block. `Harness checks` runs
  `tooling/tests/test_agent_rules.py`, which fails when the markers are
  missing or hold more than the section, when a profile's body grows past
  1,000 characters or loses its pointer, when the key rules (approval
  before implementing, the explicitly requested files, no gates of the
  agent's own, `report_progress`, `gates.py budget`, reopening gates,
  merging `main`, the finish report, assessment-only writes) go missing, or
  when another agent profile or instructions file, or the rest of
  `copilot-instructions.md`, gets a second copy.

### Session time limit and budget

A cloud agent session that runs on GitHub Actions (issue assignment, an
`@copilot` comment) ends at the `copilot-setup-steps` job's
`timeout-minutes`, setup included. 59 is the maximum, and the session is
cancelled when it runs out: anything it hasn't pushed is lost. So the agent
works in small, pushed steps and stops early:

- **One pushed commit per task.** Each task is a Conventional Commit with the
  task ticked `[X]` in `tasks.md`, pushed right away (`report_progress` in a
  cloud session; the agent can't run `git push` there).
- **One phase per session.** `gates.py progress` names the session's scope:
  the open tasks of the `tasks.md` phase that holds the next open task, at
  most 10. Long runs also lose quality near context compaction, which is why
  Spec Kit recommends bounded runs.
- **A time budget.** The first setup step writes `SDD_SESSION_START` to
  `GITHUB_ENV`, and Copilot sets the session limit in
  `COPILOT_AGENT_TIMEOUT_MIN`. After the checkout, a second step copies the
  start to `.specify/extensions/agentic/.runtime/session-start` (gitignored)
  and `/tmp/sdd-session-start`, which `gates.py budget` reads when its
  environment lacks the variable, as a hook's may. `gates.py budget`
  reports the minutes left and exits non-zero under a 12-minute reserve,
  enough to merge `main`, run the tests, push, and refresh the status block.
  The agent checks it before each task and before each clarify, analyze, or
  converge round. Without a recorded start (a local or live session)
  there's no time limit; the phase bound still applies.
- **A check that doesn't depend on the agent.** The model can skip a step:
  on throwaway #128, a first session posted its clarify round without
  running `gates.py budget`. So the `agentic` extension also declares a
  `post_tool_use` runtime event, which Spec Kit writes into
  `.github/hooks/speckit.json` as a Copilot `postToolUse` hook. After every
  tool call, the runtime runs `gates.py budget --format hook`
  (`speckit.agentic.budget`), with no model involved. While time remains, it
  adds only the minutes left to each push's result (a tool whose name ends
  in `report_progress`; the cloud agent may namespace its tools). Under the
  reserve, it adds a ⏱️ stop notice to the tool's result, once per minute
  left for each identified agent. Calls without an agent ID use the root
  throttle. The agent then pauses cleanly. It prints nothing without a
  recorded start, never fails the tool call, and costs a Python start per
  tool call. It runs after tool calls that succeed (`postToolUse`); a
  failing command still counts as a successful tool call, so only
  tool-level errors (`postToolUseFailure`) and payloads over Spec Kit's
  1 MiB event limit skip it, and the next tool call checks again. The
  explicit `gates.py budget` steps in the loops stay. Cloud agent sessions
  read the hooks file from the default branch only, so a change to it takes
  effect after it merges.
- **Confirmed in cloud agent sessions.** On throwaway #136 (a cloud agent
  session on `main`), the push's result ended with `Session time budget:
  58 of 59 minutes left (reserve 12).`, and the hook ran after every tool
  call in the checkout, reading `SDD_SESSION_START` from its environment.
  The cloud agent passes the push tool to hooks as
  `engine-tools-report_progress`, which is why the hook matches any name
  ending in `report_progress`: on throwaway #133, before that match, the
  push got no note. To check how the hook ran, each run appends one line to
  the gitignored `.specify/extensions/agentic/.runtime/budget-hook.log`:
  the time, tool name, working directory, where the session start came
  from (`env`, `file`, `tmp`, or `none`), the minutes left, and what it
  said (`note`, `stop`, or `none`). It never logs other payload content and
  keeps the last 200 lines, even when hook runs overlap. To inspect it, run
  `cat .specify/extensions/agentic/.runtime/budget-hook.log`; no file means
  the hook didn't run in the checkout.
- **A clean pause.** When the scope or the budget is used up, the agent
  merges `main`, logs `paused after T0xx: <reason>` in the ledger, keeps
  `awaiting=agent`, pushes, and refreshes the status block, which shows
  ⏸️ **Paused** and the task count. Comment `@copilot continue` to start the
  next session; it resumes from the ticked tasks.

If you add slow setup steps (installing a toolchain, warming caches), their
time comes out of the agent's 59 minutes.

### Automatic continuation

With the repository variable `SDD_AUTO_CONTINUE` set to `on`, a paused
implementation continues by itself, so a large feature runs session after
session without a person:

- **How.** The triage sweep (`tooling/ci/auto_continue.py`, from the
  default branch, on pull request activity and a best-effort schedule) posts one
  `@copilot continue: run /speckit-agentic-start <issue> ...` comment with
  `GH_AW_AGENT_TOKEN`. It comes from the token's owner, so Copilot starts
  the next session as for any maintainer comment. That session keeps the
  task's model and effort but not the `sdd-developer` agent; the repository
  instructions carry its rules. No extra token permission is needed, but
  the token's owner must have write access and must not be in
  `GH_AW_GITHUB_BLOCKED_USERS`; otherwise the sweep relays nothing and warns.
- **When.** On an open Copilot pull request (`copilot/*`) whose ledger has
  `implement` or `converge` `in-progress`, `awaiting=agent`, implementation
  approved, and no open questions, once every Copilot Actions run for the
  branch has completed. A session cancelled at the time limit counts like a
  clean pause. Each relay names the run it follows, so one session end gets
  one comment.
- **When the sweep arrives early.** If the last ledger entry records a
  pause with tasks or convergence left and Copilot is still running, an
  activity or scheduled sweep can start **SDD continuation wait** for that
  PR. It checks immediately and then every 30 seconds for up to five
  minutes, outside the review queue. It reads session status after checking
  comments, so shutdown during verification doesn't cost another sleep.
  Ordinary progress pushes don't start waits. The job skips reruns and
  disabled settings before allocation; padded settings are checked in the
  script. When all sessions finish, it requests a fresh **SDD triage sweep**
  on the default branch. Only that sweep can relay, after checking the
  current settings, branch, paused revision, session and eligibility again.
  A visible trusted manual `@copilot continue` takes precedence even before
  the new session appears. No project CI name, green result or Copilot
  completion event is required.
- **Guards.** At most 8 automatic sessions per approval. The ticked tasks
  (or, in converge, the passes) must rise between relays. A relay that
  Copilot doesn't pick up within 20 minutes stops. It never relays while a
  human gate or questions are open, including when an escalated review sets
  `sdd:needs-input`. The sweep gives queued and active review triage priority
  over a continuation. When continuation stops, it posts one 🔔 to the
  requester and the maintainers; comment `@copilot continue` to go on.
- **What you see.** The status block shows 🔁 **Continues automatically**
  (how many of the 8 automatic sessions are used), with the manual
  `@copilot continue` fallback if no session starts within about 20 minutes, and the pull request timeline shows each relay comment. After a
  stop, it shows ⏹️ **Automatic continuation stopped** with the reason and
  the manual hint. `SDD gates` renders this from the sweep's own decision
  and trust rule (only relays by people with write access who aren't in
  `GH_AW_GITHUB_BLOCKED_USERS` count), reading Copilot's runs for the
  branch with `actions: read`. When the sweep stops continuation while the
  block still shows 🔁, it reruns `SDD gates` to refresh it.
- **Cost.** The wait uses Actions minutes, not AI credits or one of the
  eight sessions. Allow for five minutes of polling plus job setup and the
  return sweep in a private repository. Runner queue time can delay either
  job. Each Copilot session costs its own AI credits on the task's model:
  about 30–34 AIC for a near-idle Claude Opus 5.5 session, more for a
  working one
  ([cost](#cloud-agent-model-and-effort)).

It's off by default. `SDD_AUTO_CONTINUE=on tooling/repo/setup-repo.sh owner/repo`
turns it on, or set the variable in Settings → Secrets and variables →
Actions → Variables. This repository uses `on`.

**Recovery.** Check the **SDD triage sweep** summary and the **SDD
continuation wait** log for the PR number. If no sweep saw the pause, the
wait expired, a dispatch failed or the current state couldn't be verified,
the waiter never posts a comment or starts another wait. Normal activity
and scheduled sweeps can still recover the PR. To recheck immediately, run
**SDD triage sweep** on the default branch with just the PR number; leave
`handoff` and `requested_at` blank and review wait off. If no session starts after
about 20 minutes, check for a pending session, relay or human gate before
commenting `@copilot continue` once. Don't re-run the wait to extend it.

**Upgrading an existing repository.** Bring `sdd-triage-sweep.yml` and
`sdd-continuation-wait.yml` under `.github/workflows/` onto the default
branch together with the matching `tooling/ci/` helpers via the
[template upgrade](versioning.md#upgrade-a-repository-created-from-the-template).
`triage_sweep.py` imports `auto_continue.py`, `continuation_wait.py` and
`triage_decisions.py` at startup, even when no grouped decision is pending.
Keep `notify.py` in sync for continuation stop notices.
Include the sweep tests and `.github/actionlint.yaml` with the upgrade.
The pinned actionlint v1.7.12 predates `queue: max`; the configuration
ignores only that key's diagnostic for the sweep. The replay tests check its
value and location. Confirm your Actions host supports larger queues; do not
silently switch to replacing pending writers. Keep `AGENTIC_WORKFLOWS=on`
and your existing continuation opt-in. No new secret or CI rename is needed.
Update open branches that still run an older review waiter when prompted.

### Automatic CI recovery

> **Allegro:** not enabled. The policy below is an example, not a mapping
> for Foundation CI. This upgrade does not add a recovery policy, change
> the CI run name, or provision a label, environment or secrets on GitHub.

**Off by default.** This is separate from `SDD_AUTO_CONTINUE`. It handles
failed required project checks **after** implementation and convergence, even
when there are no review threads. It only considers ready, same-repository
`copilot/*` PRs with a verified implementing session and one approved, complete
SDD feature. It yields to human gates, manual work, active sessions and
review triage. It never makes a PR ready, merges or deploys it.

After a successful sweep on the default branch, recovery checks the same
PRs as discovery. When discovery was skipped, only a person's comment on
an open PR or a numbered manual sweep can supply one direct target.
Review waits, continuation handoffs and failed or empty lookups never use
that fallback. Recovery remains a separate protected job.

**Choose the checks first.** Review `.github/sdd-ci-recovery.json` on the
default branch. This example is a policy, not a workflow to run:

```json
{
  "workflows": [
    {
      "path": ".github/workflows/project.yml",
      "target": "merge",
      "required": {
        "Required summary": {
          "Integration (Windows)": ["Run integration tests"],
          "Integration (Linux)": ["Run integration tests"]
        },
        "Build": {"Build": ["Compile"]}
      }
    }
  ]
}
```

Use literal workflow paths and exact job names as GitHub displays them,
including matrix values. A direct required check maps to itself. A required
summary maps to the jobs that feed it, not itself. Each list names only the
build or test steps that can justify a repair, never setup or provisioning.
Don't reuse a contributor in multiple mappings. No wildcards. Choose only
workflows whose jobs **and their dependents** are safe to rerun, with no
publishing, deployment or other external side effects. A workflow display
name isn't an authorization rule.

Only `pull_request` runs qualify. GitHub must confirm the check is required
for this PR. The workflow file must match its reviewed default-branch
version at the head **and the current test merge**, even for head checkout.
Pick one target per file:

- **`merge`** for the default PR checkout. Include the exact top-level line
  `run-name: sdd-ci-merge-${{ github.sha }}` in that reviewed workflow.
  Recovery checks the generated title on every attempt and verifies both
  parents of the current test merge. A PR title or a linked PR entry is
  not proof. A [rerun reuses the original SHA and ref](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs);
  after base drift, get fresh PR CI instead of rerunning an old merge.
- **`head`** only for a reviewed workflow that explicitly checks out and
  tests `github.event.pull_request.head.sha`. A matching run head alone
  does not establish the workflow source. With the same `run-name` line
  above, the title must name the same original test merge as GitHub's
  `head_commit`; a title alone is workflow-controlled, so a missing
  `head_commit` or one that only names the PR head requires fresh CI.
  Recovery checks the original merge's head parent
  and workflow blob, even if the base has since restored the reviewed file.
  A missing source, different blob or competing merge check blocks action.

Before requesting reviews or verifying a repaired PR, recovery reads the
base branch's active rulesets independently of the reported check list.
Every expected context must report, with its required provider if specified.
Only a matching current merge result supersedes a head result; a head-only
check remains required. A check and a commit status are distinct. If the
branch has only classic protection, uncovered classic requirements or
uncertain coverage, verify manually. No Administration permission is needed
or requested. Change requests on older commits still count until dismissed
or superseded by the same reviewer's approval.

**Opt in on GitHub.com only after reviewing the policy and cost:**

1. Install the current sweep, helpers, agent rules and the `sdd:ci-tracked`
   label ([upgrade notes](versioning.md#automatic-ci-recovery)). Run
   `python3 -m unittest discover -s tooling/tests -p 'test_ci_recovery*.py' -v`
   offline. These fixtures exercise the real command with a fake transport;
   they don't establish that your repository permissions or live CI work.
2. Under **Settings → Environments**, create `sdd-ci-recovery`, restrict
   **deployment branches and tags** to the exact default branch (no tags
   or PR refs), and add a private, independent signing secret named
   `SDD_CI_STATE_KEY` there. Use at least 32 random bytes encoded as text
   (the helper rejects values shorter than 32 bytes). Never put it in the
   repository, organization secrets or logs, and don't reuse a token. Leave
   recovery off if you cannot enforce the branch restriction. The job uses
   `deployment: false`; it doesn't create a deployment.
3. The recovery job uses `GITHUB_TOKEN` with Actions and Pull requests write,
   Checks, Contents, Issues and Commit statuses read (`statuses: read` is
   needed for status contexts). For live settings checks only, store a
   **separate** `SDD_CI_VARIABLES_TOKEN` in the same restricted environment:
   one repository, **Variables: read** and implicit Metadata read, no writes.
   Do not grant the shared `GH_AW_AGENT_TOKEN` extra permissions. The relay
   uses its [usual permissions](#secrets-for-the-agentic-workflows) for
   identity, repair comments and review requests. Its owner must have
   write access and not be blocked. Missing, reused or denied credentials
   block recovery rather than falling back to stale settings. Keep
   `SDD_MAINTAINERS` current (otherwise individual `CODEOWNERS` are used).
4. Use **repository** Actions variables, not environment overrides. Keep
   `AGENTIC_WORKFLOWS=on` and set `SDD_AUTO_FIX_CI=on` **last**. Use literal
   lowercase `on`. Live values for the switches, limits, maintainers and
   `GH_AW_GITHUB_BLOCKED_USERS` must match the queued job. Setup scripts
   do not enable this feature.

| Optional variable | Default | Meaning |
| --- | --- | --- |
| `SDD_CI_RETRIES` | `1` | One retry per workflow and tested revision; `0` requires manual handling, never direct repair. |
| `SDD_CI_FIX_ROUNDS` | `3` | Maximum automatic repair requests per PR, `0` through `3`. `0` permits retry only. |

**Costs and limits.** A separate five-minute maximum job runs per resolved
PR after the sweep when enabled. Existing activity and the best-effort
schedule wake it; add a custom CI display name to the sweep's
`workflow_run.workflows` list for quicker observation. There is no extra
polling loop or delivery-time guarantee. Each retry consumes runner time for
the failed jobs and their dependents. The lifetime caps are **four automatic
retry requests and three repair sessions per PR**, not four jobs. Manual
equivalent retries count as evidence without consuming an automatic request.
New pushes, reapproval and toggling settings don't reset the counts.
Repairs and independent reviews consume their usual credits; review requests
are limited to one per missing reviewer per repaired head. See
[the recovery process](process.md#post-convergence-ci-recovery) for stops
and manual handling.

**Disable** by setting `SDD_AUTO_FIX_CI=off`. This prevents new recovery
actions, not cancellation of work already accepted. Preserve the signing
key, status and label while reconciling tracked PRs; see
[rollback](versioning.md#automatic-ci-recovery).

### Intake assignment

The repository variable `SDD_INTAKE_ASSIGN` chooses how the SDD intake
(`sdd:ready`) and the Assess intake (`assess:ready`) start Copilot.
`tooling/repo/setup-repo.sh` sets it: to the `SDD_INTAKE_ASSIGN` environment
variable when you pass one. Without an override, setup keeps the current
value or sets `auto` if the variable is absent; if it cannot read the
current value, it warns and leaves the variable unchanged. Setup and both
intakes accept `auto` and `manual` regardless of case. To change it later, run
`gh variable set SDD_INTAKE_ASSIGN --body manual` (or `auto`).

| Value | After its checks, the intake… |
| --- | --- |
| `auto` (the default; also when unset or any value other than `manual`, in any letter case) | Assigns Copilot with the `sdd-developer` (or `idea-assessor`) agent and Claude Opus 5.5, as the account behind `GH_AW_AGENT_TOKEN`: that account's Copilot catalog must have `claude-opus-5.5`, and the sessions bill it. Hands-off from any device, but the session runs at the model's default effort, not High. |
| `manual` | Labels the issue (`sdd:specify` or `assess:running`) and comments as usual, but doesn't assign Copilot. Instead it posts a 🔔 mention: "Ready: assign Copilot from the issue (**Assign** → **Copilot**) with the `sdd-developer` agent, Claude Opus 5.5, and High". A maintainer then assigns Copilot from the issue's dialog, which sets the effort. |

Both values run the same checks first: the author gate and conversation lock,
the completeness check, and the `needs-info` round. With `manual`, the
intake's `assign-to-agent` output is `staged` (only previewed in the run's
summary), so no assignment happens even if the intake agent asks for one.

**Recommended: `manual`** when you want the strongest runs. A task keeps the
effort it started with: on #81 (2026-12-08) a dialog assignment at High ran
`resolved="high"`, and a later `@copilot` comment without a model choice ran
`resolved="high"` too, so one choice in the dialog covers the clarify and
analyze answers and the approval. With `auto` every session of the task runs
at the model's default effort, because GitHub ignores the effort the intake
asks for. The cost of `manual` is one step on GitHub.com (or anywhere the
dialog offers the effort picker) per feature or idea, and High effort uses more
AI credits per session (#81's first session: about 95 AIC). Keep `auto` for
hands-off starts from any device.

### Reasoning effort, measured

These measurements predate #143: they measured the models named in each row,
not the current ones (Claude Opus 5.5 for development, GPT-6.2 Sol for
reviews, since 2026-12-21). Measurements of the #143 models (2026-12-14, the
pull request for #143): a GPT-6.3 Astra developer session 109 AIC, a Claude
Opus spec review 168 AIC on a 29-file pull request, a Claude Opus strong-tier
triage round 112 AIC for 2 threads, Sonnet cheap-tier replays 9 and 14 AIC, a
dashboard run 43 AIC; all on high effort except the cheap tier. The expected
costs are in
[Models per agent](#models-per-agent) and
[Cloud agent model and effort](#cloud-agent-model-and-effort).

The effort levels were tuned during the first real feature run (#37
and #38, in parallel, plus harness pull requests #41 to #46) on 2026-12-07.
Numbers come from `gh aw logs` and `gh aw audit` (AI credits, AIC) and from
the Actions run times. "Before" is the model's default effort.

| Workflow | Before | After | What we saw | Decision |
| --- | --- | --- | --- | --- |
| SDD intake, Assess intake (`claude-haiku-5.5`) | 0.6–0.9 AIC, about 5 min (3 runs) | `low`: 0.8 AIC, 5.5 min | Same decisions. Runner setup dominates the time | Keep `low` |
| SDD daily dashboard (`claude-haiku-5.5`) | 0.9 AIC, 5.0 min | `low`: 1.1 AIC, 4.8 min | No measurable difference | Keep `low` |
| SDD spec-conformance review (`gpt-6.2-sol`) | 17–40 AIC (average 28), about 6 min (5 runs) | `high`: 19–52 AIC (average 34), about 7 min (4 runs) | Scales with the diff. On #40 it found four blocking gaps that Copilot code review missed, among them tests that only checked configuration strings and a required check that could pass without reviewing | Keep `high` |
| SDD review triage (`gpt-6.2-sol`) | 47 AIC for 1 thread, 7 min | `high`: 60–88 AIC per round for 2–7 threads (13–37 AIC per thread), about 11 min | Sound decisions: it caught a real bug in a fix (`convert_to_draft`), rejected incorrect claims with evidence, and escalated design choices. A round queued behind another, with nothing left, still cost 13 AIC | Keep `high` for the strong tier; simple rounds run on the [cheap tier](#review-triage-model-tiers), and a round with nothing left no longer runs the agent |
| Copilot code review (GitHub) | Adaptive, no maximum: on #45 it chose **Max** (12 models at xhigh), ran 31 min, and lost the review to `401 credential expired` | Adaptive with a maximum of **Balanced**: 2–5 min per review (4 reviews); a Balanced review of all of #45 (about 500 lines) took 15 min. All posted | Balanced still found the defects that the triage rounds then fixed | Keep Adaptive, maximum **Balanced** (UI only: Settings → Copilot → Code review → *Maximum review effort*) |
| Copilot cloud agent (`claude-sonnet-5.5`, then `claude-opus-5.5`) | Medium (the default) | Not configurable by API ([see above](#cloud-agent-model-and-effort)) | Historical measurements on `claude-sonnet-5.5`: specify plus clarify round 1 took about 2 min; an answer to the next question or the approval took about 1.5 min; approval to implement plus converge took about 2 min. 18–58 AIC per session | Switched to `claude-opus-5.5` with high effort requested (2026-12-08, maintainer's choice) |

The human gates, not the agents, set the pace. Each of the six answers in
this run waited between 35 minutes and 2.5 hours. After an answer, the agent
work it started finished within about 20 minutes: about 2 minutes for a cloud
agent step, and about 17 minutes from **Ready for review** to the end of the
spec review, Copilot code review, and the first triage round.

## Notifications

When work starts waiting on a person, a deterministic step
(`tooling/ci/notify.py`, no AI) posts **one** comment that @mentions the
requester and the maintainers. GitHub delivers it to the web, email, and
GitHub Mobile like any mention.

| Waiting on | Where | Posted by |
| --- | --- | --- |
| Clarify or analyze questions, the approval question, assessment questions, or the verdict (the ledger says `awaiting: human`) | The pull request | `SDD gates` |
| Escalated review threads | The pull request | `SDD gates` (the triage dispatches it after each round) |
| Missing information in a new issue (`sdd:needs-info`, `assess:needs-info`) | The issue | The intake's `notify` job |
| A pull request that's ready for review | The pull request | `SDD gates`: requests reviews from the maintainers other than the author. For Copilot's pull requests (`copilot/*` branches) it also mentions the requester and any maintainer it couldn't request (GitHub can't request the author, and Copilot's pull requests are authored by the person whose token assigned it). |
| Copilot's draft pull request whose ledger passed every gate. A cloud agent session can't mark it ready itself | The pull request | `SDD gates`: mentions the requester and the maintainers to select **Ready for review**, once per draft round (until it's converted back to draft) |
| A pull request that conflicts with its base branch. GitHub runs no pull request checks (CI, SDD gates) on it until the conflict is resolved, so nothing else would say why | The pull request | `SDD conflicts` (`.github/workflows/sdd-conflicts.yml`), on every push, which checks every open pull request that isn't a draft (Copilot's drafts merge the base branch when their session resumes). Once per head commit; for Copilot's pull requests it gives the one comment that asks Copilot to merge the base branch |
| A pull request that still runs an older copy of the review automation. Pull request events run review triage, the spec-conformance review, and the triage sweep's review waiter from the pull request's merge commit. GitHub rebuilds it when the pull request's head changes, but not reliably when `main` moves: on #63 it stayed five hours old through two merges to `main`, while on #88 it once followed `main` within seconds | The pull request | `SDD conflicts`, on pushes to the default branch (`notify.py harness`): for open, mergeable pull requests that aren't drafts, whose merge commit lacks a latest change to one of those workflows. It checks commit ancestry rather than timestamps and asks once per change for **Update branch**, or, while a Copilot session works on the pull request, for `@copilot merge main into this branch` |
| A shell command or URL that review triage was denied, so it couldn't verify a fix ([details](#let-review-triage-run-your-checks-and-read-sources)) | The pull request | Review triage's `denied` job (`notify.py denied`), after the round's threat detection passed: one comment that names the fix for each new command or host, once per pull request |

- **The requester** is the author of the issue the pull request implements
  (from its ledger), or else the pull request's author.
- **The maintainers** come from the `SDD_MAINTAINERS` repository variable
  (logins separated by spaces or commas), or else from the people in
  `.github/CODEOWNERS`. Teams are skipped. Set it with
  `gh variable set SDD_MAINTAINERS --body "alice bob"`.
- **Once per round.** A notification carries a hidden marker that records
  what it announced: the question round (the phase, the ledger's round
  counters, and `questions.md`'s round) and the escalated threads. The next
  mention comes only when something new waits: another question round, a
  newly escalated thread, or, after the waiting label (`sdd:needs-input` or
  `*:needs-info`) was removed or the intake's ready label added again, anything
  at all. The ready step reads the pull request's live state on every run, so
  a run that a later event cancels loses nothing: it asks only maintainers who
  weren't asked and didn't review since the pull request last became ready,
  and mentions once per ready round. Only markers from `github-actions[bot]`
  count, so nobody else can suppress one.
- **Bot mentions notify.** Verified on 2026-12-07 with a probe pull request: the
  `github-actions[bot]` comment produced an unread notification with reason
  `mention` for the mentioned maintainer, also on a pull request they
  authored. Team mentions from bots aren't relied on (teams are skipped).

## Public repositories

The workflows also run in public repositories, where anyone can open an issue
or comment. These guards keep strangers' text from steering an agent:

- **`roles` checks who added the label, not who wrote the issue.** The intake
  workflows start only for people with write access, but the agent then reads
  the issue's body and comments. So both intakes also run an author gate
  (`tooling/ci/author_gate.py`) in the pre-activation job, before any AI:
  1. The issue's author must be an owner, member, or collaborator (or this
     repository's own automation, such as the Assessment outcome handoff).
  2. The gate locks the conversation to collaborators, then reads every
     comment. Each one must come from an owner, member, or collaborator, or
     from the repository's automation (GitHub Actions or Copilot). Locking
     first means no new comment can arrive after the check.

  If either check fails, the gate removes `sdd:ready` or `assess:ready`,
  comments that a maintainer should re-file the request (or delete the
  outside comments and add the label again), and unlocks the issue if the
  gate locked it.
- **Re-file as a maintainer.** To pursue an outside idea, a maintainer opens a
  new issue with the same form, describes the request in their own words, and
  links the original for context. For a public intake channel, turn on
  GitHub Discussions (an *Ideas* category) and re-file the ideas you want to
  pursue.
- **Locked conversations while agents work.** When an intake accepts an
  issue, its conversation stays locked to collaborators, so nobody else can
  add comments for the agent to read. Verified on 2026-12-04: on a locked
  issue, `GITHUB_TOKEN` (safe outputs, `SDD gates`, the outcome workflow)
  could still comment and label, and Copilot could still be assigned and open
  its pull request. Unlock an issue with **Unlock conversation** when you want
  outside input again.
- **Pull requests stay unlocked.** On a locked pull request, an `@copilot`
  request still produced a commit, but Copilot's reply comment never appeared
  (it did once the pull request was unlocked), and the clarify and analyze
  loops depend on those replies. A Copilot code review requested on the
  locked draft pull request didn't start either. So the workflows don't lock
  feature or assessment pull requests. Copilot opens them on its own
  `copilot/*` branch, and only people with write access can start it with
  `@copilot`.
- **Integrity filtering.** The five agentic workflows set gh-aw's
  `min-integrity: approved` explicitly (gh-aw would apply it automatically in
  public repositories): their GitHub tools only return issues, pull requests,
  and comments written by owners, members, and collaborators, plus the
  `trusted-users` listed in each workflow. Those are this repository's own
  automation: `Copilot` (cloud agent comments and Copilot's inline review
  comments), `copilot-pull-request-reviewer[bot]` (Copilot code reviews),
  `copilot-swe-agent[bot]`, and `github-actions[bot]` (the workflows' own
  replies and reviews). GitHub reports these bots with author association
  `NONE`, so without the list a public repository hides Copilot's reviews from
  the triage and the spec review (verified on 2026-12-07: the spec review
  couldn't read Copilot's review). Add more logins with the repository or
  organization variable `GH_AW_GITHUB_TRUSTED_USERS`.
  - **Repository scope.** `allowed-repos: ${{ github.repository }}` keeps the
    agents' GitHub reads in private copies to their own repository. In public
    repositories, or when the visibility can't be determined, gh-aw's gateway
    replaces it with *public repositories only*, so private data is never
    readable.
  - **Diffs come from the checkout.** Since gh-aw's MCP gateway v0.5.1, pull
    request diffs and file contents at a pull request's head have baseline
    `none` integrity, and trusted authors don't promote them. So before the
    agent starts, the spec review and the triage write the pull request's
    changes against its base branch to `/tmp/gh-aw/pr/` from their checkout
    (full history), and their prompts point there. The same step stops the run
    unless the workspace is the pull request's live head: gh-aw checks out the
    pull request only for pull request events and dispatches with
    `aw_context`, so a manual **Run workflow** with just a number would
    otherwise review or edit the default branch. Rerun them with the
    `sdd:re-review` or `sdd:re-triage` label instead.
  - **Review threads come from a file too.** The GitHub tools return inline
    review comments without their authors, so `trusted-users` can't promote
    them and the triage couldn't read Copilot's threads (verified on
    2026-12-07, pull request #29). At the start of each round, after the
    lock, a step writes the unresolved threads to `threads.json`, which the
    agent reads at `/tmp/gh-aw/pr/threads.json` (and, as
    `resolved_threads`, resolved ones with a person's decision that triage
    still has to carry out) with each
    comment's author, whether its text is readable (an owner, member, or
    collaborator, or a `trusted-users` login, like gh-aw's `approved` level),
    and whether its author's repository permission is write or higher
    (checked with the permission API), plus the completed round count. It
    withholds unreadable text, and logins in `GH_AW_GITHUB_BLOCKED_USERS` are
    never readable or deciders. Triage escalates a thread an outsider started
    without reading it, and only `triage:` replies from people with write
    permission count as decisions, in this file and in the pre-check. Triage
    output counts only when `github-actions[bot]` posted it, so another app
    can't forge the footer.
  - **Prompts come from the base branch.** gh-aw builds the agent's prompt and
    imported instructions from the base branch, so a pull request can't
    change the instructions its own reviewers follow. Changes to a review
    workflow's prompt take effect after they're merged.
  - `integrity-proxy: false` keeps the pre-agent `gh` calls unfiltered, so the
    intake author gate still sees every comment.
  - **Copilot cloud agent sessions** (the `sdd-developer` and `idea-assessor`
    work on the feature and assessment pull requests) aren't filtered, which
    is why the author gate and the lock exist.
- **Outside collaborators' workflow runs.** Settings → Actions → General →
  *Approval for running fork pull request workflows from contributors*:
  **Require approval for all external contributors** (API value
  `all_external_contributors`). `setup-repo.sh` sets it in public
  repositories (the API rejects it for private ones).
- **Pull requests from forks never run the agents.** Workflows that a fork's
  pull request triggers get no secrets, and gh-aw skips fork pull requests for
  `pull_request` events. That guard doesn't cover review events or a manual
  **Run workflow** with a pull request number, so both review workflows also
  check the live pull request in their pre-activation job, before any AI, on
  every trigger: the spec-conformance review and the review triage stop when
  GitHub reports the pull request as coming from a fork (`isCrossRepository`),
  and stop too if they can't look it up (fail-closed). The triage sweep
  ignores fork pull requests. Maintainers review them by hand
  ([CONTRIBUTING.md](../CONTRIBUTING.md)).
- **No Copilot Automations.** Automations are available only in private and
  internal repositories. The agentic workflows replace them; delete the
  disabled Automations before a repository becomes public
  ([moving](#moving-to-a-public-organization-repository)).
- **Spam fallback.** Settings → Moderation options → *Interaction limits*
  temporarily restricts who can comment, open issues, and open pull requests
  (for example, to prior contributors or collaborators, for 24 hours to
  6 months).
- **Code owners and short retention.** `.github/CODEOWNERS` routes changes to
  the harness, the agents' instructions, the Spec Kit project, and the
  constitution to the owner, and `.github/workflows/aw.json` keeps agentic
  workflow artifacts for 7 days.

## Manual steps

These settings have no API (or only a read API), so set them in the web UI:

1. **Allow checks to run on Copilot's pull requests.** Settings → Copilot →
   Cloud agent → turn off *Require approval for workflow runs*. Without this
   change, someone must select **Approve and run** on every agent push before
   `SDD gates` and `CI` run. Keep the setting on if untrusted collaborators can
   trigger the agent. This setting doesn't cover Copilot code review's events;
   the [triage sweep](#copilot-code-reviews-and-the-triage-sweep) handles
   those.
2. **Secrets.** Create `COPILOT_GITHUB_TOKEN` and `GH_AW_AGENT_TOKEN`
   ([how](#secrets-for-the-agentic-workflows)), then
   [turn on the agentic workflows](#turn-on-the-agentic-workflows).
3. **Firewall.** Settings → Copilot → Cloud agent → *Internet access*: when
   your project picks a stack, add its package registries to the allowlist if
   the recommended list doesn't cover them. For idea research, add the
   assessment's trusted hosts that your ideas link to
   ([list](assessment.md#web-research-and-the-firewall)). This applies to
   Copilot cloud agent sessions; the agentic workflows use gh-aw's own
   `network: defaults` allowlist.
4. **Optional: Copilot approvals.** Settings → Copilot → Code review → *Allow
   Copilot to approve pull requests* and *Allow Copilot approvals to count
   toward merge requirements*. Once rulesets are available, you can raise
   `required_approving_review_count` to `1` so a separate agent's approval is
   required. Keep the admin bypass: GitHub doesn't let the person who asked
   Copilot for a pull request approve it.
5. **Optional: checks on Spec Kit sync commits.** Workflows don't run
   automatically on pushes and pull requests made with the default
   `GITHUB_TOKEN`: the runs either don't start or wait as *action required*.
   The sync skips commits that would only change install metadata, but when
   it does regenerate content, its commit (or upgrade pull request) has no
   passing `SDD gates` or `CI` results until someone approves the pending
   runs. To make them run on their own, add an Actions secret
   `SPECKIT_SYNC_TOKEN` (a GitHub App token, or a fine-grained PAT with
   *Contents* and *Pull requests* write access to this repository). The
   workflow uses it automatically.
6. **Optional: daily dashboard.** Set the repository variable `SDD_DASHBOARD`
   to `on` (`gh variable set SDD_DASHBOARD --body on`).
7. **On your phone.** In GitHub Mobile, turn on notifications for Copilot
   sessions, and save the issue filter `is:open label:sdd:needs-input`.
8. **Optional: code review limits.** Settings → Moderation options → *Code
   review limits* → **Limit to users explicitly granted read or higher
   access**. There's no API for it. In a public repository, anyone can
   otherwise approve or request changes on a pull request. That's noise, not a
   risk: the ruleset requires no approvals, so a stranger's approval or change
   request doesn't count toward merging.

   The harness works either way. Both automated reviewers submit **Comment**
   reviews:
   - Copilot code review always does;
   - the spec-conformance review puts its verdict in the review body and the
     `sdd:spec-*` label.

   With the limit on, GitHub refuses **Request changes** from
   `github-actions[bot]` ("without explicit repository access"). On #39 that
   cost a whole spec-conformance review with its inline comments, so the
   review no longer requests changes. Their inline threads still block the
   merge until they're resolved. This repository keeps the limit off.
9. **Cap Copilot's review effort at Balanced.** Settings → Copilot → Code
   review → *Maximum review effort* → **Balanced**. Keep the default effort
   **Adaptive** (`setup-repo.sh` sets it). Without a cap, Adaptive can pick
   **Max** for a larger pull request: an ensemble of a dozen high-reasoning
   models. On a 500-line harness pull request (#45), such a review ran about
   30 minutes, and then posting its findings failed with
   `401 credential expired`, so the whole review was lost. Under the cap,
   Adaptive picks Lite or Balanced; a Balanced review of the same pull request
   took 15 minutes and posted. There's no API for the maximum. To review one
   pull request at a specific effort, run
   `gh api -X POST repos/<owner>/<repo>/pulls/<n>/copilot-code-review -f review_effort=balanced`.

## Moving to a public organization repository

This repository moves from a personal account to the `PerfectThymeTech`
organization and then becomes public. The steps below keep the agents off
while their token can't work, and delete the Copilot Automations while the
repository is still private (Automations aren't available in public
repositories). Copilot keeps running on your own license throughout.

**Before the move** (personal, private):

1. **Merge the preparation pull request**: license, security policy,
   contributing guide, owner-agnostic references, and the public settings in
   `tooling/repo/setup-repo.sh`. Keep draft pull requests as drafts; they move
   with the repository.
2. **Review what becomes public.** Everyone will be able to read every commit
   on every branch and every `refs/pull/<n>/head` (also of closed pull
   requests and deleted branches; only GitHub Support can purge those), all
   issues and pull requests with their comments and images, and the Actions
   run logs (agentic workflow artifacts expire after 7 days). Scan first:

   ```bash
   git clone --no-checkout https://github.com/<owner>/<repo>.git scan && cd scan
   git fetch origin '+refs/pull/*:refs/pull/*'
   gitleaks git . --log-opts=--all --redact
   git log --all --format='%an <%ae>%n%cn <%ce>' | sort -u   # personal email addresses
   ```

   Commit with your `<id>+<username>@users.noreply.github.com` address, and
   turn on *Keep my email addresses private* and *Block command line pushes
   that expose my email* in your GitHub email settings.
3. **Pause the agentic workflows**: `tooling/repo/enable-agentic-workflows.sh
   --off`. After the transfer, `GH_AW_AGENT_TOKEN` (a token owned by your
   account) can't reach the repository, so the intakes would fail.

**Transfer** (web UI, someone who can create repositories in the
organization):

4. Settings → General → *Danger Zone* → **Transfer ownership** →
   `PerfectThymeTech`. Issues and pull requests keep their numbers; secrets,
   webhooks, and the template flag stay with the repository; web links and
   git remotes redirect until someone creates a repository at the old path.
   Issue assignees who aren't organization members are cleared. Update your
   clones: `git remote set-url origin https://github.com/PerfectThymeTech/agentic-engineering.git`.
   `gh aw compile` seeds the dashboard's daily schedule from the `origin`
   remote's `owner/repo`, so the transfer changes that lock file: recompile
   and commit it (or pass `--schedule-seed PerfectThymeTech/agentic-engineering`),
   otherwise `Harness checks` reports the lock files as out of date.

**After the transfer, still private:**

5. **Replace `GH_AW_AGENT_TOKEN`.** Create a new fine-grained token on *your*
   account ([pre-filled](https://github.com/settings/personal-access-tokens/new?name=GH_AW_AGENT_TOKEN&description=GitHub+Agentic+Workflows+-+Agent+assignment&target_name=PerfectThymeTech&actions=write&contents=write&issues=write&pull_requests=write)):
   - **Resource owner: PerfectThymeTech.**
   - **Repository access: Only select repositories** → this repository.
   - **Permissions:** Actions, Contents, Issues, and Pull requests: *Read and
     write* (Metadata: Read is added automatically). These are the same four
     as before.

   If the organization requires administrator approval for fine-grained
   tokens, an organization owner approves the request (Organization settings
   → Personal access tokens → Pending requests); tokens of organization owners
   are approved automatically. Store it with
   `gh secret set GH_AW_AGENT_TOKEN --repo PerfectThymeTech/agentic-engineering`,
   then delete the old token in your token settings.

   To reuse the tokens in other repositories of the organization, store both
   as [organization secrets](#share-the-secrets-across-an-organization)
   instead and delete the repository copies. On GitHub Free, a private
   repository can't read organization secrets, so do that after step 10 and
   turn the workflows on (step 9) only then.
6. **Keep `COPILOT_GITHUB_TOKEN` as it is.** Its only permission is an account
   permission (*Copilot Requests: Read*), which works only on a token owned by
   your user account, and it doesn't need repository access. The agentic
   workflows' Copilot usage stays on your license. Copilot cloud agent
   sessions and the Copilot code reviews you request also use your license.
7. **Check what carried over:**
   - Both secrets exist: `gh secret list --repo PerfectThymeTech/agentic-engineering`
     lists repository secrets, and
     `gh api repos/PerfectThymeTech/agentic-engineering/actions/organization-secrets --jq '.secrets[].name'`
     lists the organization secrets shared with the repository.
     `enable-agentic-workflows.sh` checks both. Once you use organization
     secrets, don't recreate repository copies: they would override them.
   - `gh variable list` should show `AGENTIC_WORKFLOWS` and
     `SDD_INTAKE_ASSIGN` (and `SDD_DASHBOARD` if you use it).
   - Settings → Copilot → Cloud agent: *Require approval for workflow runs*
     and the firewall allowlist ([manual steps](#manual-steps)).

   Recreate anything missing.
8. **Organization settings** (an organization owner, only where the defaults
   were changed):
   - Copilot → Cloud → *Repository access* includes this repository.
   - Copilot → Code review: keep *Block reviews requested with an external
     Copilot license* off, so your personal license can review. If the
     organization has Copilot Business or Enterprise, set code review billing
     to **Member**; otherwise reviews bill the organization from
     2026-12-30.
   - Actions allow the actions these workflows use: `actions/*`,
     `astral-sh/setup-uv`, `github/gh-aw/actions/setup-cli`, and
     `github/gh-aw-actions/setup`.
   - Members may change repository visibility (for step 10).
9. **Delete the Copilot Automations and turn the agentic workflows back on**:
   `tooling/repo/enable-agentic-workflows.sh --delete-automations PerfectThymeTech/agentic-engineering`.
   If the script can't list the Automations, delete the five disabled ones in
   the **Agents** tab, then rerun it with `--skip-automations`. In this
   repository the transfer already removed them (2026-12-07: the Automations
   API listed none, and their IDs returned *not found*), so only turning the
   workflows on remained.

**Make it public** (web UI):

10. Settings → General → *Danger Zone* → **Change visibility** → Public.

**After it's public:**

11. **Apply the public settings**:
    `tooling/repo/setup-repo.sh PerfectThymeTech/agentic-engineering`. This
    applies the [ruleset](#default-branch-ruleset-and-merge-queue), secret scanning
    with push protection, CodeQL default setup, private vulnerability
    reporting (which `SECURITY.md` links to), and approval for workflow runs
    from all external contributors. Do the web UI steps it prints for anything
    GitHub refused.
12. **Triage Copilot reviews faster**: merge the draft pull request that runs
    the [triage sweep](#copilot-code-reviews-and-the-triage-sweep) every
    15 minutes instead of hourly. Public repositories don't pay for
    GitHub-hosted Actions minutes; in a private repository that cadence would
    exceed the 2,000 free minutes.
13. **Check it works**:
    - `CI` passes on the default branch.
    - **SDD triage sweep** runs from the Actions tab.
    - A maintainer-written test issue with `sdd:ready` gets Copilot assigned,
      which proves the new token.
    - A scheduled sweep run appears within a day.

    GitHub disables scheduled workflows in public repositories after 60 days
    without activity; re-enable them on the workflow's page in the Actions
    tab.
14. **Optional:**
    - Point `.github/CODEOWNERS` at an organization team.
    - Re-add issue assignees that the transfer cleared.

    (`setup-repo.sh` turns on Discussions with the *Ideas* and *Q&A*
    categories that `CONTRIBUTING.md` and the issue chooser point to.)

## Use this baseline in a new repository

1. Create the repository with **Use this template** on this repository's
   page. This repository is marked as a template, so the generated Spec Kit
   files and the compiled agentic workflows come along. The agentic workflows
   run in private, internal, and public repositories; public repositories
   also get rulesets on the free plan.
2. **Remove the template's feature history.** The template builds its own
   improvements through the same process, so `specs/NNN-*/` and
   `.specify/assessments/NNN-*/` hold the template's features and
   assessments. Your repository's issue numbers start again at 1, and the
   agents map issue #N to `specs/NNN-*`, so your issue #37 would resume the
   template's feature 037. In your first pull request (label `sdd:exempt`),
   remove them and keep the READMEs:

   ```bash
   git rm -r -q --ignore-unmatch -- 'specs/[0-9][0-9][0-9]-*' '.specify/assessments/[0-9][0-9][0-9]-*'
   ```

   `setup-repo.sh` warns about any directory that still matches one in the
   template. `CHANGELOG.md` keeps the template's history; see
   [versioning](versioning.md).
3. Make sure the Copilot cloud agent is enabled for the repository, then
   apply the settings:

   ```bash
   tooling/repo/setup-repo.sh owner/new-repo
   ```

4. Do the [manual steps](#manual-steps), including the two secrets, then run
   `tooling/repo/enable-agentic-workflows.sh owner/new-repo`. If your
   organization already has the
   [organization secrets](#share-the-secrets-across-an-organization), share
   them with the new repository and add it to `GH_AW_AGENT_TOKEN`'s repository
   access instead of creating new tokens. A new repository
   has no Automations to disable: add `--skip-automations` if the script can't
   list them (for example, in a public repository).
5. Tailor the constitution: run `/speckit-constitution` in a pull request with
   the `constitution` label. Keep principles I–VI and fill in *Technology
   Constraints*.
6. When `/speckit-plan` picks a stack for the first feature, put its build and
   test commands in the `Project checks` job (`.github/workflows/ci.yml`) and
   any tools the agent needs in `copilot-setup-steps.yml`. Add those
   commands' names to `tools.bash` in `.github/workflows/sdd-review-triage.md`
   (and, for package installs, their ecosystem to its `network.allowed`),
   then run `gh aw compile`, so review triage can verify its fixes
   ([why](#let-review-triage-run-your-checks-and-read-sources)). Keep its
   `timeout-minutes` at 59, the maximum: Copilot applies it to the whole
   agent session, so the time your setup steps take comes out of the agent's
   working time, and a session that reaches the limit is cancelled with its
   unpushed work.
7. Replace the few literals that name this repository or its maintainers:
   the links in `.github/ISSUE_TEMPLATE/config.yml` (issue forms need
   absolute URLs; they point to the process and to Discussions), the links to
   Discussions in `CONTRIBUTING.md` and `README.md`, the `author` and
   `repository` fields of the manifests
   under `tooling/speckit/` (the **Spec Kit sync** workflow regenerates the
   copies in `.specify/` and `.github/skills/`), the owners in
   `.github/CODEOWNERS`. Scripts and workflows find the repository from `gh`,
   the git remote, or `${{ github.repository }}`. Keep
   `tooling/TEMPLATE_VERSION`: it records the template version you started
   from ([versioning and upgrades](versioning.md)).
8. Keep the original copyright and permission notices in `LICENSE` when
   copying the template. You may add a separate copyright notice for your own
   changes without replacing the original notice.

## Upgrade Spec Kit

1. Run **Spec Kit sync** from the Actions tab on the default branch. Enter a
   version, or leave it empty to use `tooling/speckit/VERSION`. (Run on
   another branch, it commits the regenerated files to that branch instead,
   like a push that changes `tooling/speckit/`.)
2. The workflow installs that version of the Specify CLI, runs
   `specify integration upgrade copilot` and `specify extension update`,
   reinstalls the repository's preset and extension, checks that the
   customizations still compose into the generated skills, and opens a pull
   request labeled `sdd:exempt`.
3. Review the diff of `.github/skills/` and `.specify/`, then merge. Copilot
   cloud agent sessions use skills and hooks from the default branch.

## Upgrade gh-aw

The agentic workflows are compiled with gh-aw v1.4.8. The compiled
`*.lock.yml` files pin every action, including gh-aw's own runtime actions,
so Dependabot skips them (`exclude-paths` in `.github/dependabot.yml`).
Dependabot still bumps the `github/gh-aw/actions/setup-cli` pin in
`ci.yml`; treat that pull request as the signal to upgrade, and complete it
with the steps below.

1. Read the release notes from the current version up to the target, above
   all the *Breaking Changes* sections. gh-aw publishes most releases as
   prereleases (for example, v1.2.3 through v1.4.6 between the stable
   v1.2.2 and v1.4.8), and Dependabot proposes them too.
2. Install the version (`gh extension remove gh-aw`, then
   `gh extension install github/gh-aw --pin <tag>`), run
   `gh aw compile --validate`, and commit the regenerated `*.lock.yml` files
   and `.github/aw/actions-lock.json`.
3. In `.github/workflows/ci.yml`, update `GH_AW_VERSION` and the
   `github/gh-aw/actions/setup-cli` pin to the same release
   (`gh api repos/github/gh-aw/commits/<tag> --jq .sha`). `Harness checks`
   recompiles with that version and fails if a lock file differs.
4. Open the pull request with the `sdd:exempt` label. The workflows take
   effect after merge to the default branch, so trigger one cheap live event
   afterwards (for example, an incomplete test issue with `sdd:ready`, which
   ends in `sdd:needs-info`) and delete it.

Since gh-aw 1.3, workflows that don't name a model route Copilot inference by
cost by default. All five workflows name a model (see
[Models per agent](#models-per-agent)) and keep `model-routing: false`;
review triage picks one of two named models with its own fixed rules
([tiers](#review-triage-model-tiers)).

## Change the harness

| To change | Edit | Then |
| --- | --- | --- |
| How clarify, analyze, implement, or converge behave | `tooling/speckit/presets/agentic-sdd/commands/` | Push a branch. **Spec Kit sync** regenerates `.github/skills/` on it. |
| Agentic commands, ledger, or feature resolver | `tooling/speckit/extensions/agentic/` | Same as above. `python3 -m unittest discover -s tooling/tests` runs the tests. |
| Commit and branch behavior | `tooling/speckit/config/git-config.yml` | Same as above |
| Merge gating rules | `tooling/ci/sdd_gates.py` | The CI unit tests cover it. `SDD gates` runs `tooling/ci` from the default branch (a pull request that changes `tooling/ci` runs the copy in its merge commit, which also holds the workflow file that runs), so a merged fix reaches every open pull request at once. Keep the scripts accepting the arguments that older copies of `sdd-gates.yml` pass |
| What happens when an assessment merges | `tooling/ci/assess_outcome.py`, `.github/workflows/assess-outcome.yml` | The CI unit tests cover it; rerun the workflow with a PR number to test |
| A workflow or action version | `.github/workflows/*.yml`: pin to the release's commit SHA (`gh api repos/<owner>/<repo>/commits/<tag> --jq .sha`) and add a `# vX.Y.Z` comment | `Harness checks` rejects tags; Dependabot keeps pins current |
| Agent personas | `.github/agents/*.agent.md` | Take effect after merge to the default branch. The review workflows import `spec-reviewer` and `review-triager` at run time from the pull request's base commit (the default branch for dispatched runs), so a pull request can't rewrite its own reviewer and no recompile is needed |
| Agentic workflows (intake, review, triage, dashboard) | `.github/workflows/<name>.md` | `gh aw compile`, and commit the `.lock.yml`; `Harness checks` fails on a stale lock. Open pull requests run the review workflows from their merge commit, so they pick up the change when their branch is updated; `SDD conflicts` asks for that ([notifications](#notifications)) |

Don't edit `.specify/` or `.github/skills/speckit-*` by hand. The next sync
overwrites them.
