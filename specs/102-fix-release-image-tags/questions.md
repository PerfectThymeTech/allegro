---
feature: 102-fix-release-image-tags
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Round 1 (Q1: A, Q2: A, Q3: A) is recorded in the spec's `## Clarifications`
section. Both questions below follow from those answers.

## Q1: One image fails its release checks

**Question:** When a release run finds that one image is ready for `vX.Y.Z` but the other is not (its `sha-<commit>` image is missing, its version tag already exists, or its rescan finds a secret or a HIGH or CRITICAL vulnerability), should the ready image still get the version tag? (FR-007, FR-003, FR-011)

Why it matters: With the round 1 rescan, a new vulnerability in only one image is a likely case. If each image decides alone, that release version exists for one image only, and it can never be completed for that commit, because the blocked image can't change.

**Recommended:** Option A: a release names one version of the whole application, and environments pin both images together, so a half-published version is a trap. Checking both images before either is tagged keeps releases all-or-nothing up to the push. Only a registry error between the two pushes can still leave one image tagged; the runbook then says to rerun the failed job.

| Option | Description |
| --- | --- |
| A | All-or-nothing: neither image gets `vX.Y.Z` unless both have their `sha-<commit>` image, both version tags are free, and both rescans are clean. Otherwise the release fails before any push and its summary names the blocking image. |
| B | Each image decides alone (today's per-image jobs): the ready image gets `vX.Y.Z` and the other job fails. A release can stay published for one image only. |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

**Answer:** A, by @marvinbuss in PR #196 comment 7737158882: preflight the runtime and management pair before pushing either release tag; both commit images must exist, both version tags must be free and both rescans must be clean, otherwise fail before any push and identify the blocking image; distinguish this from a registry failure between pushes and document recovery without overwriting existing tags.

## Q2: A release Git tag moved to another commit

**Question:** If a release Git tag `vX.Y.Z` is deleted and pushed again on a different commit while the first run for that tag is still in progress, should the second run wait for the first one, so that the two can't both write `vX.Y.Z`? (FR-004)

Why it matters: Round 1 serializes runs by commit, so two runs for the same version tag on different commits run in parallel. Both can find `vX.Y.Z` free before either pushes it, and then both write it with different digests. The free-tag check only catches the second run when the first one has already pushed.

**Recommended:** Option A: this issue removes the runbook rule that operators prevent overlapping publishers by hand (FR-009). Option B would bring a narrower version of that rule back. Runs for different commits still don't wait for each other unless they publish the same version tag.

| Option | Description |
| --- | --- |
| A | Yes: release runs for the same version tag also run one at a time, even on different commits. The later run waits, then fails before any push if the earlier one published `vX.Y.Z`. `main` runs and other releases are not affected. |
| B | No: document a limitation instead. The runbook says never to move or push a release Git tag again while a run for it is in progress. |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

**Answer:** A, by @marvinbuss in PR #196 comment 7737158882: serialize release runs for the same version tag even on different commits, in addition to the per-commit rule; if an earlier run published the version, the later one fails before pushing; keep unrelated commits and versions parallel, without cancelling running publications.
