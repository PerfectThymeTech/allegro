---
applyTo: ".github/workflows/**,.github/actions/**"
---

# GitHub Actions workflows

- Pin every `uses:` reference to a full 40-character commit SHA, followed by
  the release tag as a comment:
  `uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`.
  Never use a tag (`@v7`) or a branch (`@main`).
- Resolve the SHA from the real release tag. Don't copy it from memory:
  `gh api repos/<owner>/<repo>/commits/<tag> --jq .sha`.
- Local actions (`./...`) are fine. Container images must use a digest:
  `docker://image@sha256:<digest>`.
- Dependabot (`.github/dependabot.yml`) updates the SHA and the version
  comment together. Keep the comment in `# vX.Y.Z` form so it can.
- The `Harness checks` job runs `tooling/ci/check_action_pins.py` and fails
  on any unpinned reference.
- Give each job the least `permissions` it needs and a `timeout-minutes`.
- Agentic workflows are `.github/workflows/<name>.md` files compiled by gh-aw
  into `<name>.lock.yml`. Edit the `.md`, run `gh aw compile`, and commit both;
  never edit a `.lock.yml` by hand. The compiler pins its own actions; pin any
  `uses:` you add in the frontmatter like above. `Harness checks` fails on a
  stale lock file. Agents get read-only permissions; every write goes through
  `safe-outputs`. Keep the `vars.AGENTIC_WORKFLOWS == 'on'` condition and the
  `Check required secrets` pre-activation step in every agentic workflow.
- The job in `copilot-setup-steps.yml` must stay named `copilot-setup-steps`.
