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
> [`1c4f10d`](https://github.com/PerfectThymeTech/agentic-engineering/commit/1c4f10dd27188d9ee27afc0c3d1a96018d83065c)),
> to
> [2.0.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.0.0)
> on 2026-12-25 (diffed from `v1.6.0`), to
> [2.0.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.0.1)
> on 2026-12-26 (diffed from `v2.0.0`), to
> [2.1.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.1.0)
> on 2026-12-26 (diffed from `v2.0.1`), to
> [2.2.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.2.0)
> on 2026-12-26 (diffed from `v2.1.0`), to
> [2.2.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.2.1)
> on 2026-12-27 (diffed from `v2.2.0`), to
> [2.3.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.0)
> on 2026-12-27 (diffed from `v2.2.1`), to
> [2.3.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.1)
> on 2026-12-27 (diffed from `v2.3.0`), to
> [2.3.2](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.2)
> on 2026-12-27 (diffed from `v2.3.1`), to
> [2.3.3](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.3)
> on 2026-12-28 (diffed from `v2.3.2`), to
> [2.4.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.4.0)
> on 2026-12-28 (diffed from `v2.3.3`), to
> [2.5.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.5.0)
> on 2026-12-29 (diffed from `v2.4.0`), to
> [2.6.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.6.0)
> on 2026-12-29 (diffed from `v2.5.0`), to
> [2.6.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.6.1)
> on 2026-12-29 (diffed from `v2.6.0`), to
> [2.7.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.7.0)
> on 2026-12-30 (diffed from `v2.6.1`), to
> [2.8.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.8.0)
> on 2026-12-30 (diffed from `v2.7.0`), to
> [2.9.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.9.0)
> on 2026-12-30 (diffed from `v2.8.0`), to
> [2.9.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.9.1)
> on 2026-12-30 (diffed from `v2.9.0`), to
> [2.10.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.10.0)
> on 2026-12-30 (diffed from `v2.9.1`), to
> [2.11.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.11.0)
> on 2026-12-31 (diffed from `v2.10.0`), to
> [2.12.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.12.0)
> on 2027-01-01 (diffed from `v2.11.0`), and to
> [2.12.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.12.1)
> on 2027-01-02 (diffed from `v2.12.0`).
> `tooling/TEMPLATE_VERSION` is `2.12.1`, so the next upgrade diffs from the
> `v2.12.1` tag as step 2 describes. "This repository uses …" in the upgrade
> notes below means the template's repository; Allegro's choices for
> `SDD_INTAKE_ASSIGN`, `SDD_AUTO_CONTINUE` and `SDD_TRIAGE` are the repository
> variables that `tooling/repo/setup-repo.sh` sets. Allegro's own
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

With a doctor that supports [required ruleset checks](setup.md#compare-required-ruleset-checks),
add `--github --repo OWNER/REPO` before upgrading to record any existing
differences. Repeat after upgrading against the same repository: the doctor
now uses the updated checkout's ruleset. Verify missing checks and provider
changes in GitHub even if all workflow runs passed.

1. **Read the changelog** from your `tooling/TEMPLATE_VERSION` to the target
   release. A major release lists the actions it needs.
2. **Bring in the template's changes** on a branch, for example:

   ```bash
   git remote add template https://github.com/PerfectThymeTech/agentic-engineering.git
   # The template's tags go to their own namespace, so they never clash with yours.
   git fetch --no-tags template '+refs/tags/*:refs/template/tags/*'
   from="refs/template/tags/v$(cat tooling/TEMPLATE_VERSION)"
   to=refs/template/tags/v2.12.1
   paths=(.github tooling docs .specify REVIEW.md ':(exclude).specify/assessments')
   # Changed and new files. Conflicts make this command fail; that's expected.
   git diff --no-renames --diff-filter=d "$from" "$to" -- "${paths[@]}" | git apply --3way
   # Files the template removed, even if you changed them.
   git diff --no-renames --diff-filter=D --name-only -z "$from" "$to" -- "${paths[@]}" |
     git rm -q --ignore-unmatch --pathspec-from-file=- --pathspec-file-nul
   ```

   Two messages need a closer look. `does not exist in index` means that your
   copy lacks a file the template changed, and that **nothing** was applied:
   exclude the file in `paths`, for example `':(exclude)path/to/file'`, and run
   the `git apply` command again. `No pathspec was given` only means that the
   template removed no files.

   Resolve conflicts in the files you customized. In `*.lock.yml` files, take
   the template's side: step 3 regenerates them. Do the same in the generated
   `.specify/` metadata (`.registry` files, `integrations/`), but keep the
   entries of your own extensions and presets: nothing brings them back. Check
   the removed files for changes of your own
   (`git diff --cached --diff-filter=D`).

   Keep your own versions of the constitution
   (`.specify/memory/constitution.md`), `.github/CODEOWNERS`,
   your entries under *How this project reads its rules* in `REVIEW.md`,
   the URLs in `.github/ISSUE_TEMPLATE/config.yml`, and anything under
   `specs/`. The template's own features (`specs/NNN-*`) and assessments
   (`.specify/assessments/NNN-*`) are its history, not part of the harness:
   never copy them, because their numbers would collide with your issues.
   Compare `README.md`, `CONTRIBUTING.md`, and `SECURITY.md` by hand
   (`git diff "$from" "$to" -- README.md`), since you probably rewrote them.
   In `.github/copilot-instructions.md`, replace the block from
   `<!-- sdd-agents:start -->` to `<!-- sdd-agents:end -->` (the agents'
   rules) with the template's as a unit, and keep your own instructions
   outside it, also your entries under *This project's working rules*.
3. **Regenerate and check:** run `gh aw compile` if a workflow changed (its
   `GH_AW_VERSION` is in `.github/workflows/ci.yml`), then
   `python3 -m unittest discover -s tooling/tests`. If
   `tooling/speckit/VERSION` changed, run **Spec Kit sync** after merging.
4. **Apply new settings:** `tooling/repo/setup-repo.sh owner/repo` is safe to
   re-run and adds new labels, settings, and ruleset rules. Do any new manual
   steps it prints.
5. **Open the upgrade pull request** with the `sdd:exempt` label, check that
   `tooling/TEMPLATE_VERSION` names the new version, and merge it through the
   usual reviews. Review triage doesn't change the template's files there by
   itself, because the fix belongs in the template. Agentic workflow prompts
   take effect after the merge, so trigger one cheap live event afterwards (for
   example, an incomplete test issue with `sdd:ready`), then delete it.
6. **Then update your constitution** if the template's changed. It needs its
   own pull request with the `constitution` label, right after the upgrade is
   merged. Compare them with
   `git diff "$from" "$to" -- .specify/memory/constitution.md`, take what you
   need by hand, and keep your own principles.

## Upgrade notes

Upgrading across several releases? Follow every section from your version on.

### 2.12.0 to 2.12.1

A patch release. Agents look for a failing test before it costs another full CI run. A pull
request that is opened as ready gets its first reviews by itself.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new repository setting, secret or label, so you can skip
`setup-repo.sh`. The constitution didn't change.

**In the upgrade pull request:**

1. **`.github/copilot-instructions.md`.** Replace the block of agents' rules as a unit, as in
   step 2 of the upgrade steps. The commands for start, implement and converge now point to
   *Test what you changed* and *Look at the last full run* there. With an old block, agents
   don't find the second rule.
2. **Only if you adapted the Spec Kit files:** these three commands changed. They need the same
   care as in [step 3 of 2.4.0 to 2.5.0](#240-to-250).

**After the upgrade is merged:** you don't have to update open pull requests. One that was opened
as ready and never got its first review can get it now, the next time `SDD gates` runs there.

**Not seen in real use yet:** an agent that follows the two rules about tests, and a triage round
with the new rules.

### 2.11.0 to 2.12.0

A minor release. Agents push the last task of a feature together with the record of converge,
so its last code commit normally needs one full CI run, not two. The spec-conformance review blocks less
often, and its table names the file and the line again.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new repository setting, secret or label, so you can skip
`setup-repo.sh`. The constitution didn't change.

**In the upgrade pull request, if you adapted one of these files:**

1. **Your own rules for agents,** for example under *This project's working rules*. Remove your
   copy of the old sentence that a commit with only `specs/` goes out "at the end of converge".
   It contradicts the new rule.
2. **`REVIEW.md` or `spec-reviewer.agent.md`.** In `REVIEW.md`, take over the end of *MINOR*
   under *How serious a finding is* and the shorter *Interface* row. In the reviewer's profile,
   take over how it cites files.
3. **Spec Kit files.** The commands for start, implement and specify changed. They need the
   same care as in [step 3 of 2.4.0 to 2.5.0](#240-to-250).

The changes in `ci.yml` affect only the template's own repository. If they conflict with yours,
keep your version.

**After the upgrade is merged:** you don't have to update open pull requests. Three things look
different:

- The last task normally appears on GitHub only when converge is done or the session pauses.
- A wrong value that appears only in a log or a measurement, or a missing document without an
  effect, is a note in the review's text. A missing approval still blocks.
- A bug's expected outcome is what its regression test shows. Figures of a later live run are
  success criteria.

**Not seen in real use yet:** a feature that ends with a single full CI run, and a review with
the new rule.

### 2.10.0 to 2.11.0

A minor release. `Harness checks` are skipped if a pull request changes none of the files that
they read, and the merge queue waits up to 180 minutes for the checks. Review triage waits less
for runners and frees a pull request that a cancelled round left blocked. The spec-conformance
review blocks only for findings with a real effect.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new secret or label.

**In the upgrade pull request, if you adapted one of these files:**

1. **`ci.yml`.** Take over these changes together: `HARNESS_FILES` at the top, the `if` and
   the two `sparse-checkout` lines of `harness`, and in `changes` the output `harness`,
   `DEFAULT_BRANCH` and the script. The harness tests look for them.
2. **Your own steps in `harness`, and your own tests in `tooling/tests`.** They see only the
   files in `HARNESS_FILES`. Add what else they read. A test of yours that expects `harness`
   to run on every change needs a change, too.
3. **`sdd-review-triage.md` or `review-triager.agent.md`.** Take over the changed reason for a
   skipped check, and in `sdd-review-triage.md` also `"shellcheck:*"` under `bash` and the
   part of the `finish` job that reruns `SDD gates`.
4. **`sdd-spec-review.md`.** Take over `labels: [sdd:re-review]` under `on:`. The label
   condition of the step with the ID `same_repo` is gone. The rest of its condition stays.
   The instructions about notes, threads and labels belong together with `REVIEW.md` (6).
5. **`sdd-gates.yml`.** Take over the two lines with `triage_running`. Without them, gates that
   failed on a triage round can stay red after the round until the next sweep. Also take over
   the step with the ID `other`, the output `red`, and the `if` and the last step of the
   `start` job: the changed `finish` job (3) relies on them.
6. **`REVIEW.md` or `spec-reviewer.agent.md`.** Take over the changes of both. In
   `REVIEW.md`, these are the section *How serious a finding is* and the last sentence of
   *How review comments are handled*.
7. **Spec Kit files.** The commands for plan and analyze changed. They need the same care as
   in [step 3 of 2.4.0 to 2.5.0](#240-to-250).

**A repository administrator, once:** set the queue's new limit. Run
`tooling/repo/setup-repo.sh owner/repo`, or change **Status check timeout** of the merge queue
under Settings → Rules → Rulesets to 180. Without this, the queue keeps your present limit and
everything else still works. If you raised the value in your own `main.json`, that difference
from the template can go.

**After the upgrade is merged:** you don't have to update open pull requests. Read the notes in
a spec-conformance review before you merge: they block nothing.

**Not seen in real use yet:**

- A pull request that skips only `Harness checks` and goes through a merge queue. A skip in a
  real run and the queue's rules are tested separately.
- The spec-conformance reviewer with the new rules. On paper, 12 of 24 earlier findings would
  still get a thread, and 2 of the 8 useful ones would become notes.
- The sweep that frees a pull request after a cancelled triage round, started by GitHub
  itself. It worked when it was started by hand.

### 2.9.1 to 2.10.0

A minor release. The record that converge leaves in `gates.md` is about a tenth of its size,
and every converge pass compares the whole feature. Converge also asks which test covers each
answer that you approved and each behavior in the plan.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template). You need no new
repository setting, secret or label, so you can skip `setup-repo.sh`. You can also skip
`gh aw compile`: no agentic workflow changed. The constitution and `REVIEW.md` didn't change.

**In the upgrade pull request:**

1. **Spec Kit files.** The converge command changed. It needs the same care as in
   [step 3 of 2.4.0 to 2.5.0](#240-to-250).
2. **Your own scripts, if one calls `convergence.py`.** The call with `operation: select` is
   gone. One call per pass is left, the assessment.

**After the upgrade is merged:** you don't have to update open pull requests, and no gate
reopens.

- **Features that have converged** stay converged. Leave their records as they are: there is
  no migration, and a record that you shorten by hand can lose its validity.
- **Features in the middle of converge** go on. An agent merges the default branch the next
  time it resumes there, and follows the new text from then on. The number of passes so far
  still counts. The next pass can find gaps that the earlier ones didn't ask about.
- **Going back to 2.9.1** isn't possible for a feature that has converged with 2.10.0, because
  the older script rejects the short record.

**Tried once so far:** one feature in the template's repository converged with the new text, in
two passes. Its record has 3,250 characters and was accepted at once. The review then found two
gaps that converge hadn't asked about. The questions for them (#541) are newer than that run,
so no agent has followed them yet. The scripts judge all 148 older records from two
repositories as before. Look at the first new record in a `gates.md`: it should have less than
5,000 characters. If it still contains `inventory`, the agent worked with the old text.

### 2.9.0 to 2.9.1

A patch release. Reviews no longer report a required check that is still running or has
failed. A finished pull request no longer fails in the merge queue because a text that its
spec cites moved to other lines. `sdd:ready` and `assess:ready` start Copilot again after its
pull request was closed.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new repository setting, secret or label, so you can skip
`setup-repo.sh`. The constitution and the Spec Kit commands didn't change.

**In the upgrade pull request:**

1. **`REVIEW.md`, if you adapted it.** In *SDD pull requests*, take over the point about the
   state of a required check. Remove "A failed check is a finding" and the sentence that starts
   with "Pending CI is not missing proof".
2. **`sdd-intake.md` or `assess-intake.md`, if you adapted them.** Take over all their changes
   together, then run `gh aw compile`. Two of them are easy to miss: the permission
   `pull-requests: read` and the line with `ASSIGN_TOKEN`. Without `ASSIGN_TOKEN`, the intake
   stops with an error, and Copilot doesn't start on any issue. The line uses the secret
   `GH_AW_AGENT_TOKEN`, which you already have.

**After the upgrade is merged:** you don't have to update open pull requests, and no gate
reopens. If the merge queue removed one with "Unverified requirement source", add it to the
queue again. If it fails once more, the message now names the citation: that text really
changed, or it occurs more than once in the document.

**Not tried yet:** starting an issue a second time in a real run of the intake. The single
steps are tested. Watch the first one: once Copilot is assigned, the intake comments that
Copilot is starting.

### 2.8.0 to 2.9.0

A minor release. The merge queue can skip `Harness checks`, too, and the daily dashboard
lists scheduled workflows that fail.

> [!IMPORTANT]
> **Did you adapt `.github/workflows/ci.yml`? Then the job `harness` needs two new lines,**
> `needs` and `if`:
>
> ```yaml
>   harness:
>     name: Harness checks
>     needs: changes
>     if: ${{ !cancelled() && needs.changes.outputs.code != 'false' }}
> ```
>
> They are required, in exactly these words: the harness tests look for them, so without
> them `Harness checks` fails in the upgrade pull request and in every one after it.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template). You need no
new repository setting, secret, label or token, so you can skip `setup-repo.sh`. Run
`gh aw compile`: two agentic workflows changed. The constitution and `REVIEW.md` didn't
change.

**In the upgrade pull request:**

1. **`ci.yml`, if you adapted it.** The upgrade often adds the two lines by itself. Check that
   they are there, and add them if not. *Changed files* and the last two steps of
   `Project checks` stay as they are since 2.7.0. Then look at what depends on this job:
   - A job of yours with `harness` in its `needs` is now skipped together with it. If it has
     to run anyway, give it
     [a condition of its own](setup.md#skip-your-expensive-jobs-when-only-specs-changed).
   - A test of yours that expects `harness` to run always needs a change, too.
2. **`sdd-dashboard.md` or `sdd-review-triage.md`, if you adapted them.** Take over the
   changes before you run `gh aw compile`.
3. **Spec Kit files.** The commands for start, clarify, analyze and converge changed. They
   need the same care as in [step 3 of 2.4.0 to 2.5.0](#240-to-250).
4. **Your own scripts.** If one calls `enable-agentic-workflows.sh --delete-automations`,
   remove the option: the script now stops there. Remove `--skip-automations`, too. It does
   nothing any more.

**After the upgrade is merged:** you don't have to update open pull requests. An agent
merges the default branch the next time it resumes there. No gate reopens. If the
dashboard is on, its next update shows whether a scheduled workflow fails.

**With Azure,** also take over the small change in the check of a stage, because an
upgrade doesn't copy `infra/`: `git diff "$from" "$to" -- infra`.

### 2.7.0 to 2.8.0

A minor release. Agents merge the default branch only when there is a reason, so they
cancel fewer test runs. There is also a start for projects in Azure, switched off.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template). You need no
new repository setting, secret, label or token, so you can skip `setup-repo.sh`. You can
also skip `gh aw compile`: no agentic workflow changed. The constitution didn't change.

**In the upgrade pull request:**

1. **`REVIEW.md`, if you adapted it.** Take over the new point *Infrastructure*.
2. **Spec Kit files.** The commands for start, clarify, analyze, implement and converge
   changed. They need the same care as in [step 3 of 2.4.0 to 2.5.0](#240-to-250).

**After the upgrade is merged:** you don't have to update open pull requests. An agent
merges the default branch the next time it resumes there, and follows the new rule from
then on. No gate reopens.

**Azure:**

- **Without Azure,** you have nothing to do. The upgrade brings `docs/azure.md` and two
  workflows. `azure-check.yml` starts only when `infra/` changes. `azure.yml` appears as a grey,
  skipped entry in the list of runs after each run of a workflow called `CI`, because GitHub
  can't hide it. It uses no machine and adds no check to pull requests. If your CI has another
  name, you don't see it.
- **With Azure,** read the [Azure guide](azure.md) first, also
  [what isn't tested](azure.md#what-isnt-tested): nobody has tried it in Azure yet. Bring in
  the Terraform once, after step 2 of the upgrade: `git checkout "$to" -- infra`. If you
  already have a folder `infra/` with other content, rename one of the two first. If your
  CI workflow isn't called `CI`, enter its name under `workflows` in `azure.yml`. Then
  [turn on](azure.md#turn-it-on) the deployment.

### 2.6.1 to 2.7.0

A minor release. The merge queue no longer repeats tests that the pull request has just
passed, and agents can finish while CI is still running.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template). You need no
new repository setting, secret, label or token, so you can skip `setup-repo.sh`. You can
also skip `gh aw compile`: no agentic workflow changed. The constitution didn't change.

**In the upgrade pull request:**

1. **`.github/workflows/ci.yml`, if you adapted it.** Check that both parts are there:
   - the job *Changed files* as a whole. It now also runs in the merge queue, and it has
     `actions: read`.
   - the template's last two steps of `Project checks`, *Name the tested code* and
     *Store the proof for the merge queue*, at the end of yours, with their condition
     unchanged. Without them, the queue runs everything, as before.

   If your `Project checks` only collects the results of other jobs, first read
   [what its condition has to be](setup.md#skip-your-expensive-jobs-when-only-specs-changed).
   A mistake there would count untested code as tested. If you wrote that condition
   yourself, also check what it expects from *Changed files*: in the merge queue, its
   result is now `success`, no longer `skipped`. With the old expectation, every run in
   the queue fails, starting with the upgrade.
2. **`.github/copilot-instructions.md`.** To let agents finish while CI is running,
   name the check that runs all your tests under *This project's working rules*. Use
   exactly these words, on a line or list item of its own and without bold text:

   ```markdown
   - Full suite: the check `Project checks`.
   ```

   It replaces your old entry for the full suite. Also remove what to run while CI isn't
   finished. Without this line, agents still need a finished CI run, or run all tests
   themselves. If CI fails after an agent has finished, see
   [When CI fails after convergence](process.md#when-ci-fails-after-convergence).
3. **The ruleset, if you added that line.**
   [Compare it with GitHub once](setup.md#compare-required-ruleset-checks). Agents read
   `tooling/repo/rulesets/main.json`, not GitHub, but only GitHub makes the merge wait.
   The line has no effect if the file ties the check to a GitHub App
   (`integration_id`), or if its ruleset isn't active for exactly the default branch.
4. **`REVIEW.md`, if you adapted it.** Take over the last point under *SDD pull
   requests*. Without it, reviews can report a check that is still running.
5. **Spec Kit files.** The converge command changed. It needs the same care as in
   [step 3 of 2.4.0 to 2.5.0](#240-to-250).

**After the upgrade is merged:** merge the upgraded default branch into open pull
requests. No gate reopens. Until then, the line has no effect there.

### 2.6.0 to 2.6.1

A patch release. Reviews no longer report a gap that lasts only a moment, or what a
person's reply to a fixed finding leaves as it is on purpose, with a reason. Security or
privacy holes and lost data stay exceptions.

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new setting, secret, label or permission, so you can skip
`setup-repo.sh`. **Spec Kit sync** isn't needed either.

**If you adapted `REVIEW.md`:** under *How serious a finding is*, take over the
paragraphs *Normal use* and *Later reviews* as a whole. If you customized
`sdd-spec-review.md`, take its changes together with them, because it refers to
*Later reviews*.

**After the upgrade is merged:** merge the upgraded default branch into open pull
requests. No gate reopens. Until then, Copilot's review uses the old rules there,
because it reads `REVIEW.md` from the pull request's own branch.

**If a job has to run on `main` after every merge,** for example a deployment, compare
it with the [setup guide](setup.md#skip-your-expensive-jobs-when-only-specs-changed).
GitHub also skips it if a job further up its `needs` chain was skipped.

### 2.5.0 to 2.6.0

> [!IMPORTANT]
> **Look at your `Project checks` job before you merge the upgrade.** If it only
> collects the results of other jobs, change its condition in the upgrade pull request
> (step 1). With the old one, it turns red on `main` after every merge from the merge
> queue, starting with the upgrade itself.

A minor release. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new repository setting, secret, label or permission,
and `setup-repo.sh` is optional. The constitution didn't change.

**In the upgrade pull request:**

1. **`.github/workflows/ci.yml`.** *Changed files* now also runs after a push to
   `main`. If the merge queue has just tested the same commit, the jobs that use it are
   skipped there.
   - **Your `Project checks` runs the build and tests itself,** as in the template:
     change nothing.
   - **It only collects other jobs,** usually with `always()` and a list in `needs`:
     it must accept a skipped job whenever *Changed files* says `false`, not only in
     pull requests. In the template's example, one line changes:

     ```diff
     -. == "success" or (. == "skipped" and $event == "pull_request" and $code == "false")))
     +. == "success" or (. == "skipped" and $code == "false")))
     ```

     If you wrote your own condition, also check what it expects from *Changed files*
     itself: after a push, its result is now `success`, no longer `skipped`.
   - **Another job in this file has to run on `main` after every merge,** for example a
     deployment, or a job that saves the cache for pull requests: don't give it the two
     lines that skip it. If `Project checks` or another skipped job is in its `needs`,
     GitHub skips it too, unless it has a condition of its own:

     ```yaml
     if: ${{ !cancelled() && github.event_name == 'push' && (needs.project.result == 'success' || needs.project.result == 'skipped') }}
     ```
2. **`REVIEW.md`, if you adapted it.** Take over the whole section *How serious a
   finding is*, the sentence on the status row **Builds on**, and the principles' names
   instead of their numbers. If you renamed a principle, use your name.
3. **`.github/copilot-instructions.md`, if you adapted it.** Under *Human gates*, take
   over the sentences on posting a person's decisions. They now point to
   `tooling/repo/pull_requests.py`.
4. **`.gitignore`.** The upgrade commands leave this file alone. See what's new with
   `git diff "$from" "$to" -- .gitignore`, and take over the lines by hand. Then
   run `git ls-files -ci --exclude-standard`. It lists files that you track although
   they are now ignored. If one holds a secret, remove it and replace the secret. If
   you keep source code in a folder such as `build/`, add an exception like
   `!path/to/build/`, or Git skips new files there.
5. **Spec Kit files.** The commands for implement and converge changed. They need the
   same care as in [step 3 of 2.4.0 to 2.5.0](#240-to-250).

**After the upgrade is merged:** merge the upgraded default branch into open pull
requests. No gate reopens. Until then, reviews can use the old rules there.

**Only if you customized `review-triager.agent.md`, `spec-reviewer.agent.md`,
`sdd-review-triage.md` or `sdd-spec-review.md`:** take their changes together with
`REVIEW.md`, because they refer to its new parts. In `sdd-review-triage.md`, keep the
new `watchdog-timeout` under `engine`.

**Optional:**

- **Merge queue.** The checks of a group now get 60 minutes. Your repository keeps its
  30 minutes until you run `tooling/repo/setup-repo.sh owner/repo` or change the value
  under Settings → Rules → Rulesets. Both work, and the preflight doesn't compare this
  value.
- **Two more principles** for your constitution, for
  [web pages and AI behavior](setup.md#optional-principles).

### 2.4.0 to 2.5.0

A minor release. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new repository setting, secret, label or permission,
so you can skip `setup-repo.sh`. The constitution didn't change.

**In the upgrade pull request:**

1. **`.github/copilot-instructions.md`.** Check that the section
   *This project's working rules* is there, above `<!-- sdd-agents:start -->`.
   Without it, `Harness checks` fails and says what to add. Then write your
   project's rules into it: the quick check after each task, the command that runs
   every test, and what you repeat in approvals. You can also do that later.
2. **`REVIEW.md`, if you adapted it.** Take over these parts:
   - under *Every pull request*, the questions on tests, *Changes during a wait* and
     *Parts that work together*
   - the section *How serious a finding is*
   - the section *How this project reads its rules*, at the end

   Remove the sentence "Constitution violations are always blocking". It contradicts
   the new section. Later upgrades keep your entries under *How this project reads
   its rules*.
3. **Spec Kit files.** The commands for start, implement and converge changed,
   and their generated copies are part of the changes. When you push the upgrade
   branch, **Spec Kit sync** runs by itself and corrects the copies if needed. If
   you customized the commands, resolve conflicts in `tooling/speckit/`, and take
   the template's side in the generated files and in
   `.specify/integrations/copilot.manifest.json`. After a commit from the sync, pull
   before you push again.

**After the upgrade is merged:** merge the upgraded default branch into open pull
requests. No gate reopens. Until then, `SDD gates` can still call recorded evidence
stale or missing there, or reset an approved repair after a change elsewhere in a
document that it cites. Agents follow the old working rules, and reviews and triage
rounds can use the old rules.

**Only if you customized `review-triager.agent.md`, `spec-reviewer.agent.md`,
`sdd-review-triage.md` or `sdd-spec-review.md`:** take their changes together with
`REVIEW.md`. An old reviewer profile still calls every violation of the constitution
BLOCKING.

### 2.3.3 to 2.4.0

A minor release. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new repository setting, secret, label or permission,
so you can skip `setup-repo.sh`. You can also skip **Spec Kit sync**.

**After the upgrade is merged:**

1. **Open pull requests.** Merge the upgraded default branch into them. Until then,
   GitHub can run an older copy of the workflows there.
   - **Works at once:** `triage: fixed` in a resolved thread, and the check for
     drafts with a merge conflict after a push to the default branch.
   - **Needs the merge:** the changed reviews and triage rounds, building on
     another open pull request, the 🔔 for a check that failed in the merge queue,
     and the check for merge conflicts after a push to the draft's own branch.
2. **Old failure issues.** Close the open issues that start with `[aw]` and name
   the spec-conformance review or review triage. Failures of these two are now
   reported on the pull request. A pull request without the merge from step 1 can
   still open one. Other agentic workflows keep their issues.

**A review or triage run can use at most 400 AI credits.** A run that reaches the
limit fails, and the pull request says that it failed. The highest use we saw in
231 runs was 206. The limit is `max-ai-credits` in `sdd-spec-review.md` and
`sdd-review-triage.md`. It overrides the variable `GH_AW_DEFAULT_MAX_AI_CREDITS`
in these two workflows; the others still use the variable. If you need more,
change the value in the workflow and run `gh aw compile`.

**Only if you customized these files:**

- **`REVIEW.md`.** Take over the sentence on `Builds on #N` under *Scope* and the
  new answers under *Escalated*.
- **`.github/copilot-instructions.md`.** Take over the sentences on
  `triage: fixed` in *Human gates* and on `Builds on #N` in *Working in parallel*.
- **`sdd-gates.yml` or `sdd-conflicts.yml`.** Take them together with
  `tooling/ci/`. With an old `sdd-gates.yml`, a feature can't build on another
  open pull request, and nothing says which check failed in the merge queue. With
  an old `sdd-conflicts.yml`, a draft with a merge conflict can still stand still.
- **`sdd-spec-review.md` or `sdd-review-triage.md`.** Take all of their
  changes, and those in `review-triager.agent.md`. If you only turn off the
  failure issues, nothing tells you when a review or a round fails.

### 2.3.2 to 2.3.3

A patch release with fixes for the reviews. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. You need no new setting, secret or label, so you can skip
`setup-repo.sh`. You can also skip **Spec Kit sync**.

**In the upgrade pull request, answer findings in template files yourself.** Your
old triage still runs there and can change these files. For each such finding,
resolve the thread, then reply
`triage: reject This belongs in the template.` If triage has already changed
the file, revert its commit, unresolve the thread and resolve it yourself, then
send the same reply. From the next upgrade on, triage rejects such findings or
asks you.

**After the upgrade is merged:**

1. **Open pull requests.** Merge the upgraded default branch into them. Until
   then, reviews and triage rounds there can still use the old workflow and
   rules. In a stack, start with the lowest pull request, then merge each branch
   into the one above it.
2. **Missing reviews in a stack.** If the spec-conformance review of a ready pull
   request was skipped, add `sdd:re-review` after that update.
3. **Expect more reviews if you use stacks.** Before, marking a pull request ready
   started the spec-conformance review only for the top one. Now every pull
   request in the stack gets its own, and triage rounds for its findings. For
   three ready pull requests, that's three first reviews instead of one. They
   count towards the [daily AI limit](setup.md#daily-ai-credit-budget). To save
   reviews, keep a pull request as a draft until you want it reviewed.

**Only if you customized `sdd-review-triage.md`, `sdd-spec-review.md` or
`review-triager.agent.md`:** both workflows need `max-stack: -1` under
`pull_request`, and the `lock` job in `sdd-review-triage.md` must no longer have
a condition on `stack`. Take the new rules for confirmed decisions in the triage
workflow and its agent file together. Otherwise they contradict each other.

### 2.3.1 to 2.3.2

A patch release with two fixes. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. No setting or label changed, so you can skip `setup-repo.sh`.
The generated Spec Kit files are part of the changes. If you customized their
sources in `tooling/speckit/`, **Spec Kit sync** regenerates them when you push
the upgrade branch.

**A repair of one fault stays lightweight** when the fault breaks several
approved requirements. Merge the upgraded default branch into open pull requests:
until then, a review there can still use the old rules. If the spec-conformance
review already blocks such a repair, add `sdd:re-review` after that update.
**Restores** in its spec must name every requirement that the fault breaks.

**One triage round for both reviews.** While a spec-conformance review runs,
Copilot's findings wait until it ends, and one round then handles the findings
of both. This works in open pull requests without an update. The round also
starts when the review fails or is cancelled, but for that, merge the upgraded
default branch into open pull requests: GitHub may run an older copy of the
workflow there. If no round starts after such a review, add `sdd:re-triage`.

**Only if you customized `sdd-spec-review.md`:** take it together with
`tooling/ci/`. With a mix, triage waits for a round that a failed or cancelled
review doesn't start.

### 2.3.0 to 2.3.1

A patch release with one fix. In the merge queue, `SDD gates` could fail with
"queue member doesn't merge cleanly" when pull requests ahead had changed
neighbouring lines. Nothing was wrong with the pull request itself.

The [upgrade steps](#upgrade-a-repository-created-from-the-template) are enough.
No workflow, setting or label changed, so you can skip `gh aw compile`,
**Spec Kit sync** and `setup-repo.sh`. Open pull requests need no update: in the
merge queue, `SDD gates` uses the scripts of the queued commit, which contains
the upgraded default branch.

If a pull request fails with this message before you upgrade, wait until the
ones ahead of it are merged. Then queue it again unchanged.

### 2.2.1 to 2.3.0

A minor release. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template), including
`gh aw compile`. There's no new secret or label, and the constitution is
unchanged. You can skip **Spec Kit sync** and `setup-repo.sh`.

After the upgrade is merged, the spec-conformance review that starts by itself
after fixes is a
[smaller follow-up](process.md#the-next-review-after-fixes), also for pull
requests that are already open. They need no update for this.

**Optional: start review triage only on request.** Set the
[repository variable](setup.md#review-triage-on-request) after the upgrade is
merged. Then merge the upgraded default branch into open pull requests. Until
then, reviews and replies can still start triage there, because GitHub may run
an older copy of the workflow.

**Only if you customized these files:**

- **`sdd-spec-review.md`.** Take it together with `tooling/ci/`. The new scripts
  start a follow-up review with an input, `since`, that the old workflow doesn't
  have, so with a mix the follow-up doesn't start.
- **`sdd-review-triage.md`, `sdd-gates.yml` or `sdd-triage-sweep.yml`.** Take the
  changes for `SDD_TRIAGE` in all of them before you set the variable. Otherwise
  triage can still start by itself, or messages promise a round that doesn't
  come.

### 2.2.0 to 2.2.1

A patch release with one fix. `SDD gates` could stay red with "must own exactly
one feature directory" when a branch had merged a commit before it reached the
default branch, for example from the merge queue.

The [upgrade steps](#upgrade-a-repository-created-from-the-template) are enough.
No workflow, setting or label changed, so you can skip `gh aw compile`,
**Spec Kit sync** and `setup-repo.sh`.

For open pull requests that don't change `tooling/ci/`, `SDD gates` uses the
default branch's scripts. If a check is already red because of this bug, rerun
it after the upgrade is merged; no branch update is needed. For pull requests
that change `tooling/ci/`, `SDD gates` runs the scripts from the pull request's
merge commit (or its head for a manually dispatched run). Update those
branches from the upgraded default branch before running `SDD gates` again.

### 2.1.0 to 2.2.0

A minor release. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template). There's no
new secret, label or setting that you need, and the constitution is unchanged.
**Spec Kit sync** starts by itself when you push the upgrade branch.

On the upgrade pull request itself, *Start review triage where Copilot threads
wait* fails after a Copilot review. It runs the scripts of your default branch,
which don't have the new command yet. The check isn't required, and it works
after the merge.

**For everyone**, after the upgrade is merged:

1. **Open feature pull requests.** Merge the upgraded default branch into them.
   Until then, their sessions still pause after one phase, and their summaries
   and hashes keep the old form. No gate reopens, and existing specs and ledgers
   need no change.
2. **Findings that Copilot closed as "won't fix".** If nobody answered a valid
   one, `SDD gates` now fails until a person decides, also on pull requests that
   passed before. To get it fixed, reply `triage: apply` in the thread. To leave
   it as it is, unresolve the thread and resolve it yourself, then reply
   `triage: reject <reason>`.
3. **Daily AI limit, only if you have none.** Run `setup-repo.sh` to raise it
   from gh-aw's 5,000 credits to 15,000. This
   [allows more AI use](setup.md#daily-ai-credit-budget). Otherwise you can skip
   the script.

You don't have to request reviews for open pull requests: when every finding is
closed and code changed since, `SDD gates` starts the missing ones on its next
run. After the upgrade, this can start several at once.

**Only if you customized these files:**

- **`ci.yml` with a `Project checks` that only collects other jobs.** If you gave
  it the skip condition for 2.1.0, replace it with the
  [corrected example](setup.md#skip-your-expensive-jobs-when-only-specs-changed).
  With the old one, a failed job can pass.
- **`REVIEW.md` or your constitution.** Clarify now picks the recommended visual
  itself. In your *Interaction* row, accept a `Visual decision:` or
  `Diagram decision:` line that the approval confirmed, not only a person's own
  answer. Otherwise the spec-conformance review reports each one.
- **`copilot-instructions.md`.** Take over the new sentence on escalated threads
  under *Human gates*. It's outside the `sdd-agents` block.
- **Review automation.** Take `sdd-gates.yml`, `sdd-triage-sweep.yml`,
  `sdd-continuation-wait.yml`, `sdd-review-triage.md`, `sdd-spec-review.md` and
  `tooling/ci/` together. The sweep now requests the reviews that the other two
  requested before, so with a mix of versions nobody may request them. Keep your
  project commands and allowed hosts, then run `gh aw compile`.

### 2.0.1 to 2.1.0

A minor release. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template). There's no
new secret, variable, label or setting. You can skip `setup-repo.sh`, and
**Spec Kit sync** starts by itself when you push the upgrade branch.

**For everyone**, after the upgrade is merged:

1. **Your constitution.** Add the template's new point ("An answer or approval
   counts as a person's when ...") to your *Humans Own Intent and Decisions*
   principle, in
   [its own pull request](#upgrade-a-repository-created-from-the-template)
   (step 6), and raise its version. Your constitution takes precedence over
   `REVIEW.md`, so a stricter sentence there still blocks approvals that an
   agent posts for you.
2. **Open feature pull requests.** Merge the upgraded default branch into them.
   Until then, their agents and conflict scans use the old version, and
   automatic continuation doesn't start Copilot's next session: comment
   `@copilot continue` yourself. No gate reopens, and approvals and finished
   converge passes stay valid.
3. **Open pull requests with escalated threads.** Rerun `SDD gates` on them.
   Threads that Copilot or a maintainer resolved no longer need a reply. If one
   that triage closed before 2.0 still blocks, reopen and resolve it yourself.

**Only if you customized these files:**

- **`ci.yml`.** Keep your build and test commands. Take the new `changes` job.
  Append `changes` to the existing `needs` list in `project` and your other
  expensive jobs (or add `needs: changes` if there are no dependencies), then
  add the skip condition without replacing existing conditions. Follow the
  [setup examples](setup.md#skip-your-expensive-jobs-when-only-specs-changed),
  especially if `Project checks` collects the results of other jobs or your
  tests read `specs/`.
- **`sdd-gates.yml` or `sdd-triage-sweep.yml`.** Take both, with
  `sdd-continuation-wait.yml` and `tooling/ci/`. `SDD gates` now starts the
  sweep, in its own `start` job.
- **`REVIEW.md`.** Add the new section *Who decided*. The spec-conformance
  review, review triage and the agents all refer to it. Leave out any older
  copy of the rule in your triage instructions.
- **Review and triage files.** `sdd-review-triage.md`, `sdd-spec-review.md`,
  `review-triager.agent.md` and `spec-reviewer.agent.md` changed. Keep your
  project commands and allowed hosts, then run `gh aw compile`.

### 2.0.0 to 2.0.1

A patch release with fixes and shorter guides. Follow the
[upgrade steps](#upgrade-a-repository-created-from-the-template). There's no
new secret, variable, label or setting, and the constitution is unchanged. You
can skip `setup-repo.sh`, and **Spec Kit sync** starts by itself when you push
the upgrade branch. Check these points:

- **Your own changes to the guides.** `docs/setup.md` and `docs/process.md`
  are rewritten. If you edited them, take the template's version and add your
  changes again. Some sections moved or are gone, so check your links to them.
- **Your own changes to the workflows.** `sdd-review-triage.md` and
  `sdd-spec-review.md` changed. Keep your project commands and allowed hosts,
  then run `gh aw compile`.
- **Your own changes to the review rules.** `REVIEW.md`,
  `spec-reviewer.agent.md` and `review-triager.agent.md` changed. Add the new
  rules to your version, above all *Who decided* in the triage instructions.
- **Agents that post `triage:` decisions for you.** Their replies must say who
  decided, for example "Decided by @octocat"
  ([how to answer](process.md#automated-review-triage)).
- **Open feature pull requests.** Merge the upgraded default branch into them.
  Until then, they keep the old gate checks. No gate reopens, and approvals
  and finished converge passes stay valid.

### 1.6.0 to 2.0.0

Plan for a break in feature work: open pull requests need attention before
or after the upgrade.

**Before you upgrade**

1. **Finish what is nearly done.** Merge open feature pull requests that are
   already approved, if you can. After the upgrade they need their gates
   reopened and a new approval. See
   [open feature pull requests](#open-feature-pull-requests).
2. **Turn on Copilot code review.** `SDD gates` now requires it on ready
   feature pull requests. See
   [what to do without it](setup.md#copilot-review-only-at-checkpoints).
3. **Check the models.** Development, intakes and the dashboard run on Claude
   Opus 5.6, reviews on GPT-6.2 Sol. The account that assigns Copilot needs
   `claude-opus-5.6`. The `COPILOT_GITHUB_TOKEN` account needs both. On
   Copilot Business or Enterprise without zero data retention, an
   administrator must enable Claude Opus 5.6 first. See
   [models per agent](setup.md#models-per-agent). If you can't use it, plan
   for [another model](#if-you-cant-use-claude-opus-56).
4. **Turn off automatic CI recovery** if you use it: delete the variable
   `SDD_AUTO_FIX_CI`.

**During the upgrade**

Follow the [upgrade steps](#upgrade-a-repository-created-from-the-template).
Take `.github/`, `tooling/`, `docs/` and `.specify/` in one pull request,
because the workflows and scripts depend on each other. Then:

1. **Match the principles by title.** Up to 2.5.0, `REVIEW.md`,
   `.github/agents/spec-reviewer.agent.md` and `docs/diagrams/parallel-work.md`
   name some of them by number. If yours have other numbers, correct them there.
   Later versions use the names, so you can take all three files without changes.
   Leave the constitution itself
   for its own pull request, after the merge.
2. **Keep your own settings in `sdd-review-triage.md`:** project commands,
   allowed hosts and setup steps. Add the new `mktemp:*` and `node:*`.
3. **Take the template's `sdd-triage-sweep.yml`.** It no longer names your CI
   workflow, so a custom name there isn't needed anymore.
4. **Delete `.github/sdd-ci-recovery.json`** if you have it.
5. **Check the `github/gh-aw/actions/setup-cli` pin** in
   `.github/workflows/ci.yml`. If Dependabot raised it, take the template's
   line, which matches `GH_AW_VERSION`.
6. **Use one development model everywhere.** If you changed models since
   1.6.0, some model lines conflict and others merge silently. Take the
   template's in every conflict, or
   [set your own](#if-you-cant-use-claude-opus-56) in every place.

**After the merge**

1. Update your constitution in a second pull request
   ([step 6](#upgrade-a-repository-created-from-the-template)). Agents follow
   it over the new commands, so you need the changes to two principles:
   *Humans Own Intent and Decisions* (agents settle small follow-ups) and
   *Separation of Duties* (follow-ups after two rounds of fixes). *Simplicity
   and Traceability* adds the final `Refs #<issue>` line.
2. Run `tooling/repo/setup-repo.sh owner/repo`. It turns off Copilot's review
   of every push. To keep that on, see
   [the setup guide](setup.md#copilot-review-only-at-checkpoints).
3. Run **Spec Kit sync**, even though the CLI version is unchanged.
4. Delete the label `sdd:ci-tracked`. If you used CI recovery, also delete the
   `sdd-ci-recovery` environment with its secrets.
5. Bring [open feature pull requests](#open-feature-pull-requests) up to date.
   Drafts and ready ones are both affected.

**What people do differently**

- Answer the first clarify round and decide CRITICAL and HIGH findings. Check
  the agent's [own decisions](process.md#what-the-agent-decides-itself) when
  you approve.
- Pick Claude Opus 5.6 and High when you assign Copilot or approve on
  GitHub.com. Automatic assignment (`SDD_INTAKE_ASSIGN=auto`) runs at the
  [model's default effort](setup.md#cloud-agent-model-and-effort).
- Decide each escalation with `triage: <decision>` in its own thread. The
  **Review decisions** comment is gone.
- If a Copilot review takes longer than 10 minutes, add `sdd:re-triage`. The
  sweep no longer runs on a schedule.

#### If you can't use Claude Opus 5.6

Set another model your accounts can use, such as `claude-opus-5.5`, in the
places listed under [models per agent](setup.md#models-per-agent) and in the
hints in `tooling/ci/notify.py`. Then run `gh aw compile` and commit the lock
files.

#### Open feature pull requests

Merge the upgraded default branch into each one, then look at its ledger
(`gates.md`). Idea assessments, `sdd:exempt` pull requests and merged features
need nothing.

| State | What to do |
| --- | --- |
| Clarify hasn't passed | Comment `@copilot continue`. |
| Clarify passed, never approved | Add the scope record and plan evidence (steps 3 and 5 below). No gate reopens. |
| Approved, now or at any time before | Reopen the gates and approve once more (all steps below). Finished tasks stay ticked. |

Copilot can do the steps. Comment
`@copilot follow "Open feature pull requests" in docs/versioning.md, then continue`.
You answer its questions and approve again.

Use Bash at the repository root in a full clone (`git fetch --unshallow`).
Set `dir` to your feature directory before running any of the steps below:

```bash
dir=specs/042-photo-albums
```

1. **List every earlier approval**, oldest first:

   ```bash
   approved=
   for commit in $(git log --reverse --format=%H -- "$dir/gates.md"); do
     if git show "$commit:$dir/gates.md" | grep -q '^approval: approved'; then
       [ -n "$approved" ] || echo "$commit"
       approved=1
     else
       approved=
     fi
   done
   ```

2. **Record what each approval covered.** Compare the design approved in that
   commit with the current work, then run this once for each commit, in that
   order:

   ```bash
   python3 .specify/extensions/agentic/scripts/python/gates.py log --feature-dir "$dir" \
     'reassessment {"approval": "<commit>", "changes": "<what you compared>", "scope": <scope>}'
   ```

   `<scope>` is the JSON object from step 3. Skipping an approval makes the
   gates ask for every kind of evidence, needed or not.
3. **Add the scope record** to `spec.md`, one
   [`sdd-scope` block](process.md#evidence-by-scope) with the true facts:

   ````markdown
   ```sdd-scope
   {"repair": false, "expected": "<observable result>", "source": null,
    "impact": {"internalOnly": {"value": "no", "fact": "<why>"}, ...}}
   ```
   ````

   `impact` needs all eleven facts: `internalOnly`, `intentChanged`,
   `interaction`, `interface`, `data`, `access`, `security`, `privacy`,
   `breaking`, `destructive` and `irreversible`, each `yes`, `no` or
   `unknown`.

4. **Reopen the gates** and commit this together with steps 2 and 3:

   ```bash
   python3 .specify/extensions/agentic/scripts/python/gates.py set --feature-dir "$dir" \
     clarify=pending plan=pending tasks=pending analyze=pending approval=pending \
     approved_by= implement=pending converge=pending
   ```

5. **Add the evidence to `plan.md`.** Run:

   ```bash
   python3 .specify/extensions/agentic/scripts/python/gates.py status --feature-dir "$dir" --format json
   ```

   Copy `track`, `reason` and `required` from its `evidence` object. Write the
   three labels as plain text, not bold, and add whatever else the output lists
   as missing:

   ```text
   Evidence: {"track": "...", "reason": "...", "required": ["..."]}

   Rationale: <why this design>

   Checks: <the commands that prove it>
   ```

6. **Go through the gates again.** Scan the spec, then run this and commit:

   ```bash
   python3 .specify/extensions/agentic/scripts/python/gates.py set --feature-dir "$dir" clarify=passed plan=done
   ```

   Then check the tasks and analyze. Run this and commit separately: in one
   commit, the plan change would reopen these gates.

   ```bash
   python3 .specify/extensions/agentic/scripts/python/gates.py set --feature-dir "$dir" tasks=done analyze=passed
   ```
7. **Approve again** (a person), then continue with the open tasks. Before the
   merge, the feature needs one new full converge pass, even if it had
   converged. Until then, `SDD gates` reports
   `missing evidence: current scope` on a ready pull request.

After each commit, this shows what is still missing:

```bash
python3 .specify/extensions/agentic/scripts/python/gates.py check --feature-dir "$dir" --require any
```

### 1.5.0 to 1.6.0

This minor release adds no required check or human gate. Keep existing
ledgers, approvals and task lists.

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
  gh-aw v1.4.8. The [Review decisions comment](https://github.com/PerfectThymeTech/agentic-engineering/blob/v1.6.0/docs/process.md#automated-review-triage)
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

1.6.0 also added optional automatic CI recovery. 2.0.0
[removes it](#160-to-200), so don't turn it on. If you already
use it, see its [1.6.0 notes](https://github.com/PerfectThymeTech/agentic-engineering/blob/v1.6.0/docs/versioning.md#automatic-ci-recovery).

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
