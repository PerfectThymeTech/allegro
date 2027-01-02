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
- Upgraded the harness to template release 1.2.0 from `cbdcb0a`
  (`tooling/TEMPLATE_VERSION` is `1.2.0`). Implementations run in bounded,
  pushed sessions with a time budget and a clean pause, and can continue by
  themselves when `SDD_AUTO_CONTINUE` is `on`. The `agentic-sdd` preset and
  the `agentic` extension are 1.3.1 (Spec Kit sync updates the generated
  copies). Review triage pushes its fixes with `GH_AW_AGENT_TOKEN`, so their
  checks start like a person's push. `SDD_INTAKE_ASSIGN` chooses how the
  intakes start Copilot. The *Every agent session* rules are in
  `.github/copilot-instructions.md`, and `docs/vision.md` is new.
- Upgraded the harness to template release 1.4.0 from 1.2.0
  (`tooling/TEMPLATE_VERSION` is `1.4.0`), through 1.2.1 and 1.3.0. The
  `sdd-developer` and `idea-assessor` rules live once, in the marked *SDD
  agents' rules* block of `.github/copilot-instructions.md`, which replaces
  the *Every agent session* section, and the two profiles only point there
  (`tooling/tests/test_agent_rules.py` checks it). The `agentic` extension is
  1.4.0, with a `postToolUse` hook that checks the session time budget after
  every tool call. Review triage routes short Copilot rounds to a cheaper
  model and names any command or URL it was denied. The agentic workflows
  are compiled with gh-aw v1.4.8 (Copilot CLI 1.0.115).
- Upgraded from 1.4.0 through 1.5.0 to
  [agentic-engineering 1.6.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v1.6.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  Manual assignment now recommends GPT-6.3 Astra at High, with Claude
  reviewers. The denial job can comment on PRs and reports sanitized
  errors. Sweeps listen for Foundation CI, exclude merge queue completions
  and recheck paused sessions. Review decisions can be grouped; the compact
  PR summary links revision-specific evidence. New tasks group dependent
  changes and keep evidence outside approved task text. The `agentic-sdd`
  preset is 1.4.1 on Specify CLI 1.4.7. The read-only doctor is optional;
  automatic continuation stays on and CI recovery stays off. See the
  [rollout and rollback notes](docs/versioning.md#upgrade-notes).
- Upgraded from 1.6.0 to
  [agentic-engineering 2.0.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.0.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)). Agents
  settle small follow-up questions and minor findings themselves and list
  them for approval. The plan's evidence follows the scope of the change.
  Review triage makes at most two rounds of fixes on its own. Copilot reviews
  a pull request when it becomes ready, not on every push. All development
  agents, the intakes and the dashboard run on Claude Opus 5.6; reviews stay
  on GPT-6.2 Sol. Automatic CI recovery, the grouped *Review decisions*
  comment and the sweep's schedule are gone. Open feature pull requests need
  the steps in [the upgrade notes](docs/versioning.md#160-to-200).
- Constitution 8.0.0 allows these agent decisions (XI) and triage follow-ups
  (XIV), and adds the final `Refs #<issue>` line of a pull request (XVI).
- Upgraded from 2.0.0 to
  [agentic-engineering 2.0.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.0.1)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)). The setup
  and process guides are less than half as long. Code that only moved or got
  another name than the plan says no longer needs a new approval. Finished
  converge passes stay valid when the constitution changes on `main`. Agents
  that post a `triage:` decision for a person must name that person. Open
  feature pull requests need the new `main` merged into them
  ([upgrade notes](docs/versioning.md#200-to-201)).
- Upgraded from 2.0.1 to
  [agentic-engineering 2.1.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.1.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)). A review
  triage round without a fix pushes nothing, so it no longer restarts CI.
  Each pull request has one 🔔 notice, which comes back only when something new
  needs a person. Resolved review threads no longer need a reply each. *Who
  decided* in `REVIEW.md` says whose answers and approvals count. The next
  Copilot session and the conflict scans start sooner. Open feature pull
  requests need the new `main` merged into them
  ([upgrade notes](docs/versioning.md#201-to-210)).
- Upgraded from 2.1.0 to
  [agentic-engineering 2.2.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.2.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)). Copilot
  sessions use their full time instead of stopping after one phase. The next
  review after fixes starts by itself, up to
  [two of each kind](docs/process.md#the-next-review-after-fixes). Clarify
  picks a clearly better layout or diagram itself, and the approval confirms
  it. A reply or push no longer discards a triage round. A valid finding that
  Copilot closed as "won't fix" waits for a person. Open feature pull requests
  need the new `main` merged into them
  ([upgrade notes](docs/versioning.md#210-to-220)).
- Upgraded from 2.2.0 to
  [agentic-engineering 2.2.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.2.1)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  `SDD gates` no longer counts features that are already on `main` as part of
  a pull request. Open pull requests need no update for this, unless they
  change `tooling/ci/` ([upgrade notes](docs/versioning.md#220-to-221)).
- Upgraded from 2.2.1 to
  [agentic-engineering 2.3.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  The spec-conformance review that starts by itself after fixes is now a
  smaller follow-up. Read its notes before you merge, because they block
  nothing. The new repository variable `SDD_TRIAGE` can make review triage wait
  for `sdd:re-triage`; Allegro hasn't set it, so nothing changes there. Open
  pull requests need no update ([upgrade notes](docs/versioning.md#221-to-230)).
- Upgraded from 2.3.0 to
  [agentic-engineering 2.3.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.1)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  `SDD gates` no longer fails in the merge queue when several queued pull
  requests change neighbouring lines. Open pull requests need no update
  ([upgrade notes](docs/versioning.md#230-to-231)).
- Upgraded from 2.3.1 to
  [agentic-engineering 2.3.2](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.2)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  A repair of one fault stays lightweight when the fault breaks several approved
  requirements. When both reviews of a pull request run at the same time, one
  triage round handles the findings of both. Merge `main` into open pull
  requests so that this round also starts after a failed or cancelled
  spec-conformance review ([upgrade notes](docs/versioning.md#231-to-232)).
- Upgraded from 2.3.2 to
  [agentic-engineering 2.3.3](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.3.3)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  In upgrade pull requests, review triage no longer changes the template's
  files. Pull requests in a stack are reviewed and triaged like any other, and
  triage carries out a decision that a person confirms. Merge `main` into open
  pull requests so that their reviews use the new workflow and rules
  ([upgrade notes](docs/versioning.md#232-to-233)).
- Upgraded from 2.3.3 to
  [agentic-engineering 2.4.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.4.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  The pull request now says which check failed in the merge queue and when a
  review or triage round failed, instead of opening an issue for the round. A
  paused draft with a merge conflict continues by itself. A feature can build on
  another open pull request (`Builds on #N`), and `triage: fixed` records that a
  finding was right and is fixed. A review or triage run can use at most 400 AI
  credits. Merge `main` into open pull requests
  ([upgrade notes](docs/versioning.md#233-to-240)).
- Upgraded from 2.4.0 to
  [agentic-engineering 2.5.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.5.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  Reviews block less: a missing test for correct behavior no longer blocks a
  merge on its own, and one finding lists every place with the same mistake.
  Tests that depend on time run at least ten times before their commit.
  Allegro's own commands and habits for agents are now in
  [`copilot-instructions.md`](.github/copilot-instructions.md) under *This
  project's working rules*. Merge `main` into open pull requests
  ([upgrade notes](docs/versioning.md#240-to-250)).
- Upgraded from 2.5.0 to
  [agentic-engineering 2.6.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.6.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  Reviews stay with problems that happen in normal use. `main` no longer
  repeats the browser tests, runtime tests, images, Terraform and the
  end-to-end journey that the merge queue has just run, and `Project checks`
  accepts these skipped jobs there.
  `tooling/repo/pull_requests.py status` shows what each open pull request is
  still missing. Merge `main` into open pull requests
  ([upgrade notes](docs/versioning.md#250-to-260)).
- Upgraded from 2.6.0 to
  [agentic-engineering 2.6.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.6.1)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  Reviews no longer report a gap that lasts only a moment, or what a person's
  reply to a fixed finding leaves as it is on purpose, with a reason. Security
  or privacy holes and lost data stay exceptions. Merge `main` into open pull
  requests ([upgrade notes](docs/versioning.md#260-to-261)).
- Upgraded from 2.6.1 to
  [agentic-engineering 2.7.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.7.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  The merge queue skips the browser tests, runtime tests, images, Terraform and
  the end-to-end journey if a green CI run of the same pull request has tested
  exactly the same files outside `specs/`. The native checks and the candidate
  history always run. Agents can finish while `Project checks` is running,
  because the merge waits for it. Merge `main` into open pull requests
  ([upgrade notes](docs/versioning.md#261-to-270)).
- Upgraded from 2.7.0 to
  [agentic-engineering 2.8.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.8.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  Agents merge `main` only for a conflict, for something they need from it, or,
  on resume, if the agents' rules changed there, so they restart CI less often.
  Reviews check infrastructure changes for permissions, open networks, data loss
  and monthly cost. The template's Azure workflows are included but stay off:
  Allegro keeps its own deployment
  ([upgrade notes](docs/versioning.md#270-to-280)).
- Upgraded from 2.8.0 to
  [agentic-engineering 2.9.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.9.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  `Harness checks` is skipped if only `specs/` changed or if CI has already
  tested the same files. The dashboard lists scheduled workflows that fail.
  Answers to an agent's questions also count without the ID of the list, while
  the pull request has had only one list. Converge finishes with one push
  ([upgrade notes](docs/versioning.md#280-to-290)).
- Upgraded from 2.9.0 to
  [agentic-engineering 2.9.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.9.1)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  A citation in a spec whose text only moved to other lines no longer stops a
  pull request in the merge queue. Reviews don't report the state of required
  checks. `sdd:ready` and `assess:ready` start Copilot again after its pull
  request was closed
  ([upgrade notes](docs/versioning.md#290-to-291)).
- Upgraded from 2.9.1 to
  [agentic-engineering 2.10.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.10.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  The record that converge leaves in `gates.md` is about a tenth of its size.
  Every converge pass compares the whole feature, and converge also asks which
  test covers each approved answer and each behavior in the plan
  ([upgrade notes](docs/versioning.md#291-to-2100)).
- Upgraded from 2.10.0 to
  [agentic-engineering 2.11.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.11.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  `Harness checks` are skipped in a pull request that changes none of the files
  that they read. The spec-conformance review blocks only for findings with a
  real effect and lists the others as notes. A triage round that was cancelled
  no longer leaves its pull request blocked
  ([upgrade notes](docs/versioning.md#2100-to-2110)).
- Upgraded from 2.11.0 to
  [agentic-engineering 2.12.0](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.12.0)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  Agents push the last task of a feature together with the record of converge,
  so its last code commit normally needs one full CI run, not two. The
  spec-conformance review no longer blocks for a wrong value that appears only in
  a log or for a missing document without an effect, and its table names the
  file and the line again
  ([upgrade notes](docs/versioning.md#2110-to-2120)).
- Upgraded from 2.12.0 to
  [agentic-engineering 2.12.1](https://github.com/PerfectThymeTech/agentic-engineering/releases/tag/v2.12.1)
  ([#232](https://github.com/PerfectThymeTech/allegro/issues/232)).
  Before the last commit of an implementation, agents also run the existing tests
  of what they changed, and they repair a failed full CI run before they go on.
  A pull request that is opened as ready gets its first reviews by itself. For a
  rare case, review triage prefers simpler behavior to more code
  ([upgrade notes](docs/versioning.md#2120-to-2121)).

### Changed (Allegro differences from the template)

- Suspended mandatory Windows execution indefinitely. [Windows validation](docs/testing.md#windows-validation)
  runs the preparation, the checks and the console tests without a browser nightly and on
  demand, separate from required Ubuntu checks.
- `.github/workflows/ci.yml` keeps Allegro's application jobs next to
  `Harness checks` and `Dependency review`. `Project checks` passes only when
  every application job passed, and the workflow also runs on `merge_group`.
  In a pull request where only `specs/` changed, and on `main` after the merge
  queue has tested the same commit, the template's `changes` job skips the
  browser tests, runtime tests, images, Terraform and the end-to-end journey
  ([#515](https://github.com/PerfectThymeTech/allegro/issues/515)). The native
  checks read `specs/`: in such a pull request they run only the checks that do,
  and they are skipped only on `main` after the merge queue
  ([#655](https://github.com/PerfectThymeTech/allegro/issues/655)). The
  candidate history always runs.
- The catalog `bug` extension stays installed (Spec Kit sync updates it); the
  local `caller-github` extension is removed, because `speckit.agentic.pr`
  opens and updates the pull request.
- `copilot-setup-steps.yml` also prepares Allegro's uv environments, Node.js
  and the pinned Terraform binary. Its `timeout-minutes` is 59, as in the
  template since 1.2.0: the cloud agent uses it as the limit for the whole
  session, setup included, and a PR #99 revision session timed out at 15
  minutes before committing.
- Allegro's development guide moved from `docs/setup.md` to
  `docs/development-setup.md`; `docs/setup.md` is the harness setup page.
- Features 001 to 008 keep their numbers and have no gate ledger.
- `docs/vision.md` and three of its icons end with a newline, and the vision
  page names its icon folder without linking it, because Allegro's
  whitespace and documentation checks require final newlines and links to
  files.
- Allegro's offline secret scan (`code/tools/scripts/check_secrets.py`)
  ignores the two kinds of lines that gh-aw generates in `*.lock.yml` and that
  only name secrets: the `GH_AW_SECRET_NAMES` list and the secret verification
  condition.
- Review triage (`sdd-review-triage.md`) may run `uv`, which starts every
  Allegro check, and installs uv 0.13.10 with the same pinned
  `astral-sh/setup-uv` as CI, because the runner image has none. Its
  firewall allows the `python`, `node`, `github`, `terraform`, and
  `playwright` ecosystems (template: `defaults` only): the checks install
  from PyPI and npm, uv downloads Python 3.14 and 3.15 from GitHub release
  assets, and `ci.py prepare` and `frontend` download Terraform, its
  providers, and Chromium. Without them triage can't verify a fix and
  escalates it instead. It also allows `local` (the browser tests drive the
  management app on localhost) and installs CI's pinned Node.js 24.22.3 in a
  pre-agent step, completing the allowlist the maintainers approved.

### Fixed

- `tooling/ci/check_action_pins.py` also checks quoted `uses` keys
  (`- "uses": ...`) and fails on `uses` keys it can't parse, such as flow
  mappings (`- {uses: ...}`), instead of passing them unchecked. The
  template took this fix in 1.2.0, so Allegro now uses the template's copy.
- When the merge queue is rebuilt, `queue-cleanup.yml` stops the older test runs
  of the same pull request, which held the shared runners. The queue also waits
  up to 180 minutes for the required checks instead of 60
  ([#632](https://github.com/PerfectThymeTech/allegro/issues/632)). The template
  took the 180 minutes in 2.11.0.
