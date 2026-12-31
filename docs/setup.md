# Setup and configuration

> **Allegro:** this page comes from the
> [agentic-engineering](https://github.com/PerfectThymeTech/agentic-engineering)
> template (see [versioning](versioning.md) for the adopted release). Allegro
> is already set up, so start with the reference sections. The repository
> variables hold its current choices for `SDD_INTAKE_ASSIGN`,
> `SDD_AUTO_CONTINUE` and `SDD_TRIAGE` (`gh variable list`), and the setup
> script keeps them. A variable that isn't listed has its default.
>
> The template's `CI` workflow is **Foundation CI** in Allegro. Its
> `Project checks` job only aggregates other jobs, so review their commands
> manually when the doctor reports `UNKNOWN`.
>
> Allegro's own development environment is described in
> [development setup](development-setup.md).

Set up a project with the steps in the first section. Everything after it is
reference: open a section when a step or a notification sends you there.

## Use this baseline in a new repository

1. **Create the repository** with **Use this template** on the template's
   page, and check that the Copilot cloud agent is enabled for it.
2. **Apply the settings** from a checkout, and do what the script prints:

   ```bash
   tooling/repo/setup-repo.sh owner/new-repo
   ```

3. **Do the [manual steps](#manual-steps)** in the web UI.
4. **Create the [two secrets](#secrets-for-the-agentic-workflows)**, then
   turn on the automation:

   ```bash
   tooling/repo/enable-agentic-workflows.sh owner/new-repo
   ```

5. **Clean up what belongs to the template**, in your first pull request
   (label `sdd:exempt`):
   - Remove its feature history. Your issue numbers start again at 1, so
     your issue #37 would otherwise resume the template's feature 037:

     ```bash
     git rm -r -q --ignore-unmatch -- 'specs/[0-9][0-9][0-9]-*' '.specify/assessments/[0-9][0-9][0-9]-*'
     ```

   - Replace the names of the template's repository and maintainers in
     `.github/ISSUE_TEMPLATE/config.yml`, `.github/CODEOWNERS`,
     `CONTRIBUTING.md`, `README.md`, and the manifests under
     `tooling/speckit/`.
   - Run `gh aw compile` and commit the `*.lock.yml` files: the dashboard's
     schedule depends on the repository's name.
   - Keep `tooling/TEMPLATE_VERSION`, which [upgrades](versioning.md) need,
     and the copyright notice in `LICENSE`. You may add your own notice.
6. **Tailor the constitution.** Run `/speckit-constitution` in a pull request
   with the `constitution` label. Keep the principles and fill in *Technology
   Constraints*. For web pages and AI features, there are
   [two more principles to copy](#optional-principles).
7. **Connect your build once the first feature picks a stack.** Put its build
   and test commands in the `Project checks` job
   (`.github/workflows/ci.yml`), the tools agents need in
   `copilot-setup-steps.yml`, and the command names in
   [review triage's allowlist](#let-review-triage-run-your-checks-and-read-sources).

Then open a *Feature request (SDD)* issue and follow the
[process](process.md). The [preflight](#read-only-setup-and-upgrade-preflight)
checks your setup at any time.

## Manual steps

These settings have no API that can change them. Steps 1, 2, and 9 matter for
every project; the others depend on your needs.

1. **Let checks run on Copilot's pull requests.** Settings → Copilot → Cloud
   agent → turn off *Require approval for workflow runs*. Otherwise someone
   must select **Approve and run** after every agent push. Keep it on if
   people you don't trust can start the agent.
2. **Secrets.** Create [both tokens](#secrets-for-the-agentic-workflows).
3. **Firewall.** Settings → Copilot → Cloud agent → *Internet access*: allow
   your stack's package registries if the recommended list doesn't cover
   them, and the [hosts your ideas link to](assessment.md#web-research-and-the-firewall).
4. **Optional: Copilot approvals.** Settings → Copilot → Code review lets
   Copilot approve pull requests and count toward merge requirements. You can
   then require one approval in the ruleset. Keep the admin bypass: whoever
   asked Copilot for a pull request can't approve it.
5. **Optional: checks on Spec Kit sync commits.** GitHub doesn't run checks on
   commits pushed with the default token until someone approves them. Add an
   Actions secret `SPECKIT_SYNC_TOKEN` (a GitHub App token, or a fine-grained
   token with *Contents* and *Pull requests* write access) to run them.
6. **Optional: daily dashboard.** `gh variable set SDD_DASHBOARD --body on`.
   It also lists scheduled workflows whose last run failed or was
   cancelled. Check the [cost](#models-per-agent) first.
7. **On your phone.** In GitHub Mobile, turn on notifications for Copilot
   sessions, and save the issue filter `is:open label:sdd:needs-input`.
8. **Optional: code review limits.** Settings → Moderation options → *Code
   review limits* → **Limit to users explicitly granted read or higher
   access** hides reviews from strangers in a public repository. They never
   count toward merging either way.
9. **Cap Copilot's review effort at Balanced.** Settings → Copilot → Code
   review → *Maximum review effort* → **Balanced**. Keep the default effort
   **Adaptive**. Without the cap, a review of a larger pull request can run
   for half an hour and then fail to post.

The application's app roles aren't part of this list: a directory administrator creates them with
the identity script, described in [environments.md](environments.md). That includes the optional
approver role for [approval before publishing](configuration-guide.md#approval-before-publishing).
Nobody has it until [#297](https://github.com/PerfectThymeTech/allegro/issues/297) assigns it and
switches approval on.

## Secrets for the agentic workflows

The agentic workflows run on your own Copilot license. They need two personal
access tokens, stored as Actions secrets with these names:

| Secret | Used for | Permissions | Owner and access |
| --- | --- | --- | --- |
| `COPILOT_GITHUB_TOKEN` | Copilot inference in all five workflows | **Account → Copilot Requests: Read**, nothing else ([create it pre-filled](https://github.com/settings/personal-access-tokens/new?name=COPILOT_GITHUB_TOKEN&description=GitHub+Agentic+Workflows+-+Copilot+engine+authentication&user_copilot_requests=read)) | **Your user account**, never an organization. *Public repositories* access is enough. The account needs a Copilot license, which pays for the runs |
| `GH_AW_AGENT_TOKEN` | Assigning Copilot to issues, pushing review triage's fixes, and [automatic continuation](#automatic-continuation) | **Repository → Actions, Contents, Issues, and Pull requests: Read and write** ([create it pre-filled](https://github.com/settings/personal-access-tokens/new?name=GH_AW_AGENT_TOKEN&description=GitHub+Agentic+Workflows+-+Agent+assignment&actions=write&contents=write&issues=write&pull_requests=write)) | Your user account, or **the organization** that owns the repository. **Only this repository.** Copilot sessions start as you |

For each token:

1. Open the pre-filled link, check the owner, access, and permissions against
   the table, choose an expiration date, and generate the token.
2. Store it with `gh secret set <NAME> --repo <owner>/<repo>`, which prompts
   for the value, or under Settings → Secrets and variables → Actions.
3. Set a reminder to replace it before it expires.

Use fine-grained tokens. A classic token with `repo` also works for
`GH_AW_AGENT_TOKEN`; GitHub App tokens and the `gho_` token that
`gh auth token` prints don't. An organization may have to approve the token
first.

**When a token is missing or expired:** a workflow whose secret is missing, or
starts with `PLACEHOLDER`, stops before any AI runs and says which one. An
expired `COPILOT_GITHUB_TOKEN` fails at the Copilot step. An expired
`GH_AW_AGENT_TOKEN` leaves issues unassigned and rejects triage's pushes
(`Bad credentials`).

### Share the secrets across an organization

Store both tokens once as organization secrets and select the repositories
that may use them. The CLI needs the `admin:org` scope:

```bash
gh secret set COPILOT_GITHUB_TOKEN --org <org> --visibility selected --repos <repo>
gh secret set GH_AW_AGENT_TOKEN --org <org> --visibility selected --repos <repo>
```

- `--repos` replaces the whole list. To add one repository later, use
  Organization settings → Secrets and variables → Actions.
- `GH_AW_AGENT_TOKEN` must have the organization as resource owner and access
  to every repository that shares it.
- A repository secret with the same name wins, so delete old copies.
- On GitHub Free, organization secrets reach public repositories only.

## Turn on the agentic workflows

The workflows skip every event unless the repository variable
`AGENTIC_WORKFLOWS` is `on`. Once both secrets exist and the workflows are on
the default branch, turn them on or off with:

```bash
tooling/repo/enable-agentic-workflows.sh owner/repo
tooling/repo/enable-agentic-workflows.sh --off owner/repo
```

The script checks that the secrets exist, not that they work.

## Read-only setup and upgrade preflight

The optional doctor checks your setup without changing anything. Run it from
the repository root, before activation and around an
[upgrade](versioning.md#upgrade-a-repository-created-from-the-template). It
needs Python 3.10 or later:

```bash
python3 -I tooling/repo/doctor.py
python3 -I tooling/repo/doctor.py --compile --repo owner/repo
python3 -I tooling/repo/doctor.py --github --repo owner/repo
```

| Command | Checks |
| --- | --- |
| Default, offline | Local tools, pinned versions, generated files, hooks, agent profiles, and whether triage may run your project's commands |
| `--compile` | Whether the agentic workflows' lock files match their sources. Needs the pinned gh-aw version |
| `--github` | Secret names, repository switches, and required checks on GitHub, with read requests only |

Use your own repository's name, not the template's. Each line says `VERIFIED`,
`FAILED`, or `UNKNOWN` (check it yourself) with a next step. The command exits
with 1 if anything failed. It can't tell whether a token works or a
[model is available](#models-per-agent), so also try one real issue.

### Compare required ruleset checks

`--github` compares the checks that GitHub requires on your default branch
with [`tooling/repo/rulesets/main.json`](../tooling/repo/rulesets/main.json)
in your checkout:

- **`FAILED`, missing required checks:** GitHub doesn't require a check, or
  its provider, that the file lists. Fix the ruleset in Settings → Rules.
- **`VERIFIED`, additional or stricter requirements:** GitHub requires more
  than the file, often because of an organization rule. Confirm that it's
  intended.
- **`UNKNOWN`:** the comparison wasn't possible. The line says what to check.

It doesn't look at classic branch protection, bypass rights, or other
ruleset settings.

## Intake assignment

The repository variable `SDD_INTAKE_ASSIGN` decides what happens after
`sdd:ready` or `assess:ready` passes the intake's checks:

| Value | Result |
| --- | --- |
| `auto` (default) | The intake assigns Copilot as the owner of `GH_AW_AGENT_TOKEN`. Hands-off, but sessions run at the model's default effort |
| `manual` | A 🔔 asks a maintainer to assign Copilot in the issue: **Assign** → **Copilot**, with the `sdd-developer` agent (`idea-assessor` for an idea), Claude Opus 5.6, and High |

`manual` gives the strongest runs, because GitHub ignores the effort that an
automatic assignment asks for, and a task keeps the effort it started with.
Change it with `gh variable set SDD_INTAKE_ASSIGN --body manual`.

## Automatic continuation

A long implementation pauses when its
[session time](#session-time-limit-and-budget) is nearly up, until someone
comments `@copilot continue`. With `SDD_AUTO_CONTINUE=on`, the triage sweep
posts that comment as the owner of `GH_AW_AGENT_TOKEN`, who needs write access.
It's off by default:

```bash
gh variable set SDD_AUTO_CONTINUE --body on
```

- It continues only an approved implementation on Copilot's branch, with no
  open question, no waiting triage, and no Copilot session running.
- It stops after 8 sessions per approval, when a session makes no progress,
  or when Copilot doesn't start within 20 minutes. The status block says so,
  and usually a 🔔 does too. Comment `@copilot continue` to go on.
- It names the model that a person last named in a pull request comment, for
  example `@copilot+claude-opus-5.6:high continue`. If nobody did, the session
  keeps its task's model.
- If you continue a session yourself, with or without a model, it doesn't
  continue the same one again.
- If a pause goes unnoticed, comment `@copilot continue`, or run **SDD triage
  sweep** from the Actions tab with the pull request's number.
- Each session costs its own [AI credits](#cloud-agent-model-and-effort).

## Review triage on request

Review triage starts by itself after each review and each reply. If you collect
the findings and have them fixed in one go, turn that off, so that triage
doesn't work on the same branch at the same time:

```bash
gh variable set SDD_TRIAGE --body on-request
```

Then only the `sdd:re-triage` label starts a round, also to carry out a
`triage:` reply. Open findings still block the merge. Fix them, resolve their
threads and reply `triage: fixed <commit>`, or add the label. Everything else,
such as the next review and automatic continuation, works as before. `auto` is
the default.

## Daily AI credit budget

Each agentic workflow may use a limited number of AI credits (AIC) in a rolling
24 hours. Above that, gh-aw doesn't start its agent. For the spec-conformance
review and review triage, a comment on the pull request says so. The other
workflows open an issue that ends in *exceeded daily AI credits budget*. The
workflow runs again once enough of the usage is more than 24 hours old, but
events it stopped aren't repeated: add the label again or rerun the workflow.

A cancelled run without usage data counts as the most that one run may use: 400
credits for these two workflows (`max-ai-credits` in their `.md` files), 1,000
for the others.

gh-aw's own limit is 5,000, which review triage can reach on a busy day. If you
haven't set one, `setup-repo.sh` sets 15,000, which **allows up to three times
as much AI use** for each agentic workflow. It never changes an existing value.
Choose your own limit with a repository or organization variable:

```bash
gh variable set GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS --body 5000
```

## Notifications

When something starts waiting on a person, one 🔔 comment mentions the person
who opened the issue and the maintainers, without AI. It lists only what is
open:

| What waits | Where |
| --- | --- |
| Questions, approval, or an escalated review thread | Pull request |
| Missing information, or an issue ready to [assign](#intake-assignment) | Issue |
| A finished draft to mark ready | Pull request |
| A review that only a person can start now | Pull request |
| A merge conflict | Pull request ([conflict scans](#conflict-scans-and-recovery)) |
| A check that failed in the merge queue | Pull request |

GitHub notifies you only about new comments. So a new question, approval
request, finished draft, conflict or failed check in the queue replaces the
comment, and everything else edits it. More escalated threads don't notify you
again while earlier ones wait. Once nothing is open on an open pull request,
its comment disappears.

No notice comes for a question that you answered in a comment after the last
push, or for a conflict while a Copilot session runs there: the session merges
the default branch itself. Once a pull request is ready, maintainers other than
its author get GitHub's review request instead.

If the branch runs an older copy of the review automation, an open notice says
so without notifying you. Problems with the automation itself get their own 🔔,
once each: a command or URL that
[triage was denied](#let-review-triage-run-your-checks-and-read-sources),
fixes or checks that need your approval, and stopped
[automatic continuation](#automatic-continuation).

The maintainers are the people in `.github/CODEOWNERS`; teams are skipped. To
name others, run `gh variable set SDD_MAINTAINERS --body "alice bob"`.

## Models per agent

The agents that review work use a different model family than the agents that
do it. All of them name their model explicitly:

| Agent | Runs in | Model | Typical cost | Change it in |
| --- | --- | --- | --- | --- |
| `sdd-developer` | Copilot cloud agent | `claude-opus-5.6`, effort **high** (the Assign dialog and the comment model picker set it; an automated assignment runs the model's default, [see below](#cloud-agent-model-and-effort)) | About 95 AIC per working session, 30–34 for a near-empty one | `model:` in `.github/agents/sdd-developer.agent.md`, and `assign-to-agent` in `.github/workflows/sdd-intake.md` |
| `idea-assessor` | Copilot cloud agent | `claude-opus-5.6`, effort **high** (as for `sdd-developer`) | As for `sdd-developer` | `model:` in `.github/agents/idea-assessor.agent.md`, and `assign-to-agent` in `.github/workflows/assess-intake.md` |
| SDD spec-conformance review (`spec-reviewer`) | gh-aw | `gpt-6.2-sol?effort=high`, threat detection the same | 20–50 AIC per review | `engine.model` in `.github/workflows/sdd-spec-review.md`, and `model:` in the agent file for IDE use |
| SDD review triage (`review-triager`) | gh-aw | Two tiers, chosen per round ([see below](#review-triage-model-tiers)): **strong** `gpt-6.2-sol?effort=high`, **cheap** `gpt-6.2-sol?effort=medium`; threat detection always strong | 60–110 AIC per round | `TIERS` in `.github/workflows/sdd-review-triage.md` |
| SDD intake, Assess intake | gh-aw | `claude-opus-5.6?effort=high`, threat detection the same | About 60 AIC per issue | `engine.model` in `sdd-intake.md` and `assess-intake.md` |
| SDD daily dashboard | gh-aw | `claude-opus-5.6?effort=high` | 75–95 AIC per run, so 2,200–2,800 a month | `engine.model` in `sdd-dashboard.md` |
| Copilot code review | GitHub | GitHub's choice, effort **Adaptive** with a maximum of **Balanced** | — | `setup-repo.sh`; the maximum is [manual step 9](#manual-steps) |

**Check access before you rely on a model.** An unavailable model fails the
run at its first request.

- `gh aw models` lists what the `COPILOT_GITHUB_TOKEN` account can use.
- The Assign dialog's model picker shows what the person who assigns Copilot
  can use. With `SDD_INTAKE_ASSIGN=auto`, that's the owner of
  `GH_AW_AGENT_TOKEN`.
- On Copilot Business and Enterprise without zero data retention, an
  administrator must first
  [enable Claude Opus 5.6](https://github.blog/changelog/2026-12-21-claude-opus-5-6-and-claude-sonnet-5-6-in-github-copilot/#enabling-access).

**To change a model,** edit the files in the last column and this table, run
`gh aw compile`, and run the harness tests. They check that the settings, the
table, and the separate model families agree. Then open an `sdd:exempt` pull
request. gh-aw accepts the efforts `low`, `medium`, and `high`. In an IDE, pick
the effort yourself: a profile can't set it.

### Review triage model tiers

Fixed rules pick the tier before the agent starts. The round summary names the
tier and why.

- **Cheap:** round 1 with at most 3 threads that need action, all short
  Copilot code review findings without replies, and none
  security-relevant.
- **Strong:** everything else, such as a person's decision, a finding from a
  person or the spec review, a later round, or anything that touches
  workflows, the harness, dependencies, or security.

The limits are next to `TIERS` in `.github/workflows/sdd-review-triage.md`.
If you change the strong tier, also change the fallback `engine.model` and the
threat detection model in that file, `engine.model` in `sdd-spec-review.md`,
and `model:` in both reviewers' agent files.

### Let review triage run your checks and read sources

Review triage tests a fix before it pushes it, but it may run only the
commands on its allowlist: `git`, `python3`, `python`, `mktemp`, `node`, `jq`,
and `shellcheck`. Without your project's commands, it escalates fixes that it
can't verify.

In `.github/workflows/sdd-review-triage.md`, add the name of each command that
your `Project checks` job runs, your linter and formatter (for example `ruff`),
and the package ecosystem if a check installs packages
([list](https://github.github.com/gh-aw/reference/network/)):

```yaml
network:
  allowed: [defaults, node]
tools:
  bash: ["git:*", "python3:*", "python:*", "mktemp:*", "node:*", "jq:*", "shellcheck:*", "npm:*"]
```

Only the command name counts: `"pwsh:*"` works, a full command line doesn't.
To let triage check outside sources, add their hosts to `network.allowed` and
uncomment `web-fetch:`. Don't add `curl`: it stays blocked. Then run
`gh aw compile` and commit both workflow files. Leave out `rm`: it can't be
limited to triage's own files, and triage doesn't need it.

When triage was denied a command or URL, a 🔔 on the pull request names the
line to add. Add it only if it's really one of your checks.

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

### Skip your expensive jobs when only specs changed

In a pull request, `Harness checks` and `Project checks` are skipped if only
files under `specs/` differ from the base, or from the newest commit with a green
CI run that included `Project checks`, among the pull request's last 100 commits.
A skipped job counts as passed. In every other case they run. Manually started
runs always run them.

`Harness checks` are also skipped if none of the files that they read differs from
the default branch, for example in a pull request that changes only your product. The
list is `HARNESS_FILES` in `ci.yml`. The job checks out only these files, so a check
of yours that needs another one fails until you add it there.

The merge queue skips both if a green CI run of the same pull request has tested
exactly the same files (without `specs/`). That is the case if `main` hasn't moved
since that run and nothing is ahead in the queue. The log of *Changed files* links
that run. As its last step, `Project checks` stores the proof for three days: a small
artifact, `tested-<hash of the files>`. Pull requests from forks, and anything that
can't be checked, run everything.

A push to `main` skips them, too, if the merge queue has just tested exactly this
commit: its CI run there passed, with `Project checks` green or skipped as above. After a direct
push, without a queue, or if that can't be checked, they run.

To skip your own expensive jobs too, make each one in `.github/workflows/ci.yml`
depend on `changes` and add the skip condition. For a job with no dependencies:

```yaml
  e2e:
    needs: changes
    if: ${{ !cancelled() && needs.changes.outputs.code != 'false' }}
```

If the job already has `needs`, append `changes` to the existing list rather
than adding a second `needs` key. Keep any existing `if` logic. Because
`!cancelled()` replaces the implicit `success()` check, explicitly require
success for prerequisites that must pass. For example:

```yaml
  e2e:
    needs: [build, changes]
    if: ${{ !cancelled() && needs.build.result == 'success' && needs.changes.outputs.code != 'false' }}
```

- Keep `!cancelled()`. Without it, the job is skipped when *Changed files* is
  skipped, and that counts as passed.
- If `Project checks` only collects the results of other jobs, never skip it:
  a failed job that still ran would then block nothing. Let it always run, and
  accept a skipped project job only when `changes` said so. Require `changes`
  to succeed on pull requests, but accept its expected skip on other events:

  ```yaml
    project:
      name: Project checks
      needs: [changes, build, e2e, secrets]
      if: ${{ always() }}
      runs-on: ubuntu-latest
      steps:
        - env:
            EVENT: ${{ github.event_name }}
            CODE: ${{ needs.changes.outputs.code }}
            JOBS: ${{ toJSON(needs) }}
          run: |
            jq -e --arg event "$EVENT" --arg code "$CODE" '
              .changes.result as $selector
              | ($selector == "success" or ($selector == "skipped" and $event != "pull_request"))
                and (del(.changes) | all(.[].result;
                  . == "success" or (. == "skipped" and $code == "false")))
            ' <<< "$JOBS"
  ```

  Then add the last two steps of the template's `Project checks` to this job, after
  the step above, with their condition unchanged:
  `if: github.event_name == 'pull_request' && needs.changes.outputs.code == 'true'`.
  The step above fails unless all your jobs passed, and `code == 'true'` says that
  none of them was skipped. Anything weaker would let the queue count untested code
  as tested. Without these two steps, the queue runs everything.

- If a job reads `specs/`, let it skip only after the merge queue:
  `if: ${{ !cancelled() && (github.event_name != 'push' || needs.changes.outputs.code != 'false') }}`
- Don't add the skip condition to a job that has to run on `main` after every
  merge, for example a deployment or a job that saves the cache for pull requests.
  If it needs `Project checks` or another skipped job, directly or through other
  jobs, GitHub skips it too, unless its own condition contains `!cancelled()`:

  ```yaml
    deploy:
      needs: project
      if: ${{ !cancelled() && github.event_name == 'push' && (needs.project.result == 'success' || needs.project.result == 'skipped') }}
  ```

- A push still cancels the running CI. If a commit's CI didn't finish, the
  next push runs everything, even if it changes only `specs/`.
- Without a merge queue, bring the branch up to date with `main` before you
  merge. A skipped run doesn't test newer changes on `main`.

> **Allegro:** *Foundation CI* keeps the `changes` job although some checks
> read `specs/` (secret scan, tooling and contract tests, documentation).
> These all run in the native checks. In such a pull request, the native checks
> run only them. On `main` after the queue, the native checks are skipped; in
> the merge queue, they always run completely. The candidate history is never
> skipped. `Harness checks`, the browser tests, runtime tests, images,
> Terraform and the end-to-end journey are skipped in such a pull request, in
> the merge queue if the pull request's CI has tested the same code, and on
> `main` after the queue. `Project checks` accepts a skipped job for no other
> reason. `Harness checks` are also skipped in a pull request that changes none of
> the files in `HARNESS_FILES`
> ([Windows validation](testing.md#windows-validation)).

### Cloud agent model and effort

| How a session starts | Model and effort |
| --- | --- |
| **Assign** → **Copilot** dialog, the model picker under the comment box, the Agents tab, or GitHub Mobile | What you pick |
| Automatic assignment by an intake | Claude Opus 5.6 at the model's default effort |
| `@copilot` comment on the pull request | Those of the task it joins |
| `@copilot` comment that starts a new task, for example after you reassigned Copilot without choosing a model | Auto at the default effort. Pick the model and effort in the comment box |

To check a session, open its Actions run and look for `Model resolution` and
`Reasoning effort resolution` in the log.

## How the automation works

You don't need this part to use the template. It helps when something
behaves unexpectedly, or when you change the harness.

### What is configured

`setup-repo.sh` is safe to run again. It sets:

| Area | Setting |
| --- | --- |
| Merging | Squash only, with the pull request's title and body as the commit message; merged branches are deleted; auto-merge is allowed |
| Branch and tags | The [default-branch ruleset](#default-branch-ruleset-and-merge-queue), the [tag ruleset, and immutable releases](#tag-ruleset-and-immutable-releases) |
| Actions | A read-only default token, workflows may open pull requests, and [pinned actions](#actions-pinned-to-commit-shas) |
| Copilot code review | Repository instructions, effort Adaptive |
| Security | CodeQL with the extended queries, and in public repositories secret scanning, private vulnerability reporting, and approval for outside contributors' workflow runs |
| Labels, Discussions, variables | The [labels](../tooling/repo/labels.txt), Discussions, `SDD_INTAKE_ASSIGN`, `SDD_AUTO_CONTINUE`, and `SDD_TRIAGE` |

The checks come with the files:

- **`SDD gates`** checks the feature's ledger and review threads.
- **`Harness checks`** tests and lints the harness, and checks action pins and
  lock files.
- **`Project checks`** runs your build and tests. Both are skipped if
  [their files didn't change or were already tested](#skip-your-expensive-jobs-when-only-specs-changed).
- **`Dependency review`** fails when a pull request adds or updates a
  dependency with a known high or critical vulnerability. Update or replace
  the dependency. If the advisory doesn't apply, add its ID to `allow-ghsas`
  in `ci.yml`.

Dependabot proposes weekly updates of the pinned actions.

### Default-branch ruleset and merge queue

The [checked-in ruleset](../tooling/repo/rulesets/main.json) requires a pull
request, resolved review threads, the four checks above, and a squash
[merge queue](process.md#9-merge). It requires no approvals, so a single
maintainer can merge. Repository admins and the Copilot cloud agent can bypass
it, only through a pull request. To change the policy, edit the file and run
`setup-repo.sh` again.

- A workflow that produces a required check needs a `merge_group` trigger, or
  the queue waits for it until it times out.
- The queue waits up to 180 minutes for the required checks
  (`check_response_timeout_minutes`), and waiting for a free runner counts. A check
  without a result by then counts as failed. The time limits of the jobs in `ci.yml`
  usually end a check that hangs much earlier.
- Private repositories need GitHub Pro or Team for rulesets, and GitHub
  Enterprise Cloud for a merge queue. The script applies what GitHub accepts
  and prints the rest. Without a ruleset, the checks still show red or green,
  but nothing blocks the merge.

#### Copilot review only at checkpoints

Copilot reviews a pull request when it becomes ready, not after every push.
`SDD gates` needs a completed review of the content, so
[another one is requested](process.md#the-next-review-after-fixes) after fixes.
Once two reviews completed since the pull request became ready, the check only
lists the files that changed since, and a person decides whether to request
another.

To review every push, turn on *Review new pushes* in the live ruleset and in
the checked-in file. In some setups you have to act yourself:

- **`AGENTIC_WORKFLOWS` is off:** request Copilot again after the last
  relevant push, then rerun `SDD gates` if it failed before the review ended.
- **Pull requests from forks:** request further reviews and rerun `SDD gates`
  yourself.
- **No ruleset:** nothing to do while `AGENTIC_WORKFLOWS` is on: the first
  Copilot review is requested when the pull request becomes ready.
- **No Copilot code review at all:** ready feature pull requests can't pass
  `SDD gates`. Either turn it on, or remove the `uncovered()` check from
  `evaluate` in `tooling/ci/sdd_gates.py` and accept that nothing enforces a
  code review.

### Tag ruleset and immutable releases

Only repository admins can create, move, or delete tags. If you add a workflow
that tags releases, add the GitHub Actions app (`Integration` 15368) as a
bypass actor in `tooling/repo/rulesets/tags.json`. A published release is
immutable: its tag and assets can't change. Attach assets in the
`gh release create` command, or publish a draft after uploading them.

### Actions pinned to commit SHAs

GitHub fails any run that uses an action by tag or branch instead of a full
commit SHA, and `Harness checks` rejects such references. To turn the
repository setting off, clear **Require actions to be pinned to a full-length
commit SHA** under Settings → Actions → General.

### Copilot code reviews and the triage sweep

GitHub doesn't run workflows for the events of a Copilot code review; they end
as *action required* with no jobs. So the **SDD triage sweep**, which uses no
AI, starts review triage instead. It runs:

- when someone or something requests a Copilot review: it waits up to 10
  minutes for the result;
- when `SDD gates` finds something for it to do on Copilot's branch: a Copilot
  finding without a triage reply, or a finished session for
  [automatic continuation](#automatic-continuation);
- when `SDD gates` failed because review triage was running, and that round is
  over by now, on any branch;
- when the [next review](process.md#the-next-review-after-fixes) is due, on any
  branch of this repository;
- when you run it from the Actions tab with a pull request number.

Each pull request has its own queue, where a newer sweep replaces the waiting
one; GitHub shows the replaced one as cancelled.

It starts triage for unresolved Copilot findings that have no triage reply,
and refreshes `SDD gates` when a review has none. While a spec-conformance
review still runs, it starts no triage: the round after that review handles the
findings of both, also when the review fails or is cancelled. If a cancelled round left
`sdd:review-triage` behind, the sweep removes the label and reruns the failed
`SDD gates`. There's no schedule: if a
review came late and nothing happens, add `sdd:re-triage` or run the sweep.
After you dismiss a Copilot change request, rerun `SDD gates` yourself. In a
private repository, the wait uses Actions minutes, usually 2 to 5 per review.

### Conflict scans and recovery

**SDD conflicts** runs on supported branch pushes, excluding merge-queue refs
(`gh-readonly-queue/**`). It asks once per merge conflict to resolve it,
because GitHub runs no pull request checks until that happens.
After a push to the default branch, it also marks the open notices of pull
requests that still run an older copy of the review automation.

Normally each branch has its own queue. A newer push to the same branch
replaces its waiting scan, which GitHub then shows as cancelled; you don't
need to rerun that scan. GitHub ignores case in queue names, though, so
branches such as `Fix` and `fix` can replace each other's waiting scans.
The notifier matches branch names exactly, so the replacement may miss pull
requests the cancelled scan would have checked.

If a case collision cancelled a scan, or a scan failed or missed a pull
request, run a full scan: choose **Actions → SDD conflicts → Run workflow**
on the default branch. Repeating it posts nothing twice.

### One source for the agents' rules

`@copilot` follow-ups run without the custom agent, so the rules for
`sdd-developer` and `idea-assessor` live in the *SDD agents' rules* section of
[`.github/copilot-instructions.md`](../.github/copilot-instructions.md), which
every session reads. The agent profiles only point there. Change rules only
inside that marked block, and keep your own instructions outside it, because
an [upgrade](versioning.md) replaces it as a unit. `Harness checks` fails when
the block is damaged or a rule is copied elsewhere.

Hooks and the profiles of `sdd-developer` and `idea-assessor` always load from
the default branch, so a change takes effect after it merges. The profiles of
`spec-reviewer` and `review-triager` do so only when the automation starts the
run. When an event of the pull request starts it, they load from the base commit
that GitHub stored for the pull request. So after a change, merge the default
branch into open pull requests.

### Session time limit and budget

A cloud agent session on GitHub Actions ends after 59 minutes, including your
setup steps, and loses what it hasn't pushed. So the agent pushes one commit
per task, goes on with the next phase and then with converge while there is
time, and pauses cleanly when fewer than 12 minutes remain. A hook checks the
time after every tool call.

Keep `timeout-minutes: 59` in `copilot-setup-steps.yml`, which is the maximum,
and keep *Record the session start* as its first step. To check that the hook
runs, look at `.specify/extensions/agentic/.runtime/budget-hook.log` in the
session.

> **Allegro:** `copilot-setup-steps.yml` also prepares the uv environments,
> Node.js and Terraform. That time counts toward the 59 minutes.

## Optional principles

Copy a text into your constitution, as the last of the *Core Principles* and with
the next free number, in a pull request with the `constitution` label. Reviewers
then check it like every other principle. Without it, nothing checks for these
topics.

**If people use your product through web pages:**

```markdown
### <number>. Accessible Web Pages

Every web page MUST meet WCAG 2.2 Level AA. New and changed user journeys are
checked for this before a release.
```

**If a language model answers or acts in your product:**

```markdown
### <number>. Evaluated AI Behavior

A change to the product's model, prompts, instructions, tools or routing MUST
pass an evaluation before a release: versioned example conversations with pass
criteria, run against the change, with recorded results. A regression blocks the
release.

Until the project has such an evaluation, do a manual check before the release
instead, and record its scenarios and results in the pull request.
```

## Deploy to Azure

> **Allegro:** doesn't use this. Its deployment is described in
> [Environments](environments.md). Don't set the variable `AZURE`.

If your project runs in Azure, start with the [Azure guide](azure.md). It has the list
for your platform team and prepared settings for four stages. If it doesn't, there is
nothing to do: nothing starts.

## Public repositories

Anyone can open issues and comment in a public repository. These guards keep
strangers from steering an agent:

- **Issues.** An intake starts only when someone with write access adds the
  label, and only if the author and every commenter are collaborators. It
  locks the conversation first. Otherwise it removes the label. To pursue an
  outside idea, open a new issue in your own words and link the original.
- **What agents read.** The agentic workflows see only text from
  collaborators and this repository's own automation. To trust another
  account, add it to the variable `GH_AW_GITHUB_TRUSTED_USERS`; to exclude
  one, use `GH_AW_GITHUB_BLOCKED_USERS`.
- **Decisions.** Only `triage:` replies from people with write access count.
- **Pull requests from forks** get no secrets and no agents. Maintainers
  review them by hand ([contributing](../CONTRIBUTING.md)).
- **Instructions.** Reviewers' prompts come from the base branch, so a pull
  request can't rewrite its own reviewer.

GitHub turns off scheduled workflows in a public repository after 60 days
without activity; turn them on again in the Actions tab. Against spam, use
Settings → Moderation options → *Interaction limits*.

### Moving to a public organization repository

1. Turn the automation off:
   `tooling/repo/enable-agentic-workflows.sh --off owner/repo`.
2. Check what becomes public: every commit, branch, issue, pull request, and
   log. Scan the history for secrets and personal email addresses.
3. Transfer the repository. Issues keep their numbers, and secrets move along.
   In the organization's Copilot settings, allow the repository, and allow
   reviews with an external Copilot license if you review with your own.
4. Create a new `GH_AW_AGENT_TOKEN` with the organization as resource owner.
   Keep `COPILOT_GITHUB_TOKEN`, which belongs to your account.
5. Run `gh aw compile` in a checkout whose `origin` is the new address, and
   commit the lock files.
6. Change the visibility, run `setup-repo.sh owner/repo` again, and check the
   [manual steps](#manual-steps).
7. Turn the automation on again:
   `tooling/repo/enable-agentic-workflows.sh owner/repo`.

## Upgrade Spec Kit

1. Run **Spec Kit sync** from the Actions tab on the default branch with the
   version you want. Leave it empty to use `tooling/speckit/VERSION`.
2. Review the changes to `.github/skills/` and `.specify/` in the pull request
   it opens, then merge.

## Upgrade gh-aw

The lock files pin every action, so Dependabot leaves gh-aw alone. To upgrade:

1. Read the *Breaking Changes* in the release notes. Stay on stable releases.
2. Install the version, compile, and commit every `*.lock.yml` and
   `.github/aw/actions-lock.json`:

   ```bash
   gh extension remove gh-aw
   gh extension install github/gh-aw --pin <tag>
   gh aw compile --validate
   ```

3. In `.github/workflows/ci.yml`, change `GH_AW_VERSION` and the
   `github/gh-aw/actions/setup-cli` pin to the same release.
4. Open an `sdd:exempt` pull request. After the merge, try one cheap event,
   such as an incomplete test issue with `sdd:ready`.

## Change the harness

Never edit `.specify/` or `.github/skills/speckit-*` by hand: the next sync
overwrites them. Every change goes in its own `sdd:exempt` pull request.

| To change | Edit | Then |
| --- | --- | --- |
| How the Spec Kit commands behave | `tooling/speckit/presets/agentic-sdd/commands/` | Push the branch; **Spec Kit sync** regenerates the copies on it |
| The ledger, the agentic commands, or commit behavior | `tooling/speckit/extensions/agentic/`, `tooling/speckit/config/git-config.yml` | Same |
| Merge gates or the assessment outcome | `tooling/ci/` | `SDD gates` runs these scripts from the default branch, so a merged fix reaches every open pull request. Keep accepting the arguments that older workflow copies pass |
| Agentic workflows | `.github/workflows/<name>.md` | Run `gh aw compile` and commit the lock file. Open pull requests pick it up when their branch is updated |
| Agent profiles | `.github/agents/*.agent.md` | Takes effect after the merge; for `spec-reviewer` and `review-triager`, also merge the default branch into open pull requests ([why](#one-source-for-the-agents-rules)). If you change a `model:`, run `gh aw compile` |
| An action's version | `.github/workflows/*.yml` | Pin the full commit SHA with a `# vX.Y.Z` comment |

`python3 -m unittest discover -s tooling/tests` runs the harness tests.
