# Versioning and upgrades

> **Allegro:** Allegro adopted the harness from the template's `main` branch
> at commit
> [`cbdcb0a`](https://github.com/PerfectThymeTech/agentic-engineering/commit/cbdcb0a9a98c640d614b38db2f2c2d3954e31bbc)
> (2026-12-08), upgraded it to release
> [1.2.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v1.2.0)
> on 2026-12-11 (diffed from `cbdcb0a`, not from `v1.0.0`), to release
> [1.4.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v1.4.0)
> on 2026-12-13 (diffed from `v1.2.0`), and to
> [1.6.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v1.6.0)
> through [1.5.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v1.5.0)
> on 2026-12-16 (diffed from `v1.4.0` to
> [`1c4f10d`](https://github.com/PerfectThymeTech/agentic-engineering/commit/1c4f10dd27188d9ee27afc0c3d1a96018d83065c)).
> `tooling/TEMPLATE_VERSION` is `1.6.0`, so the next upgrade diffs from the
> `v1.6.0` tag as step 2 describes. "This repository uses …" in the upgrade
> notes below means the template's repository; Allegro's choices for
> `SDD_INTAKE_ASSIGN` and `SDD_AUTO_CONTINUE` are the repository variables
> that `tooling/repo/setup-repo.sh` sets. Allegro's own
> [CHANGELOG.md](../CHANGELOG.md) records harness adoptions, upgrades, and
> local changes to the harness; the template's history stays in the
> template's repository.

This repository is a template: you create your own repository from it, and
your copy doesn't share its history. Template releases tell you what changed
and what you have to do to take the change.

## Versioning policy

The template follows [Semantic Versioning](https://semver.org/). A release is
a `vX.Y.Z` tag on `main` with a GitHub Release whose notes come from
[CHANGELOG.md](../CHANGELOG.md). Only repository admins can create the tag
(the tag ruleset), and releases are immutable once published: the tag and any
assets can't change afterwards, so attach assets in the same
`gh release create` command. Fix a mistake with a new patch release.

| Bump | When | Examples |
| --- | --- | --- |
| **Major** (`2.0.0`) | Taking the release needs action in a repository created from the template, or changes a human step of the process | A renamed or removed label; a gate ledger (`gates.md`) field that old ledgers fail; a renamed required check; a new required secret or variable; a new or changed human gate; a removed workflow |
| **Minor** (`1.1.0`) | A new capability that works without action, or that stays off until you turn it on | A new agentic workflow behind a variable; a new optional setting in `setup-repo.sh`; a new ledger field with a default; a new document |
| **Patch** (`1.0.1`) | A fix that keeps the documented behavior | Bug fixes in workflows or scripts; recompiled lock files; dependency and action pin updates; documentation fixes |

Changes to *what your repository builds* aren't versioned here; your own
features follow the SDD process. Harness pull requests (`sdd:exempt`) add a
line under **Unreleased** in `CHANGELOG.md`, and a maintainer moves those
lines into a version when they tag a release.

`tooling/TEMPLATE_VERSION` records the template version a repository is based
on. Keep it in your copy and update it when you upgrade. `CHANGELOG.md` in
your copy is the template's history; keep it for reference, or start your own
changelog and record template upgrades in it.

## Upgrade a repository created from the template

Run the optional [read-only preflight](setup.md#read-only-setup-and-upgrade-preflight)
before and after the upgrade. Once the template tags below are available,
it can flag local customizations against your recorded version. Run it
before changing `tooling/TEMPLATE_VERSION` to keep that comparison meaningful.

1. **Read the changelog** from your `tooling/TEMPLATE_VERSION` to the target
   release. A major release lists the actions it needs.
2. **Bring in the template's changes** on a branch, for example:

   ```bash
   git remote add template https://github.com/PerfectThymeTech/agentic-engineering.git
   # The template's tags go to their own namespace, so they never clash with yours.
   git fetch --no-tags template '+refs/tags/*:refs/template/tags/*'
   from="refs/template/tags/v$(cat tooling/TEMPLATE_VERSION)"
   to=refs/template/tags/v1.6.0
   git diff "$from" "$to" -- .github tooling docs .specify REVIEW.md \
     ':(exclude).specify/assessments' | git apply --3way
   ```

   Resolve conflicts in the files you customized. Keep your own versions of
   the constitution (`.specify/memory/constitution.md`), `.github/CODEOWNERS`,
   the URLs in `.github/ISSUE_TEMPLATE/config.yml`, and anything under
   `specs/`. The template's own features (`specs/NNN-*`) and assessments
   (`.specify/assessments/NNN-*`) are its history, not part of the harness:
   never copy them, because their numbers would collide with your issues.
   Compare `README.md`, `CONTRIBUTING.md`, and `SECURITY.md` by hand
   (`git diff "$from" "$to" -- README.md`), since you probably rewrote them.
   In `.github/copilot-instructions.md`, replace the block from
   `<!-- sdd-agents:start -->` to `<!-- sdd-agents:end -->` (the agents'
   rules) with the template's as a unit, and keep your own instructions
   outside it.
3. **Regenerate and check:** run `gh aw compile` if a workflow changed (its
   `GH_AW_VERSION` is in `.github/workflows/ci.yml`), then
   `python3 -m unittest discover -s tooling/tests`. If
   `tooling/speckit/VERSION` changed, run **Spec Kit sync** after merging.
4. **Apply new settings:** `tooling/repo/setup-repo.sh owner/repo` is safe to
   re-run and adds new labels, settings, and ruleset rules. Do any new manual
   steps it prints.
5. **Open one pull request** with the `sdd:exempt` label, set
   `tooling/TEMPLATE_VERSION` to the new version, and merge it through the
   usual reviews. Agentic workflow prompts take effect after the merge, so
   trigger one cheap live event afterwards (for example, an incomplete test
   issue with `sdd:ready`), then delete it.

## Upgrade notes

Upgrading across several releases? Follow every section from your version on.

**Allegro rollout ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).**
This is a harness-only (`sdd:exempt`) upgrade, not a constitution amendment.
Keep manual intake, automatic continuation, the four required checks, independent
review and the maintainer's merge decision. Before merging, check both model
catalogs and costs below, confirm Actions supports `queue: max`, and review
the generated skills and locks. Don't re-run setup or opt in to CI recovery.
After merging, run **Spec Kit sync** with 1.4.7, verify the skill hashes, and
update older review branches when prompted. Check a controlled triage round
for the denial notice or the new sanitized HTTP diagnostic. The previous
Allegro failures alone do not establish the HTTP status. Grouped decisions
cover review threads, not findings made only in a review body. Keep the
[manual review check](process.md#8-review-by-separate-agents-then-automated-triage).

If the upgrade needs to be rolled back, revert the harness change and its
generated outputs together in a reviewed PR, restoring `1.4.0`. Check pending
waits and grouped decisions before doing so; use inline replies on the older
workflow. Do not rewrite existing feature histories, approvals or PR titles.

### 1.5.0 to 1.6.0

This minor release adds no required check or human gate. Keep existing
ledgers, approvals and task lists. Only opting in to CI recovery needs
new secrets.

The optional [preflight](setup.md#read-only-setup-and-upgrade-preflight)
is new in 1.6.0. To check for local customizations **before** upgrading,
fetch the template tags and run the reviewed 1.6.0 script from the root
of your 1.5.0 checkout (`python3 -I /path/to/1.6.0/tooling/repo/doctor.py`,
Python 3.10+). It reads your current `tooling/TEMPLATE_VERSION`. After
the upgrade, run `python3 -I tooling/repo/doctor.py` from your own copy.

- **Upgrade the sweep and its helpers together.** Bring in
  `sdd-triage-sweep.yml`, the new `sdd-continuation-wait.yml`, all matching
  `tooling/ci/` helpers and tests, and `.github/actionlint.yaml`. The sweep
  imports `triage_decisions.py` even if you only use inline replies.
  Check that your Actions host supports `queue: max`. Keep custom workflow
  names in `workflow_run.workflows` and your existing `SDD_AUTO_CONTINUE`
  setting. The [bounded recheck](setup.md#automatic-continuation) needs
  no new secret. Update open branches still running an older review waiter
  when prompted.
- **Merge review and PR customizations.** Keep `checks: read` in
  `sdd-gates.yml` and bring in `tooling/ci/status_block.py`. The
  [mobile summary](process.md#3-specify) now opens with a two-column
  **Field** and **Status** table. Expand **Gate details** for the ledger.
  Older status-only PRs get a squash preview, not a rename or new footer.
  Bring in the review triager profile, `sdd-review-triage.md` and its lock.
  Preserve your project commands and allowed hosts, then recompile with
  gh-aw v1.4.8. The [Review decisions comment](process.md#automated-review-triage)
  lets you handle several escalations at once; inline replies still work.
- **Refresh Spec Kit and agent rules.** Replace the marked `sdd-agents`
  block as a unit. Bring in the `agentic` extension's PR command and the
  `agentic-sdd` preset 1.4.1, including the tasks wrapper that replaces the
  old append file. Run **Spec Kit sync** after merging even though the CLI
  version is unchanged. [Check the generated skill hashes](../tooling/speckit/presets/agentic-sdd/README.md#install-or-update)
  against the committed files. New tasks group edits that must pass project
  checks together. For approved tasks, tick only the checkbox and record
  results in ledger history, `research.md` or the PR, even if the task
  asks for evidence in `tasks.md`.

#### Automatic CI recovery

Recovery stays off even if automatic continuation is on. To
[opt in on GitHub.com](setup.md#automatic-ci-recovery), include both
`ci_recovery` modules and add `sdd:ci-tracked` from `tooling/repo/labels.txt`;
don't apply it to PRs yourself. Review `.github/sdd-ci-recovery.json` and
the selected workflows on the default branch. Update older PR branches
with the repair instructions and the revision binding for merge CI.
Run the offline fixtures before enabling live retries.

Restrict the `sdd-ci-recovery` environment to the default branch, with
`SDD_CI_STATE_KEY` and a separate `SDD_CI_VARIABLES_TOKEN` (Variables
read only). The shared relay needs no new scope. With `AGENTIC_WORKFLOWS=on`,
set the repository variable `SDD_AUTO_FIX_CI=on` **last**.

**Rollback:** Set `SDD_AUTO_FIX_CI=off` first. Check for pending retries,
sessions and review requests before reverting the integration as a unit.
Keep the signed status, tracking label and environment key for open PRs.
If the key must rotate, treat existing unverifiable records as manual work;
do not discard them or start a new budget. Remove recovery-only permissions
and environment material only after reconciling tracked PRs. Do not remove
the shared relay token or disable unrelated triage and continuation.

### 1.4.0 to 1.5.0

This minor release changes the [models per agent](setup.md#models-per-agent)
(#144) and fixes review triage's denial notice (#151). The implementing
agents (`sdd-developer`, `idea-assessor`) move to GPT-6.3 Astra. Spec review,
strong-tier triage, the intakes, the dashboard, and threat detection use
Claude Opus 5.5 at High. Triage's cheap tier uses Claude Sonnet 5.5 at
Medium. GitHub's Copilot code review is unchanged. There's no new secret,
variable, label, check, gate, or workflow, and nothing in `tooling/speckit/`
changed. Bring in the changes, then:

- **Check both catalogs before you merge.** An unavailable model fails a
  run at its first inference request.

  | Account | Needs | How to check |
  | --- | --- | --- |
  | The account that assigns Copilot (the cloud agent bills it): with `SDD_INTAKE_ASSIGN=manual`, each person who uses the Assign dialog or the comment model picker; with `auto`, the account behind `GH_AW_AGENT_TOKEN` | `gpt-6.3-astra` | It's offered in the issue's **Assign** → **Copilot** dialog, or listed by `GET https://api.githubcopilot.com/models` with that account's token. With `auto`, check the `GH_AW_AGENT_TOKEN` account before you merge, even if you verified a person's dialog |
  | The account behind `COPILOT_GITHUB_TOKEN` (the agentic workflows) | `claude-opus-5.5`, `claude-sonnet-5.5` | `gh aw models` (its *AWF Model Inventory*) |

  Both GPT-6.3 Astra and Claude Opus 5.5 need Copilot Pro+, Business,
  Enterprise, or Max. In an organization, an admin may have to enable them
  in the Copilot policies first.
- **Recompile.** If you customized `sdd-review-triage.md`, keep
  `pull-requests: write` on the `denied` job. `issues: write` alone couldn't
  post its notice on a pull request (#148). Run `gh aw compile` with
  gh-aw v1.4.8 and commit every
  `*.lock.yml`. Every lock file changes, even for workflows you didn't touch:
  gh-aw lists each agent profile's model in it. If you changed a model
  setting yourself, merge it into the files in the
  [models table](setup.md#models-per-agent) and update the table:
  `AgentModelTest`, `ModelDocsTest`, and `TriageWorkflowTest` fail when the
  settings disagree with each other or with the table, or when a reviewer
  shares the developer's model family.
- **Cost.** Expect roughly twice the AI credits per feature, or more. Claude
  Opus 5.5 costs twice `gpt-6.2-sol` per token, GPT-6.3 Astra twice Claude
  Opus 5.5, and Claude Sonnet 5.5 twice `gpt-6.1-terra` at default context
  prices. The workflow figures below are agent costs, not totals including
  threat detection. First measurements on 2026-12-14 (#144 and the
  [post-merge intake](https://github.com/PerfectThymeTech/agentic-engineering/actions/runs/49370386968)):

  | Path | 1.4.0 | 1.5.0 expected | 1.5.0 measured |
  | --- | --- | --- | --- |
  | Developer session at High | about 95 AIC | about 190 AIC | 109 AIC for specify up to the first clarify gate (about 3 minutes) |
  | Spec review | about 34 AIC | about 70–170 AIC, by the size of the diff | 168 AIC on a 29-file pull request, mostly Claude's cache writes |
  | Triage round, strong tier | about 50 AIC | about 100 AIC | 112 AIC for 2 threads |
  | Triage round, cheap tier | about 7 AIC | about 14 AIC | 9 and 14 AIC in offline replays of two past rounds |
  | Intake | about 0.8 AIC | about 35–50 AIC | 30.79 AIC for an incomplete feature issue |
  | Dashboard | about 1.1 AIC | about 45–60 AIC (daily with `SDD_DASHBOARD=on`) | 43 AIC |

  On that intake, threat detection added 31.40 AIC for a total of 62.19 AIC.

- **What people notice.** The 🔔 asking a maintainer to assign Copilot
  (`SDD_INTAKE_ASSIGN=manual`) and the approval's hint now say to pick
  **GPT-6.3 Astra** and **High**. A task started on Claude Opus 5.5 keeps
  that model for its `@copilot` follow-ups. New tasks get GPT-6.3 Astra only
  where something selects it: the intakes' automatic assignment requests it
  (at the model's default effort, since GitHub ignores the requested
  effort), and the Assign dialog or the comment model picker sets it with
  High when a maintainer picks both. An `@copilot` comment that starts a
  fresh task without a model choice still runs on Auto at the default
  effort. The round summary's tier line names the Claude models. After a
  denied project check or URL, triage now posts a 🔔 on the pull request.
  It no longer suggests allowing shell built-ins or utilities such as `cd`
  or `rm`. If GitHub refuses the comment, the `denied` job reports the
  HTTP status and the token permissions the endpoint accepts.
- **Switch back.** Restore the developer and review settings together when
  using the 1.4.0 defaults. Restoring only one side would put the developer
  and reviewers on the same model family and fail the harness tests. Change
  one side independently only if every reviewer stays on a different model
  family from the developer. The intake and dashboard `engine.model` settings
  (not the intakes' `assign-to-agent.model` settings) can be rolled back
  separately. Use the values below, update the
  [models table](setup.md#models-per-agent), then run `gh aw compile` and the
  harness tests:

  | Setting | 1.4.0 value |
  | --- | --- |
  | `model:` in `.github/agents/sdd-developer.agent.md` and `idea-assessor.agent.md` | `claude-opus-5.5` |
  | `assign-to-agent.model` in `.github/workflows/sdd-intake.md` and `assess-intake.md` | `claude-opus-5.5` |
  | `AGENT_MODELS` and the `sdd:approval` hint in `tooling/ci/notify.py` | `Claude Opus 5.5` |
  | `model:` in `.github/agents/spec-reviewer.agent.md` and `review-triager.agent.md` | `gpt-6.2-sol` |
  | `engine.model` in `.github/workflows/sdd-spec-review.md` | `gpt-6.2-sol?effort=high` |
  | `TIERS` in `.github/workflows/sdd-review-triage.md` | strong `gpt-6.2-sol?effort=high`, cheap `gpt-6.1-terra?effort=medium` |
  | The `engine.model` fallback and `safe-outputs.threat-detection` model in `sdd-review-triage.md` | `gpt-6.2-sol?effort=high` |
  | `engine.model` in `sdd-intake.md`, `assess-intake.md`, and `sdd-dashboard.md` | `claude-haiku-5.5?effort=low` |

### 1.3.0 to 1.4.0

The agentic workflows move to gh-aw v1.4.8, gh-aw's current stable release
(1.4.4 was a prerelease), which pins Copilot CLI 1.0.115. Review triage now
tells you when it was denied a command or URL, and the docs say how to let it
run your project checks and read sources
([setup](setup.md#let-review-triage-run-your-checks-and-read-sources)).
There's no new secret, variable, label, or setting, and nothing in
`tooling/speckit/` changed. Bring in the changes, then:

- **Recompile with gh-aw v1.4.8.** Install it
  (`gh extension remove gh-aw`, then
  `gh extension install github/gh-aw --pin v1.4.8`), run
  `gh aw compile --validate`, and commit every `*.lock.yml` and
  `.github/aw/actions-lock.json`. `ci.yml` now sets `GH_AW_VERSION: v1.4.8`,
  matching the `setup-cli` pin, so `Harness checks` fails on a lock file
  compiled with another version. None of gh-aw's breaking changes from 1.4.5
  to 1.4.8 affect the template's workflows (Cursor and Kiro network opt-ins,
  evenly dividing schedule intervals, the removed `goal: cost-speed`, `repos`
  together with `allowed-repos`, project-mode work queues); check your own
  agentic workflows against the
  [release notes](https://github.com/github/gh-aw/releases).
- **Your project checks.** If they aren't Python, add their command names to
  `tools.bash` in `.github/workflows/sdd-review-triage.md` (for example
  `"npm:*"` or `"pwsh:*"`), and for package installs their ecosystem to its
  `network.allowed`. Without that, triage couldn't run them and escalated
  fixes it could have pushed. If you already added entries, keep them: the
  template only adds comments around `bash:` and `network:`.
- **External sources.** If triage should check sources outside GitHub, add
  their hosts to `network.allowed` and uncomment `web-fetch:`. Don't add
  `curl`.
- **What people notice.** After a round in which triage was denied a command
  or URL, one 🔔 on the pull request names the fix, once per command or host.
  Each workflow's final reporting job (gh-aw's `conclusion`) now queues
  across pull requests instead of running per pull request, so it may start
  a little later when several rounds finish together.

### 1.2.1 to 1.3.0

The `sdd-developer` and `idea-assessor` rules now live in one place, the
*SDD agents' rules* section of `.github/copilot-instructions.md`, which every
Copilot cloud agent session gets in its prompt, with or without the custom
agent ([why](setup.md#one-source-for-the-agents-rules)). A Copilot hook
checks the session time budget after every tool call, and review triage
routes short Copilot rounds to a cheaper model. There's no new secret,
variable, label, or setting, so `setup-repo.sh` doesn't need a re-run.
Bring in the changes, then:

- **Replace the marked rules block as a unit.** The *Every agent session*
  section of `.github/copilot-instructions.md` is replaced by *SDD agents'
  rules*, which holds the full rules between `<!-- sdd-agents:start -->` and
  `<!-- sdd-agents:end -->`. Delete your old *Every agent session* section,
  paste the template's marked block in its place as a unit, and keep your
  other sections, and any instructions of your own, outside the markers.
  Rules you changed in the old section go into the block only if they
  change how the agents work; `Harness checks` fails when the markers are
  missing, hold another section, or the rules appear outside them. From now
  on, each upgrade replaces that block as a unit.
- **Profiles you customized.** `.github/agents/sdd-developer.agent.md` and
  `idea-assessor.agent.md` now keep only their front matter and a pointer.
  Keep your front matter changes (for example `model:`) there, and move rule
  changes into the agent's part of the new section. `Harness checks` fails
  when a profile's body grows past 1,000 characters, loses the pointer, or
  repeats the rules.
- **Your own agentic workflows or reviewers.** They load the same file. The
  new section's first paragraph tells review triage, the spec-conformance
  review, Copilot code review, the intakes, and the dashboard to ignore it;
  name your own workflows there if they shouldn't follow it.
- **Review triage tiers.** `sdd-review-triage.md` and its lock file changed:
  the `lock` job now writes the thread snapshot and picks the round's model
  ([tiers](setup.md#review-triage-model-tiers)). If you customized the
  workflow, merge your changes and run `gh aw compile` with gh-aw v1.4.4
  (`GH_AW_VERSION` in `ci.yml`). The cheap tier is `gpt-6.1-terra` at
  medium effort: make sure the `COPILOT_GITHUB_TOKEN` account's catalog
  has it, or change `TIERS` in that workflow and keep the strong tier equal
  to `engine.model` and threat detection. **Re-run failed jobs** on a triage
  run now fails on purpose; use **Re-run all jobs** or add
  `sdd:re-triage`.
- **Run *Spec Kit sync* after merging.** The `agentic` extension is 1.4.0:
  a new `speckit.agentic.budget` command and a `post_tool_use` runtime
  event, which Spec Kit writes into `.github/hooks/speckit.json` as a
  `postToolUse` hook ([time budget](setup.md#session-time-limit-and-budget)).
  If you added hooks of your own to that file, keep them: Spec Kit replaces
  only its own entries. The preset is unchanged. Cloud agent sessions read
  hooks from the default branch only, so the hook starts working once the
  upgrade and the sync are on it.
- **The setup step, the session-start file, and `.gitignore`.**
  `copilot-setup-steps.yml` has a new step after the checkout, *Record the
  session start for hooks*. It copies `SDD_SESSION_START` to the
  session-start file `.specify/extensions/agentic/.runtime/session-start`
  and to `/tmp/sdd-session-start`, which `gates.py budget` reads when a
  hook doesn't inherit the variable. `.gitignore` ignores
  `**/extensions/agentic/.runtime/` (the session-start file and the budget
  hook's log). If you customized either file, keep both changes, or a push
  could commit those files.
- **Check the hook once.** After the sync, in one cloud agent session, the
  first push's result should end with `Session time budget: N of 59 minutes
  left`, and `cat .specify/extensions/agentic/.runtime/budget-hook.log`
  shows one line per tool call. No log means the hook didn't run in the
  checkout.
- **What people notice.** The agents now create the pipeline's artifacts
  (`plan.md`, `tasks.md`, and the rest) without asking, and stop only at the
  human gates: the rules say the repository explicitly requests them. A
  follow-up session without the custom agent had asked for such a request
  first. If you customized the old section, keep that rule. The automatic
  continuation's `@copilot continue` comment names the rules' section.
  Review triage's round summary names the tier and why, and pushes in a
  cloud session show the minutes left.

### 1.2.0 to 1.2.1

A patch release: bring in the changes. There's no new secret, variable,
label, or setting, so `setup-repo.sh` doesn't need a re-run, and nothing in
`tooling/speckit/` changed, so *Spec Kit sync* has nothing to do. Then:

- **Recompile if you customized review triage.** The pre-check, thread
  snapshot, prompt, and finish job in `sdd-review-triage.md` changed. If you
  edited that file, merge your changes and run `gh aw compile`. If you
  customized `review-triager.agent.md`, merge guard 3 and procedure step 7.
- **Drop the "Unresolve first" step.** A `triage: apply` or
  `triage: <instructions>` in a resolved escalated thread is now carried
  out: triage replies there without resolving it again, and `SDD gates`
  fails ("waiting for triage") until that reply is there. A decision posted
  before triage's first reply in a thread counts too.
- **What else people notice.** `Harness checks` now fails a step written as
  an anchored or tagged flow mapping (`- &x {"uses": ...}`); write `uses:` as
  a block key instead. Without `GH_AW_AGENT_TOKEN`, when triage's push starts
  no checks (a private repository), the finish job dispatches `CI` and
  `SDD gates` and posts a 🔔 asking for a push or a reopen.

### 1.1.1 to 1.2.0

Long implementations now run in bounded, pushed sessions, and they can
continue by themselves. Bring in the changes, then:

- **Re-run `tooling/repo/setup-repo.sh owner/repo`.** It sets the new
  repository variable `SDD_AUTO_CONTINUE` (default `off`). To turn on
  [automatic continuation](setup.md#automatic-continuation):
  `SDD_AUTO_CONTINUE=on tooling/repo/setup-repo.sh owner/repo`. This
  repository uses `on`.
- **Run *Spec Kit sync* after merging.** The `agentic-sdd` preset and the
  `agentic` extension are 1.3.1: one pushed commit per task, one `tasks.md`
  phase (at most 10 tasks) per implement session, a time-budget check before
  each task and loop round, a clean pause, and the converge safety valve
  counted across sessions (`converge_gap_passes`; older ledgers default to
  0).
- **Keep the setup file's new parts.** `copilot-setup-steps.yml` now sets
  `timeout-minutes: 59` (Copilot applies it to the whole session; 1.1.1 had
  15) and starts with *Record the session start*, which the time budget
  reads. If you customized the file, merge both, and keep that step first.
- **What people notice.** An implementation pauses after each phase, or
  when fewer than 12 minutes of the session remain. The status block shows
  ⏸️ **Paused** and the task count. With `SDD_AUTO_CONTINUE=off`, comment
  `@copilot continue` to start the next session; with `on`, the triage sweep
  does it (up to 8 sessions per approval, a 🔔 when it stops). Each session
  costs its own AI credits.
- **The relay's sender.** With `SDD_AUTO_CONTINUE=on`, the sweep posts the
  relay with `GH_AW_AGENT_TOKEN`. The token's owner needs write access and
  must not be in `GH_AW_GITHUB_BLOCKED_USERS`; otherwise the sweep warns and
  relays nothing. No new token permission is needed.
- **Instructions you customized.** The *Every agent session* rules in
  `.github/copilot-instructions.md` and the `sdd-developer` profile now say
  to push after every logical step and to respect the session budget. Merge
  them into your copies.
- **New workflow permissions, no action needed.** `SDD gates` reads Actions
  runs (`actions: read`) to show whether continuation stopped, and the
  triage sweep job reads issues (`issues: read`) for the stop notice.

### 1.1.0 to 1.1.1

A patch release: bring in the changes; there's no new secret, variable,
label, or setting, so `setup-repo.sh` doesn't need a re-run. If you edited
`sdd-review-triage.md` or `sdd-triage-sweep.yml`, merge your changes and run
`gh aw compile`. What changes:

- A 🔔 names the `[review]` pull request when threat detection keeps review
  triage's fixes off the branch.
- The triage sweep starts a waiting run for a Copilot review request that
  started none, and no longer starts review triage twice for one pull
  request. Waiting runs are named `SDD triage sweep: wait for PR #N`.
- *Spec Kit sync* run by hand on a branch other than the default commits to
  that branch instead of opening a pull request into it.

### 1.0.0 to 1.1.0

Nothing breaks if you only bring in the changes: every new behavior works
without action or stays off until you turn it on. Then:

- **Re-run `tooling/repo/setup-repo.sh owner/repo`.** It now also requires
  actions pinned to full-length commit SHAs (keeping your allowed-actions
  policy). The [tag ruleset](setup.md#tag-ruleset-and-immutable-releases)
  it creates lets only repository admins create, update, or delete any tag,
  not just `v*` release tags. The script also turns on immutable releases,
  sets Copilot code review to **Adaptive** effort, uses CodeQL's extended
  queries, and sets the repository variable `SDD_INTAKE_ASSIGN` (below). Do
  the new manual steps it prints: cap Copilot's review effort at **Balanced**,
  and optionally limit code reviews to people with explicit access.
- **Choose how the intakes start Copilot** with `SDD_INTAKE_ASSIGN`
  ([setup](setup.md#intake-assignment)). `auto`, the default, keeps 1.0.0's
  behavior: `sdd:ready` and `assess:ready` assign Copilot, which runs at the
  model's default effort because GitHub ignores the effort an API assignment
  asks for. `manual` keeps every intake check but asks a maintainer, with a
  🔔, to assign Copilot from the issue's **Assign** → **Copilot** dialog with
  the agent, Claude Opus 5.5, and High. Later `@copilot` comments keep the
  task's model and effort (verified on #81), so one choice covers the whole
  feature. This repository uses `manual`. To switch:
  `SDD_INTAKE_ASSIGN=manual tooling/repo/setup-repo.sh owner/repo`.
- **Models and cost.** `sdd-developer` and `idea-assessor` now run on Claude
  Opus 5.5 (their agent profiles and the intakes). Opus at High uses more AI
  credits than 1.0.0's Sonnet: #81's first session cost about 95 AIC, where
  Sonnet sessions cost 18 to 58. To stay on Sonnet, change `model:` in the two
  profiles and in `sdd-intake.md` and `assess-intake.md`, then run
  `gh aw compile` ([models per agent](setup.md#models-per-agent)).
- **Follow-up sessions drop the custom agent.** An `@copilot` comment starts a
  session without `sdd-developer` or `idea-assessor`, so the agents' essential
  rules are now also in `.github/copilot-instructions.md`. If you customized
  that file, merge the new *Every agent session* section into your copy.
- **Run *Spec Kit sync* after merging.** The `agentic-sdd` preset is 1.2.0:
  clarify asks about the structure of visual output, a converge answer that
  changes scope reopens the design gates, and changed tasks supersede open
  analyze questions. The *Feature request (SDD)* form has an optional
  *Expected visuals or UX* field.
- **Update open pull requests' branches** after the upgrade merges. `SDD
  gates` now runs its scripts from the default branch, but review triage, the
  spec-conformance review, and the triage sweep's waiter run from each pull
  request's merge commit. *SDD conflicts* asks once per change on pull
  requests that still run an older copy.
- **Review triage pushes with `GH_AW_AGENT_TOKEN`.** No new secret: the
  token you already have for the intakes now also pushes triage's validated
  fixes, so their checks start and count in the merge box like your own
  pushes. Its permissions already cover this (Contents and Pull requests:
  write; no Workflows, so workflow files stay escalated). gh-aw's
  `Commit pushed:` link on the pull request appears as the token's owner.
  Without the secret, triage pushes with `GITHUB_TOKEN` and a 🔔 asks a
  maintainer to approve any runs GitHub holds.
- **What people notice in review triage:** `triage: explain <question>` asks
  for more detail before deciding; at the round limit triage still carries out
  a decision; one reply starts one run; and an escalated thread that someone
  resolves without a `triage:` decision (Copilot code review resolves its own
  outdated threads) keeps failing `SDD gates` until a person decides it.
