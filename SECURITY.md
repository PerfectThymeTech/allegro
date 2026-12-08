# Security policy

## Reporting a vulnerability

Please report security issues privately, not in a public issue, pull request,
or discussion.

Use GitHub's private vulnerability reporting: open the repository's
**Security** tab and select **Report a vulnerability**
([direct link](../../security/advisories/new)). Only the maintainers can see
the report. We'll reply in the advisory, agree on a fix and a disclosure date
with you, and credit you in the published advisory unless you prefer
otherwise.

Include what you found, how to reproduce it, and what an attacker could do
with it. If you found a leaked credential, say where it is, but don't use it.

## Scope

Allegro is a call-center solution and is built by agents through the
[agentic-engineering](https://github.com/PerfectThymeTech/agentic-engineering)
harness. Its security design is described in [docs/security.md](docs/security.md).
Reports are especially welcome for:

- the conversation runtime, the management application, their contracts, and
  the Terraform infrastructure under `code/`;

- ways to make an agent act on text from someone who isn't a maintainer, for
  example bypassing the intake author gate (`tooling/ci/author_gate.py`), the
  review triage guards, or gh-aw's safe outputs;
- workflows that expose secrets or a write-capable token to untrusted code,
  such as pull requests from forks;
- action references that aren't pinned to a full commit SHA, and other supply
  chain issues in `.github/workflows/` or `tooling/`.

Vulnerabilities in GitHub itself, Copilot, Spec Kit, or gh-aw belong to those
projects: report them through
[GitHub's bug bounty](https://bounty.github.com/) or the project's own
security policy.

## Supported versions

Only the latest commit on the default branch and the latest published
images are supported. Harness fixes from the agentic-engineering template are
taken through a template upgrade ([versioning](docs/versioning.md)).
