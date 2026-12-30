---
feature: 102-release-version-tag
gate: clarify
round: 1
status: open
presentation_id: P102C1
---

# Open questions: clarify round 1

Presentation ID: **P102C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P102C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

This follows from the issue, so it isn't a question: runs for different commits
never wait for each other. If someone moves a version tag to another commit while
its first release still runs, both could therefore write it. The guide will say
not to move a release tag.

## Ready

## Q1: Release that is complete already

**Question:** What should a release do when both images already have the version with the right digest?

Why it matters: The issue says that an existing version tag fails the run. It also says that running a release again leaves a tag with the same digest as it is. Both rules apply here.

**Recommended:** Option A. A release can then be run again at any time, and the tag is still never overwritten.

| Option | Description |
| --- | --- |
| A | The run succeeds without writing a tag. It still checks the pull and reports the digests. Only a version tag with another digest fails. |
| B | The run fails and says that the version is published already. Running a release again works only while one of the images misses the version. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-003 and FR-004 in the [spec](spec.md).

## Q2: Scan before the version is added

**Question:** Should a release scan the published image again before it adds the version?

Why it matters: Nothing is built, so the scan of today has no new image to check. The run for `main` scanned this image, but new vulnerabilities may have become known since then.

**Recommended:** Option A. The scan keeps protecting each release, as today. In the closed first attempt you chose this too.

| Option | Description |
| --- | --- |
| A | Yes, the same scan with the same rules, on exactly the published image. A new finding stops the release until a fixed commit is published. |
| B | No, the scan by the run for main is enough. The release is faster, but it can give a version to an image with a vulnerability that is known by now. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-007 in the [spec](spec.md).

## Q3: Only one image is ready

**Question:** If only one of the two images can get the version, should that one still get it?

Why it matters: `main` may have published only one image, or one may have the version with another digest. Published tags stay, so a version that only one image has can remain for good.

**Recommended:** Option A. It costs one more look at the registry and avoids most half releases. A failure while writing can still leave one, and running the release again completes it.

| Option | Description |
| --- | --- |
| A | No. The release looks at both images first and writes nothing if one is missing or has the version with another digest. The scan still counts for each image alone. |
| B | Yes. Each image is handled alone, as today. The run fails for the other one. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002 and FR-003 in the [spec](spec.md).

## Blocked

None.

## Settled

None.
