# Contributing

Thanks for your interest. Allegro is built with the
[agentic-engineering](https://github.com/PerfectThymeTech/agentic-engineering)
harness: GitHub Copilot agents specify, build, and review features through
[Spec-Driven Development](docs/process.md), and people make the key decisions
along the way. Agents read issues and comments as their instructions, so how
you contribute depends on whether you're a maintainer.

## Ideas, feature requests, and bugs

- **Share ideas and questions in Discussions.** Use the
  [Ideas](https://github.com/PerfectThymeTech/allegro/discussions/categories/ideas)
  category for proposals and
  [Q&A](https://github.com/PerfectThymeTech/allegro/discussions/categories/q-a)
  for questions. Describe the problem and why it matters; you don't need to
  propose a solution. **Agents never read or act on Discussions.**
- **Maintainers re-file accepted ideas as issues.** When a maintainer wants to
  pursue an idea, they open an issue with one of the forms (*Feature request
  (SDD)*, *Idea assessment*, or *Bug report*) in their own words and link your
  discussion. The agents work on that issue; you can follow along and comment
  in the discussion.
- **Issues work too, but agents act only on maintainers' requests.** You can
  open an issue with one of the forms. The intake workflows start an agent
  only when someone with write access adds `sdd:ready` or `assess:ready`, and
  only on issues that a maintainer wrote and where every comment comes from a
  maintainer. When a maintainer wants to pursue your issue, they re-file it in
  their own words and link it.
- Accepted issues are locked to collaborators while agents work on them.
  Comment on the original issue or discussion instead.

## Pull requests

- **Pull requests from forks never run the agents.** Workflows triggered by a
  fork's pull request get no secrets, and the review workflows check every
  pull request before any agent starts, also when a maintainer runs them by
  hand, and skip it if it comes from a fork. So no agent reviews, triages, or
  changes a fork's pull request. Maintainers review them by hand.
- A maintainer approves the workflow runs of every outside contributor's pull
  request, so checks may wait until someone looks at it.
- Keep the change small and focused, and follow the
  [pull request template](.github/pull_request_template.md). Behavior changes
  need a spec: open an issue first so a maintainer can run it through the
  process. Documentation fixes and harness changes (agents, workflows, and
  tooling) that don't change what the repository builds use the `sdd:exempt`
  label.
- Use [Conventional Commits](https://www.conventionalcommits.org/) and end the
  message with `Refs #<issue>` when there is one.
- Harness changes add a line under **Unreleased** in
  [CHANGELOG.md](CHANGELOG.md) ([versioning policy](docs/versioning.md)).
- Pin every GitHub Action to a full commit SHA with a `# vX.Y.Z` comment
  (`.github/instructions/workflows.instructions.md`). CI rejects tags and
  branches.
- Change Spec Kit files in `tooling/speckit/`, not the generated copies in
  `.specify/` and `.github/skills/speckit-*`. Agentic workflows change in
  `.github/workflows/<name>.md`; run `gh aw compile` and commit the
  `.lock.yml`.

## Running the checks locally

Harness checks:

```bash
python3 -m unittest discover -s tooling/tests
python3 tooling/ci/check_action_pins.py
gh aw compile --validate --no-check-update   # gh-aw version: GH_AW_VERSION in .github/workflows/ci.yml
```

On Windows, put Git Bash first on `PATH` and set `PYTHONUTF8=1`; four harness
tests also need Developer Mode to create symlinks. CI on Linux decides.

Application checks (the `Project checks` job runs the full set; see
[development setup](docs/development-setup.md)):

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

`ci.py test` runs both applications; `--only backend` or `--only management` runs one.
`--only management-core` and `--only management-browser` run the console tests without
the browser tests and the browser tests alone.

## Security

Report vulnerabilities privately, as described in [SECURITY.md](SECURITY.md),
not in issues or pull requests.

## License

By contributing, you agree that your contributions are licensed under the
[MIT License](LICENSE).
