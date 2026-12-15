---
feature: 102-fix-release-image-tags
gate: analyze
round: 1
status: open
---

# Open questions: analysis pass 1

Answer on PR #196 in one comment, for example `@copilot Q1: A, Q2: A, Q3: A`,
or in a live session. `yes` accepts the recommendation for that question.
These HIGH findings need a resolution, not risk acceptance. Answers do not
approve implementation. Both clarification rounds remain in the
[spec](spec.md#clarifications).

## Q1: Commit tag lookup

**Question:** Should `main` also require proof that a commit tag is absent before publishing, even if an inaccessible new package then needs separate setup? (I1, HIGH)

Why it matters: FR-005 preserves today's `main` path. But `tag_free` in
`code/tools/scripts/verify_published_images.py:61–68` accepts HTTP 401 and
every 404. A denied or inconclusive read is not proof of absence. Even
serialized jobs could write an existing tag if the subsequent push succeeds
(SC-002). The [plan](plan.md#project-structure) tightens only releases.

**Recommended:** Option A: fail closed on both paths. An access problem must not authorize an immutable write.

| Option | Description |
| --- | --- |
| A | Clarify FR-005 and SC-004, require conclusive tag absence for `main`, test denials and ambiguous 404s for both images, and document separate maintainer setup if a new package cannot be read. |
| B | Keep automated first publication but add a distinct, tested check proving the package does not yet exist. Deny publication if neither package nor tag absence can be proven. |
| Short | Your own resolution (10 words or fewer). |

## Q2: Secret severity and scanner parity

**Question:** Should both `main` and release scans block every secret, including one below HIGH severity? (I2, HIGH)

Why it matters: FR-011 requires every secret to block a release and the
same policy as `main`. The current combined scan in `.github/workflows/images.yml:69–76`
uses `--severity HIGH,CRITICAL`. [Trivy 0.76.2](https://github.com/aquasecurity/trivy/blob/v0.76.2/pkg/result/filter.go)
applies that filter to secrets too. Copying those flags into T007 would not
enforce the [release contract](contracts/publication.md).

**Recommended:** Option A: use one policy for both paths, with no severity cutoff on secrets and the existing HIGH/CRITICAL cutoff on vulnerabilities.

| Option | Description |
| --- | --- |
| A | Clarify FR-005 and SC-004. Update the plan and T004/T007/T010/T012 to enforce the separate thresholds on both paths, including lower-severity synthetic secret tests and redacted reporting. |
| B | Keep `main` unchanged. Amend FR-011 to require the same scanner but a stricter secret policy for releases, and test that distinction. |
| Short | Your own resolution (10 words or fewer). |

## Q3: Existing workflow assertions

**Question:** May SC-004 allow changes to tests that assume a single guarded publisher and package-write access on every job? (I3, HIGH)

Why it matters: SC-004 exempts only old tag-selection and grouping assertions.
`code/tools/tests/test_verify_published_images.py:94–97,117–121` also assumes
every job writes packages and only one has a condition. T003 and T012 instead
require a read-only classifier and two guarded publishing paths (FR-010).

**Recommended:** Option A: preserve the security guarantees by testing each job's role rather than the old job count.

| Option | Description |
| --- | --- |
| A | Extend SC-004 narrowly to permit job-layout assertions to change. Require repository ID, paths, no deletion and exact permissions per role, without weakening unrelated checks. |
| B | Keep those tests unchanged. Revise the design and tasks to retain one guarded job with internal routing and one release coordinator, and test that only one leg handles the pair. |
| Short | Your own resolution (10 words or fewer). |
