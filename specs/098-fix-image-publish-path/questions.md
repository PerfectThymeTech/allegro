---
feature: 098-fix-image-publish-path
gate: analyze
round: 5
status: answered
---

# Open questions: analyze round 5

Reply on the pull request with one comment starting with `@copilot`, for example
`@copilot Q1: A, Q2: A, Q3: A, Q4: A`.

## Q1: Concurrent publishing and immutable tags

**Question:** How should FR-002's unconditional no-overwrite guarantee account for overlapping publishing runs? (I1, HIGH)

Why it matters: The unchanged workflow checks tags before pushing, but concurrency is per ref; overlapping
`main` and release runs can both pass the check for the same SHA. This limitation is out of scope and tracked in #102.

**Recommended:** Option A: State in the spec and plan that the current guarantee depends on no overlapping
publishers for the same tag, document the operational prerequisite, and retain #102 as the follow-up.

| Option | Description |
| --- | --- |
| A | Qualify the current guarantee with the no-overlap prerequisite and document the limitation. |
| B | Propose another resolution consistent with the decision not to change workflow steps in this PR. |

## Q2: Copy failure after a partial write

**Question:** How should FR-010 describe an inconclusive lookup or conflict after the first image has been copied? (I2, HIGH)

Why it matters: Both images are preflighted before any write, but a later recheck can fail after one image was
created; an unconditional promise to stop without writes conflicts with safe partial-copy recovery.

**Recommended:** Option A: Require no writes for preflight conflicts or inconclusive lookups, and require an
immediate stop without further writes and a safe retry for failures after copying begins.

| Option | Description |
| --- | --- |
| A | Distinguish the preflight no-write guarantee from stopping and resuming after a partial copy in the spec and plan. |
| B | Propose another resolution. |

## Q3: Validation order after review revision

**Question:** How should the task dependencies reflect validation after T013 and T014? (I3, MEDIUM)

Why it matters: The dependency section calls T010 and T011 last, but the review-revision tasks follow them.
Checks need to cover the final revision; CI runs the full suites while this session uses only targeted tests.

**Recommended:** Option A: Update the dependency and validation wording so T010 and T011 also follow T013 and
T014, without requiring full-suite runs in this session.

| Option | Description |
| --- | --- |
| A | Align the validation order with the review revision and retain the existing CI checks. |
| B | Propose another resolution. |
| C | Accept as a known risk with a reason. |

## Q4: Release tag format

**Question:** How should the published-image contract describe accepted release tags? (I4, MEDIUM)

Why it matters: `data-model.md` specifies `v<major>.<minor>.<patch>`, but the contract says `v<semver>`,
which can include prerelease or build metadata that the existing verifier does not accept.

**Recommended:** Option A: Use `v<major>.<minor>.<patch>` in the contract to match the model and verifier.

| Option | Description |
| --- | --- |
| A | Align the contract with the existing numeric release-tag format. |
| B | Propose another resolution. |
| C | Accept as a known risk with a reason. |
