---
feature: 101-fix-sqlite-image-cves
gate: analyze
round: 3
status: answered
---

# Open questions: analyze round 3

## Q1: SQLite package pinning (C1, CRITICAL)

**Question:** How should the SQLite package selection be made consistent with
Constitution XV while preserving the availability concerns in the maintainer's
decision?

The revised plan retains `sqlite-libs>=3.54.1-r0` (plan.md and T002/T003).
Alpine can select a newer release without a reviewed PR, whereas Constitution
XV requires dependencies pinned to released versions and updated through
reviewed PRs. The maintainer rejected an exact `apk` pin for this PR because
Alpine indexes retain only the latest package; #107 tracks a repository-wide
policy. A CRITICAL constitution conflict cannot be accepted as a risk in this
analyze loop, so renewed approval must wait for a clean pass.

**Recommended:** Option A: establish the policy in the dedicated #107 work,
then resume this PR with a selection compatible with the resulting constitution.

| Option | Description |
| --- | --- |
| A | Resolve the policy in the dedicated #107 work, then resume this PR |
| B | Propose an immutable, versioned package source and revise the plan through the gates |
| Short | Provide another constitution-compliant resolution |

Reply on the pull request with `@copilot Q1: A` or your chosen resolution.
After a clean analyze pass, the revised plan and tasks will need renewed
approval. The maintainer accepted the removal-guidance fix separately in its
review thread; that decision does not resolve this pinning question.

**Answer:** @marvinbuss: Constitution 2.5.0 (#109) permits the
`sqlite-libs>=3.54.1-r0` floor under Principle XV. Merge `main`, retain the
floor, and re-run analyze against the amended constitution.
