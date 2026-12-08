# Versioning and upgrades

> **Allegro:** Allegro adopted the harness from the template's `main` branch
> at commit
> [`cbdcb0a`](https://github.com/PerfectThymeTech/agentic-engineering/commit/cbdcb0a9a98c640d614b38db2f2c2d3954e31bbc)
> (2026-12-08): release 1.0.0 plus the changes listed under *Unreleased* in the
> template's changelog at that commit. `tooling/TEMPLATE_VERSION` therefore
> says `1.0.0`. For the next upgrade, diff from that commit rather than from
> the `v1.0.0` tag (`from=cbdcb0a9a98c640d614b38db2f2c2d3954e31bbc` in step 2
> below, after fetching the template's `main`), then set
> `tooling/TEMPLATE_VERSION` to the release you take. Allegro's own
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
   to=refs/template/tags/v1.1.0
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
