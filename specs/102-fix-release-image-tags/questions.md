---
feature: 102-fix-release-image-tags
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: Release of a commit that main never published

**Question:** When a release tag `vX.Y.Z` is pushed on a commit for which `sha-<commit>` does not exist yet, what should **Publish Images** do? (FR-003, User Story 2)

Why it matters: It decides whether a release can ever publish a build that `main` did not publish first, and whether a later `main` run for that commit fails.

**Recommended:** Option A: every release then points at an image that `main` already built, scanned and published, there is exactly one build per commit, and the version tag always shares the digest of `sha-<commit>`. With Q3 option A, a release pushed while the `main` run is still running waits for it, so this failure only happens when `main` never published the commit (or its run failed); the fix is to let `main` publish, then rerun the release run.

| Option | Description |
| --- | --- |
| A | Fail before any push with a clear reason in the job summary (the commit has no `sha-<commit>` image yet); the maintainer reruns the release run after `main` publishes the commit. |
| B | Build, scan and publish both `sha-<commit>` and `vX.Y.Z`. A later `main` run for the same commit then fails before pushing, because `sha-<commit>` exists (today's rule for `main` runs). |
| C | Like B, but a later `main` run for the same commit succeeds without pushing when `sha-<commit>` already exists (this relaxes FR-002 of feature 098 for `main` runs). |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

**Answer:** A, by @marvinbuss in PR #196 comment 7733573768: if the commit image is missing after serialization, fail before any push with a clear summary; let `main` publish the commit first, then rerun the release; do not rebuild on the release path.

## Q2: Rescan before adding a version tag

**Question:** Before a release adds `vX.Y.Z` to an image that `sha-<commit>` already names, should the run scan that published image again for secrets and HIGH or CRITICAL vulnerabilities and fail before adding the tag when it finds any? (FR-001, Edge Cases)

Why it matters: The commit image may have been published days or weeks before the release, and vulnerabilities found since then would otherwise ship under the release tag without a check.

**Recommended:** Option A: Constitution Principle XV allows minimum-version package floors only while "every publication scans the built image and fails on any HIGH or CRITICAL finding", and adding a version tag is a publication. Scanning the exact published digest keeps that rule without rebuilding.

| Option | Description |
| --- | --- |
| A | Yes: scan the exact published image (by its digest) with the same pinned scanner and policy as a `main` run, and fail before adding the version tag on any finding. |
| B | No: the image passed the scan when `sha-<commit>` was published; add the version tag without scanning again. |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

**Answer:** A, by @marvinbuss in PR #196 comment 7733573768: rescan the exact published image by digest with the same pinned scanner and policy as `main`; block the release tag on secrets or HIGH/CRITICAL findings; the release and commit tags must identify the same digest.

## Q3: How overlapping runs are coordinated

**Question:** How should **Publish Images** keep two runs from writing the same tag at the same time? (FR-004, User Story 3)

Why it matters: GitHub's container registry has no write that refuses to replace an existing tag, so the only reliable protection is never running two publications that can write the same tag at once; the grouping choice also decides whether unrelated runs wait for each other.

**Recommended:** Option A: only runs for the same commit can write the same tag, so grouping by commit closes the gap without slowing down publications of different commits. GitHub keeps at most one waiting run per group, so a third run for the same commit can replace a waiting one; the runbook will say to rerun a replaced release run. A running publication is never cancelled.

| Option | Description |
| --- | --- |
| A | Group runs by commit: runs for the same commit (from `main`, a release tag or a manual start) run one at a time; runs for different commits run in parallel. |
| B | Group all **Publish Images** runs together: every run waits for the one before it. Simpler, but a burst of `main` pushes can replace waiting runs, so some commits are never published (as can already happen on `main` today). |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

**Answer:** A, by @marvinbuss in PR #196 comment 7733573768: serialize `main`, release and manual publications by commit; different commits may publish in parallel; do not cancel a running publication; document how to rerun a waiting release displaced by another pending run.
