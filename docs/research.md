# Research and design decisions

This page records what was researched (December 2026), the opinions that came
out of it, and why the baseline is built the way it is. Sources are linked
inline; check them for changes before you rely on details.

## What the platform offers

### Spec Kit (v1.4.7, released 2026-12-02)

- **Process.** Core SDD: `constitution → specify → clarify → plan → checklist →
  tasks → analyze → implement → converge`. `converge` (new in 1.x) compares
  the code with the artifacts and appends missing tasks until the result is
  `Converged`. Clarify asks up to five questions per session; analyze is a
  read-only report that suggests fixes for the user to approve
  ([command reference](https://github.github.io/spec-kit/reference/agentic-sdd.html)).
- **Copilot integration.** `specify init --integration copilot` installs
  skills (`.github/skills/speckit-*/SKILL.md`, invoked as `/speckit-*`) and
  runtime events through `.github/hooks/speckit.json`
  ([Copilot integration](https://github.github.io/spec-kit/integrations/copilot.html)).
- **Customization without forking.** *Presets* override or compose commands
  and templates with `prepend`, `append`, `wrap` (`{CORE_TEMPLATE}`), or
  `replace-section`. *Extensions* add commands, templates, scripts, hooks
  (`before_*`/`after_*` for every core command), and runtime events.
  *Project-local overrides*, *workflows* (with resumable review gates),
  *bundles*, and *catalogs* complete the set
  ([customization](https://github.github.io/spec-kit/how-to/customization.html),
  [preset API](https://github.github.io/spec-kit/presets/api.html),
  [extension API](https://github.github.io/spec-kit/extensions/api.html)).
- **Bundled extensions.** `git` provides feature branches, numbering,
  `GIT_BRANCH_NAME`, `--number`, `--allow-existing-branch`, and per-phase
  auto-commit hooks. `github` provides `taskstoissues`. `agent-context` is
  opt-in and writes into the shared agent context file.
- **Parallel-safety primitives.** `SPECIFY_FEATURE_DIRECTORY`,
  `SPECIFY_FEATURE_NO_PERSIST`, a gitignored `.specify/feature.json`, and
  timestamp numbering ([core commands](https://github.github.io/spec-kit/overview/core.html)).
- **Persistence models.** Flow-back, flow-forward, living spec, and
  constitution-only ([persisting specs](https://github.github.io/spec-kit/how-to/persisting-specs.html)).
- **How Spec Kit builds itself.** Label-gated agentic workflows, human
  maintainers who decide every handoff, and conventional CI for deterministic
  checks ([agentic SDLC](https://github.github.io/spec-kit/guides/agentic-sdlc.html)).

### GitHub Copilot

- **Cloud agent sessions** start from issue assignment, the Agents tab,
  GitHub Mobile, the Copilot app, IDEs, `gh agent-task`, the CLI
  (`/delegate`), and the REST API. You steer them with `@copilot` pull request
  comments or the session prompt box. A session works on one branch
  (`copilot/*`) and opens one pull request
  ([start sessions](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/start-copilot-sessions),
  [manage and track](https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/manage-and-track-agents)).
- **Two environments.** Cloud-sandbox sessions continue across the web,
  Mobile, the Copilot app, and CLI `/resume`. Actions-based sessions (issue
  assignment, Automations) use `copilot-setup-steps.yml`, are limited to 59
  minutes (its `timeout-minutes`, which covers the whole session, setup
  included), and are fully non-interactive. Neither environment can pause to
  wait for a user's answer
  ([Copilot on GitHub](https://docs.github.com/en/copilot/concepts/copilot-surfaces/copilot-on-github),
  [hooks reference](https://docs.github.com/en/copilot/reference/hooks-reference)).
- **Customization.** Custom agents (`.github/agents/*.agent.md`, selectable in
  the assign dialog, Mobile, the CLI, and the API), repository and
  path-specific instructions (`excludeAgent: code-review | cloud-agent`),
  skills, hooks (`.github/hooks/*.json`, read from the default branch by the
  cloud agent), MCP servers, and Agents secrets and variables (which replace
  the `copilot` environment)
  ([custom agents](https://docs.github.com/en/copilot/reference/custom-agents-configuration),
  [instructions](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions),
  [secrets and variables](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/configure-secrets-and-variables)).
- **Copilot code review** reads repository instructions and `REVIEW.md` from
  the PR branch. It can run automatically through the `copilot_code_review`
  ruleset rule. Its review effort and instruction settings have a REST API.
  Copilot approvals (new in October 2026) can count toward required reviews,
  but the person who asked Copilot for a pull request can't approve it
  ([code review](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/use-code-review),
  [risks and mitigations](https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/risks-and-mitigations)).
- **Automations** run the agent on schedules, on about 30 repository events,
  or through the API. They're managed in the Agents tab, the Copilot app,
  VS Code, or the REST API (preview), and aren't stored in Git. They're
  available for private and internal repositories only
  ([about Automations](https://docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/about-automations)).
- **GitHub Agentic Workflows** (`gh aw`, generally available since October 2026;
  v1.4.8 used here) are Markdown workflows compiled to Actions lock files. The
  agent runs read-only in a firewalled sandbox, and every write goes through
  *safe outputs* that a separate job applies after a threat-detection pass.
  They support role and bot allowlists, pre-activation steps, label filters,
  imported `.github/agents/*.agent.md` files, and the Copilot engine billed to
  a user's token (`COPILOT_GITHUB_TOKEN`) or to an organization
  (`copilot-requests: write`, organization-owned repositories only). Assigning
  Copilot (`assign-to-agent`) needs a personal access token; pushes and
  reviews made with `GITHUB_TOKEN` don't trigger other workflows
  ([about agentic workflows](https://docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/about-github-agentic-workflows),
  [gh-aw docs](https://github.github.com/gh-aw/)).
- **Mobile and the Copilot app.** You can start sessions (picking the
  environment, branch, custom agent, and model), view native logs, steer,
  stop, use "Fix with Copilot", and get notifications. The CLI's `/remote on`
  exposes a local session to the web and Mobile
  ([mobile](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-on-mobile),
  [CLI remote](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/steer-remotely)).

## Opinions: best practices

1. **The issue is the input, the spec is the contract, the pull request is the
   conversation.** Every artifact has one home. Intent lives in `spec.md` and
   decisions in `## Clarifications`, not in chat history that a phone can't
   reach.
2. **Keep gate state in Git, not in an agent's memory.** A ledger
   (`gates.md`) that is committed with the work makes any session on any
   device resumable, and lets CI verify the process deterministically.
3. **Design human gates as asynchronous first.** Cloud sessions can't wait for
   answers, so the agent posts its questions and stops, and the human replies
   whenever they're free. When a human *is* present (IDE, CLI, app), the same
   command asks live, one question at a time.
4. **Repeat loops until they're clean, not a fixed number of times.** Clarify
   and analyze rerun a fresh pass after every set of answers and close only
   on an empty result. Low-impact deferrals and LOW or MEDIUM risk acceptance
   are explicit, recorded human decisions.
5. **Put deterministic guardrails around non-deterministic agents.** Agents
   write; scripts verify. `SDD gates` checks the ledger, the open questions,
   unchecked tasks, `[NEEDS CLARIFICATION]` markers, and the
   one-feature-per-PR rule.
6. **Separate duties.** The implementer, the spec-conformance reviewer
   (read-only, run by an agentic workflow), and Copilot code review are
   different agents with different instructions and tools. A human merges.
   Review comments are triaged by yet another agent against the spec and
   constitution. Reviewers don't fix their own findings, and nobody
   silently drops a finding: each one is applied, rejected with evidence, or
   escalated to a person.
7. **Customize Spec Kit through its extension points, not forks.** The preset
   wraps core commands, so Spec Kit upgrades keep flowing. A sync workflow
   regenerates everything and verifies that the customizations still compose.
8. **Make parallel work collision-free by construction.** Use issue numbers
   as feature numbers, one directory per feature, the flow-forward
   persistence model, a local feature pointer, and no shared agent-context
   file.
9. **Commit after every phase.** Pushed progress shows up on every device, and
   the session can be resumed if it times out.
10. **Keep always-on instructions short; put procedures in skills.** Skills
    load on demand, so the repository instructions stay small and apply to
    every agent, including code review.

## Combinations that make this work

- **The pull request as a mobile control surface.** `questions.md`, the PR
  status block, and `@copilot Q1: B, Q2: yes` replies turn GitHub Mobile into
  the cockpit for clarify and analyze loops.
- **Labels mirrored from the ledger.** `SDD gates` copies the phase and
  `sdd:needs-input` onto the PR and its issue, so the saved filter
  `label:sdd:needs-input` becomes a personal inbox.
- **Session-start context.** A Spec Kit runtime event (`session_start`)
  restores the feature pointer and tells every new session which feature
  it's on and whether a human is needed.
- **Automation as code.** The intake, review, triage, and dashboard agents
  are GitHub Agentic Workflows: versioned Markdown, reviewed in pull requests,
  compiled to pinned lock files that CI checks, and carried by the template.
  They replaced Copilot Automations, which live outside Git, run only in
  private and internal repositories, and needed a manual step to allow custom
  agents. Deterministic steps do what doesn't need AI (the author gate, the
  triage pre-check, the lock label, rerunning checks), so the agent only runs
  when there's work.
- **Live interviews from a phone.** The Copilot CLI with `/remote on` (on a
  laptop or in a Codespace) runs the clarify loop live while you answer on
  GitHub Mobile.
- **Upgrade bot.** **Spec Kit sync** works like Dependabot for Spec Kit: it
  regenerates the skills, checks the composition, and opens a PR.

## Other tools worth adding

| Tool | Why | When |
| --- | --- | --- |
| GitHub Projects | A board grouped by the `sdd:*` phase labels, for a portfolio view on any device | More than a handful of features in flight |
| Codespaces | A cloud dev environment for live CLI sessions with `/remote on` | You want live interviews without keeping a laptop awake |
| Copilot Memory and Spaces | Repository facts and product context for every session | Domain knowledge that doesn't belong in the constitution |
| Playwright MCP (on by default in the cloud agent) | Lets the agent verify UI acceptance scenarios | Web UI features |
| Rulesets, merge queue, Copilot approvals | Enforce the checks, serialize merges of parallel features, and require an independent agent's approval | GitHub Pro or Team, or a public repository |
| Code scanning, secret scanning, Dependabot alerts | Security signals that an agentic workflow can turn into fixes | Public repositories, or GitHub Advanced Security |
| Spec Kit community extensions (for example, Quality Gates or Architecture Guard) | Extra policy and drift checks | Review their source first; catalog listing isn't an endorsement |

## Constraints found in this repository

- **Rulesets and branch protection** aren't available for this private
  repository on its current plan, so merge enforcement is documented and the
  ruleset is ready to apply ([setup](setup.md)).
- **Workflow runs on Copilot's pull requests** need approval by default. This
  can only be changed in the web UI.
- **Copilot code review's events don't run workflows.** Runs that its
  `pull_request_review` and `pull_request_review_comment` events trigger end
  as *action_required* with no jobs, even with *Require approval for workflow
  runs* turned off, and the approval API refuses them (it covers only fork
  pull requests). Verified on a test pull request on 2026-12-05. The
  deterministic *SDD triage sweep* dispatches review triage for those reviews
  instead, on behalf of the person who requested the review.
- **Copilot Automations couldn't be bound to a custom agent through the
  public API**, and their definitions lived outside Git. This was one reason
  to move to agentic workflows, which name the custom agent in the workflow
  file.
- **Agentic workflows act with `GITHUB_TOKEN`** for safe outputs, which
  doesn't start other workflows. Review triage therefore dispatches
  `SDD gates` and `CI` itself (`workflow_dispatch` is exempt), and the
  spec-conformance review dispatches triage. Assigning Copilot needs the
  `GH_AW_AGENT_TOKEN` personal access token.
- **gh-aw strips HTML comments from everything an agent publishes** (outside
  code), so agent-written markers such as `<!-- sdd-review-triage -->` never
  reach GitHub. gh-aw adds its own footer instead
  (`<!-- gh-aw-agentic-workflow: ..., workflow_id: <id>, ... -->`), which
  agents can't forge. The triage pre-check, the triage sweep, `SDD gates`,
  the triage round limit, and the spec review's "already reviewed" check
  recognize agent output by that footer.
- **Integrity filtering in public repositories hides first-party bots and
  diffs.** gh-aw's automatic `min-integrity: approved` filters content by
  author association, and GitHub reports Copilot code review, Copilot cloud
  agent, and `github-actions[bot]` as `NONE`. Pull request diffs and file
  contents have baseline `none` integrity. Observed on 2026-12-07, the first
  spec review after the repository became public: it couldn't read Copilot's
  review or the changed files and reported itself incomplete. The workflows
  now trust those bots explicitly (`trusted-users`) and read diffs with git
  from their checkout. Inline review comments come back without an author
  (`#unknown`), so trusting the bots doesn't reveal them; the triage reads
  its threads from a file a pre-agent step writes with the GraphQL API
  (observed on 2026-12-07, pull request #29).
- **The pinned actionlint (v1.7.12) doesn't know some Actions syntax that
  gh-aw emits** (`queue:` in concurrency, `cache-mode`, `job.workflow_sha`).
  CI lints hand-written workflows with actionlint and validates the compiled
  lock files with `gh aw compile --validate`.
