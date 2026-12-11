# Versioning and upgrades

> **Allegro:** Allegro adopted the harness from the template's `main` branch
> at commit
> [`cbdcb0a`](https://github.com/PerfectThymeTech/agentic-engineering/commit/cbdcb0a9a98c640d614b38db2f2c2d3954e31bbc)
> (2026-12-08) and upgraded it to release
> [1.2.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v1.2.0)
> on 2026-12-11 (diffed from `cbdcb0a`, not from `v1.0.0`).
> `tooling/TEMPLATE_VERSION` is `1.2.0`, so the next upgrade diffs from the
> `v1.2.0` tag as step 2 describes. "This repository uses …" in the upgrade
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

1. **Read the changelog** from your `tooling/TEMPLATE_VERSION` to the target
   release. A major release lists the actions it needs.
2. **Bring in the template's changes** on a branch, for example:

   ```bash
   git remote add template https://github.com/PerfectThymeTech/agentic-engineering.git
   # The template's tags go to their own namespace, so they never clash with yours.
   git fetch --no-tags template '+refs/tags/*:refs/template/tags/*'
   from="refs/template/tags/v$(cat tooling/TEMPLATE_VERSION)"
   to=refs/template/tags/v1.2.0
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
