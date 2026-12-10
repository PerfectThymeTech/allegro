# Changelog

This changelog records how Allegro takes and changes the
[agentic-engineering](https://github.com/PerfectThymeTech/agentic-engineering)
harness (agents, agentic workflows, Spec Kit setup, and the scripts under
`.github/` and `tooling/`). The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Allegro's features
are recorded in `specs/`, and the template's own releases in the template's
changelog. Harness pull requests (`sdd:exempt`) add a line under
**Unreleased**; [docs/versioning.md](docs/versioning.md) explains upgrades.

## [Unreleased]

### Added

- Adopted the agentic-engineering harness from the template's `main` branch
  at commit `cbdcb0a9a98c640d614b38db2f2c2d3954e31bbc` (2026-12-08): release
  1.0.0 plus the template's unreleased changes at that commit
  (`tooling/TEMPLATE_VERSION` is `1.0.0`). This adds the custom agents, the
  agentic workflows (intake, assessment, spec-conformance review, review
  triage, dashboard), the SDD gates, triage sweep, conflict, assessment
  outcome and Spec Kit sync workflows, the issue and discussion forms,
  `tooling/`, `REVIEW.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE` (MIT),
  and the harness documentation in `docs/`.
- Spec Kit 1.4.7 (from 1.2.2) with bash scripts, the `agentic` extension,
  the `agentic-sdd` preset and the harness's hooks.
- Constitution 2.4.0: principles X to XVI carry the template's process
  principles; principles I to IX keep their numbers.

### Changed (Allegro differences from the template)

- `.github/workflows/ci.yml` keeps Allegro's application jobs next to
  `Harness checks` and `Dependency review`. `Project checks` passes only when
  every application job passed, and the workflow also runs on `merge_group`.
- The merge queue waits up to 60 minutes for checks (template: 30), because
  the application jobs take up to 45 minutes.
- The catalog `bug` extension stays installed (Spec Kit sync updates it); the
  local `caller-github` extension is removed, because `speckit.agentic.pr`
  opens and updates the pull request.
- `copilot-setup-steps.yml` also prepares Allegro's uv environments, Node.js
  and the pinned Terraform binary. Its `timeout-minutes` is 59 (template: 15):
  the cloud agent uses it as the limit for the whole session, setup included,
  and a PR #99 revision session timed out at 15 minutes before committing.
- Allegro's development guide moved from `docs/setup.md` to
  `docs/development-setup.md`; `docs/setup.md` is the harness setup page.
- Features 001 to 008 keep their numbers and have no gate ledger.
- Allegro's offline secret scan (`code/tools/scripts/check_secrets.py`)
  ignores the two kinds of lines that gh-aw generates in `*.lock.yml` and that
  only name secrets: the `GH_AW_SECRET_NAMES` list and the secret verification
  condition.

### Fixed

- `tooling/ci/check_action_pins.py` also checks quoted `uses` keys
  (`- "uses": ...`) and fails on `uses` keys it can't parse, such as flow
  mappings (`- {uses: ...}`), instead of passing them unchecked. Not yet in
  the template; propose it upstream.
