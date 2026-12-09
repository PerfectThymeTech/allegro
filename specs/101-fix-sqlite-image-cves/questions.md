---
feature: 101-fix-sqlite-image-cves
gate: analyze
round: 1
status: answered
---

# Open questions: analyze round 1

Answered by @marvinbuss on 2026-12-09: `Q1: A, Q2: A, accept Q3: the paths come from the issue's acceptance criteria`.

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: accept: paths come from the issue`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in ten words or fewer. Write `accept Qn: <reason>` to accept a
LOW or MEDIUM analyze finding as a known risk.

Analysis pass 1 summary: 6 requirements and 4 success criteria, all covered by at least one task;
0 CRITICAL, 0 HIGH, 2 MEDIUM, 1 LOW; no constitution conflicts.

## Q1: Post-merge success criterion

**Question:** How should we resolve SC-002 requiring the CI job to pass "on `main` after merge", which no task can verify before this pull request merges? (A1, MEDIUM)

Why it matters: converge needs every success criterion verified in the branch, so an unverifiable criterion would block the pull request from being marked ready.

**Recommended:** Option A: the pull request's own CI run exercises the same job on the merged result, so it is the verifiable evidence; the post-merge check on `main` becomes a maintainer note, not a criterion.

| Option | Description |
| --- | --- |
| A | Reword SC-002 in `spec.md` to "passes on this pull request"; add an assumption that the maintainer confirms the next `main` run after merging |
| B | Keep SC-002 as is and add a post-merge verification task (it stays unchecked until after merge, so converge can't finish) |
| C | Accept as a known risk |
| Short | Your own resolution (10 words or fewer) |

## Q2: Local image verification before pushing

**Question:** Which local image check must T005 require before the agent relies on CI? (A2, MEDIUM)

Why it matters: T005 currently allows "the full audit, or a spot check where the full audit can't run", which leaves open whether the management `build` target (it runs a full Reflex frontend build) must be scanned locally.

**Recommended:** Option A: building each of the three images with `docker build` and scanning it with the CI scanner and threshold covers SC-001 directly, without needing the Python and frontend audits that CI already runs.

| Option | Description |
| --- | --- |
| A | In `tasks.md` T005, require a local Trivy 0.76.2 scan (HIGH, CRITICAL) of all three images: backend, management, and the management `build` target; the full `audit_dependencies.py --images` run stays in CI |
| B | Require the full `audit_dependencies.py --images` locally (also reruns the Python and frontend audits; slower and needs every package registry) |
| C | Scan only the backend image locally and rely on CI for both management images |
| Short | Your own resolution (10 words or fewer) |

## Q3: File paths in the specification

**Question:** Should the repository file paths in FR-002 and FR-006 (the exception list and the two docs) move from `spec.md` to `plan.md`? (A3, LOW)

Why it matters: the spec is meant to say what and why, not where; the paths are harmless here because they come from the issue's own acceptance criteria.

**Recommended:** Option B: this is an infrastructure bug whose requirements are about those exact files, and keeping them makes the spec match the issue one-to-one.

| Option | Description |
| --- | --- |
| A | Reword FR-002 and FR-006 generically ("the approved exception list", "the maintained container and security documentation") and keep the paths only in `plan.md` |
| B | Accept as a known risk: the paths come from the issue's acceptance criteria |
| Short | Your own resolution (10 words or fewer) |
