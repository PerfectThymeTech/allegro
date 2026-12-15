# Feature Specification: Environment check passes when the image repository or serving revision is wrong

**Feature Branch**: `copilot/fix-environment-check-issue`

**Created**: 2026-12-15

**Issue**: #104

**Status**: Draft

**Restores**: FR-028 and FR-037 of `specs/004-int-environment-setup` (the environment check confirms that each hosted application runs the configured image version, and fails naming the application and version when it does not).

**Input**: User description: "Issue #104: [Bug]: Environment check passes when the image repository or serving revision is wrong"

## Clarifications

### Session 2026-12-15

- Q: Should `images-running` also fail when a revision that serves traffic runs the expected image but is not active and healthy? → A: Yes (A). Every revision that serves traffic must be active, healthy, and run the expected full image reference; the detail states the reason for each failure. Checking only the newest revision is insufficient (FR-003, FR-004).
- Q: When the configuration already names the expected reference but an older revision still serves, should `images-running` wait for traffic to move before failing? → A: Yes, within the existing five-minute rollout window only (B). The check waits only while the configured reference is correct and a serving revision does not run it; a wrong configured reference fails immediately (FR-009).
- Q: Should this change remove the manual post-deployment revision check from the image-publishing runbook, and if so, where should operators take the serving references they record? → A: Remove the redundant manual portal check (A); keep recording each served reference, taken from the `images-running` pass detail (FR-006, FR-008).
- Q: When `images-running` waits for traffic to move to the expected reference, should it share the five-minute window that `revisions-healthy` already started, or get a five-minute window of its own? → A: Shared (A). A single five-minute rollout window starts when `revisions-healthy` begins (after `apply` in the deployment pipeline); `images-running` gets only the remaining time, and if the deadline has already passed it reads once and decides. A wrong configured reference fails immediately. The window is not a limit on CI or Terraform duration (FR-009, SC-004).
- Q: Must historical revisions be observed live before merge if neither app returned any? → A: [No](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7751181793). Accept the two serving observations (integer `100` each). Historical weights remain unverified. Keep automated coverage and defer only the live historical observation to the deployment maintainer (FR-007, FR-008).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A wrong image repository fails the check (Priority: P1)

A maintainer deploys an environment and the deployment pipeline runs the
environment check. Today the `images-running` step compares only the tag or
digest at the end of each application's image, so an application that runs
the expected tag from a different repository (for example the old
`ghcr.io/marvinbuss/caller-ai/<image>` instead of
`ghcr.io/perfectthymetech/allegro/<image>`) passes. After the fix, the step
compares the full image reference (registry, repository, and tag or digest)
with the reference that the environment file configures for that application,
and fails, naming the application, the expected reference, and the actual
reference.

**Why this priority**: A wrong repository means the environment can run an
image that was never published, scanned, or approved for it, while the
deployment reports success (FR-029 of `specs/004-int-environment-setup`).

**Independent Test**: Give one application the expected tag under another
repository; the step fails and names that application with both references.
Give it the configured reference; the step passes.

**Acceptance Scenarios**:

1. **Given** an application whose image uses the configured tag under a
   different repository, **When** the environment check runs, **Then**
   `images-running` fails and its detail names the application, the expected
   full reference, and the actual full reference.
2. **Given** an application whose image uses the configured tag under a
   different registry host, **When** the environment check runs, **Then**
   `images-running` fails in the same way.
3. **Given** both applications run exactly the configured references,
   **When** the environment check runs, **Then** `images-running` passes.
4. **Given** an environment file that pins an application by digest instead
   of a tag, **When** that application runs the configured repository with
   that digest, **Then** `images-running` passes; **When** it runs the same
   digest from another repository, **Then** `images-running` fails.

---

### User Story 2 - A stale serving revision fails the check (Priority: P1)

A maintainer changes an application's image and deploys. The application's
configuration now names the new image, but the new revision never becomes
active (for example, the image can't be pulled), so an older revision with
the previous image keeps serving traffic. Today `images-running` reads only
the application's configuration and passes. After the fix, the step checks
every revision that serves traffic, and fails when any of them isn't active
and healthy or doesn't run the configured reference.

**Why this priority**: The check exists to prove that the environment runs
what the environment file says (FR-037 of
`specs/004-int-environment-setup`); a configuration that is never served
proves nothing.

**Independent Test**: Configure an application with the expected image while
an older revision with another image keeps serving its traffic for the whole
rollout window; the step fails and names the application, the expected
reference, and the reference that is served. When the serving revision runs
the expected reference, or traffic moves to it within the window, the step
passes.

**Acceptance Scenarios**:

1. **Given** an application whose configuration names the expected reference
   but whose serving revision runs an older reference until the rollout
   window ends, **When** the environment check runs, **Then**
   `images-running` fails and names the application, the expected
   reference, and the served reference.
2. **Given** an application whose newest revision can't start (for example,
   the image pull fails) while an older revision still serves, **When** the
   environment check runs, **Then** `images-running` fails by the end of the
   rollout window and the detail also names the newest revision's reported
   reason, as it does today.
3. **Given** an application with no revision that serves traffic, **When**
   the environment check runs, **Then** `images-running` fails and names the
   application.
4. **Given** an application whose serving revision runs the expected
   reference and is active and healthy, **When** the environment check runs,
   **Then** `images-running` passes for that application.
5. **Given** an application whose serving revision runs the expected
   reference but is not active or not healthy (for example, an older
   revision with the same reference that serves while the newest revision is
   healthy), **When** the environment check runs, **Then** `images-running`
   fails and names the application, the serving revision, and that
   revision's reported reason.
6. **Given** an application whose configuration names the expected reference
   and whose traffic moves from the older revision to the new one within the
   rollout window, **When** the environment check runs, **Then**
   `images-running` waits for the move and passes.
7. **Given** an application whose configuration names a wrong reference,
   **When** the environment check runs, **Then** `images-running` fails at
   once, without waiting.
8. **Given** an application whose configuration names the expected reference
   while an older revision still serves, and `revisions-healthy` has already
   used the whole five-minute rollout window, **When** `images-running`
   runs, **Then** it reads the application once, doesn't wait, and fails
   naming the application, the expected reference, and the served
   reference.

---

### User Story 3 - The runbook relies on the automatic check (Priority: P2)

The image-publishing runbook currently tells operators that `images-running`
checks only the tag or digest suffix, and asks them to open each application's
revisions after a deployment and confirm by hand that the serving revision
runs the full reference from the environment file (added by PR #99 for issue
#98). Once the check enforces this, the runbook and the other documentation
describe the stronger check, the manual portal check is removed, and
operators still record each application's served reference, now copied from
the `images-running` pass detail.

**Why this priority**: The documentation must match the behavior in the same
change (constitution Principle III); the manual step is redundant once the
check is automatic, but it is not a correctness problem.

**Independent Test**: Read the runbook's *Verify the deployment* section and
the environment check documentation; they describe the full-reference and
serving-revision comparison, no longer ask for routine manual inspection, and
tell the operator to record the served references from the `images-running`
pass detail.

**Acceptance Scenarios**:

1. **Given** the fix is merged, **When** an operator follows the runbook's
   *Verify the deployment* section, **Then** it requires `images-running` to
   pass and doesn't ask the operator to open the revisions by hand to confirm
   the image reference.
2. **Given** the fix is merged, **When** a reader looks up what
   `images-running` checks, **Then** the documentation states that it
   compares the full reference of every serving revision with the
   environment file.
3. **Given** a deployment whose `images-running` passed, **When** the
   operator records the deployment, **Then** the runbook tells them to copy
   each application's served reference from the `images-running` pass
   detail, which names every serving revision and its full reference.
4. **Given** neither app returned historical revisions, **When** the next
   regular authorized deployment stabilizes, **Then** the deployment
   maintainer checks historical weights once, independently of routine
   image verification. If there is still no history, the follow-up stays
   pending. No deployment, revision or traffic change is made for this check.

---

### Edge Cases

- The environment file pins a digest (`<repository>@sha256:<64 hex>`)
  instead of a tag: the expected reference is the repository plus the digest.
- The actual reference names the configured repository and tag but adds a
  digest (`<repository>:<tag>@sha256:...`), or the expected repository is a
  prefix of the actual one (`.../runtime` vs `.../runtime-old`): neither is
  the configured reference, so the step fails.
- Registry host names are case-insensitive, but a repository path is
  compared exactly; the environment file already requires lowercase
  repository paths.
- More than one revision serves traffic (a traffic split during a rollout):
  every serving revision must be active, healthy, and run the configured
  reference.
- The newest revision is healthy but is not the revision that serves
  traffic: the step judges the serving revision, not the newest one.
- An application or its revisions can't be read: the step fails for that
  application with a fixed reason; it never passes on missing data.
- `revisions-healthy` fails or uses up the rollout window: the window still
  started when `revisions-healthy` began, so `images-running` reads once and
  decides without waiting.
- The step's detail contains only application and revision names, image
  references, fixed reason codes, and the platform's reported revision
  reasons (as today); no secret or setting value appears in the output.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: For each hosted application, `images-running` MUST derive the
  expected full image reference from the environment file the check reads:
  the application's configured repository joined with its configured tag
  (`<repository>:<tag>`) or digest (`<repository>@<digest>`).
- **FR-002**: `images-running` MUST fail for an application whose configured
  image (the application's template) is not exactly the expected full
  reference. A matching tag or digest under another registry or repository
  MUST NOT pass.
- **FR-003**: `images-running` MUST identify every revision of each
  application that currently serves traffic, and MUST fail for the
  application when there is none, or when any serving revision is not
  active, is not healthy (as `revisions-healthy` defines healthy), or does
  not run exactly the expected full reference. Checking only the newest
  revision MUST NOT be sufficient.
- **FR-004**: A failure detail MUST name the application, the expected full
  reference, and the actual full reference that was found (the configured
  one or the served one), and MUST state the reason for each failure: for a
  serving revision that is not active or not healthy, the revision and its
  reported reason. When the application's newest revision is not healthy,
  the detail MUST also name that revision's reported reason, as the current
  check does for a failed image pull.
- **FR-005**: When the application or its revisions can't be read,
  `images-running` MUST fail for that application with a fixed reason rather
  than pass or skip.
- **FR-006**: When every application's configured image is the expected
  full reference and every serving revision is active, healthy, and runs
  it, `images-running` MUST pass, and its pass detail MUST name, for each
  application, every serving revision and the full reference it runs, so
  operators can record the served references from it.
- **FR-007**: Regression tests MUST cover, with fake Azure responses: the
  expected tag under a wrong repository fails at once; the expected
  configuration while an older revision serves for the whole rollout window
  fails; the correct reference on an active, healthy serving revision
  passes; a serving revision with the expected reference that is not active
  or not healthy fails; traffic that moves to the expected reference within
  the window passes; once the window that `revisions-healthy` started has
  ended, the step reads once and decides without waiting; a digest pin
  passes when correct and fails under another repository. Tests MUST
  distinguish explicit integer zero on a historical revision from a missing,
  invalid or inconclusive weight, which fails the check. Each regression
  test for a case that passes today but must fail MUST fail against the
  current check.
- **FR-008**: The image-publishing runbook (`docs/runbooks/image-publishing.md`)
  and the other documentation that describes `images-running` MUST describe
  the full-reference and serving-revision comparison. The runbook's manual
  post-deployment portal check of the revisions MUST be removed and replaced
  by the requirement that `images-running` passes, and the runbook MUST keep
  the step that records each application's served reference, taken from the
  `images-running` pass detail. Separately, the runbook MUST record the
  one-time read-only follow-up to verify explicit integer zero on every
  independently identified historical revision. Record only weight presence
  and values by role. Investigate discrepancies, revise and retest.
- **FR-009**: When an application's configured image is the expected full
  reference but a serving revision does not run it, `images-running` MUST
  re-read the application's serving revisions until every serving revision
  runs the expected reference or the rollout window ends, and then decide.
  The environment check has a single five-minute rollout window (SC-012 of
  `specs/004-int-environment-setup`) that starts when `revisions-healthy`
  begins; `images-running` MUST wait only for the time that remains of that
  window, and when the window has already ended it MUST read each
  application once and decide without waiting. It MUST NOT wait in any
  other case: a configured image that isn't the expected full reference, no
  serving revision, or a serving revision that runs the expected reference
  but is not active or not healthy fails at once. The window bounds only these two steps'
  rollout wait; it is not a limit on the duration of the CI job or of the
  Terraform apply.

### Key Entities

- **Expected image reference**: For one application, the configured
  repository plus the configured tag or digest from the environment file.
- **Configured image**: The image that the application's current
  configuration (template) names.
- **Serving revision**: A revision of the application that currently
  receives traffic, with the image it runs, whether it is active, and its
  health.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100% of the regression cases of FR-007, the check result
  after the fix matches the expected outcome, and every regression test for
  a case that the current check wrongly passes fails against the current
  check.
- **SC-002**: A deployment of an environment whose applications run the
  configured references continues to pass the environment check, with no
  new routine manual step.
- **SC-003**: Routine post-deployment verification in the image-publishing
  runbook needs zero manual revision inspections, and every served reference
  it asks operators to record appears in the `images-running` pass detail.
- **SC-004**: In every regression case, `revisions-healthy` and
  `images-running` together wait at most five minutes for the rollout,
  counted from when `revisions-healthy` begins, plus at most one final read
  of each application; `images-running` fails an application whose
  configured image isn't the expected full reference without waiting.

## Assumptions

- The environment file that the check already reads (`<env>.tfvars.json`) is
  the source of the expected repository, tag, and digest; it is validated
  before deployment, so exactly one of tag and digest is set per application.
- The check keeps its read-only access through the caller's Azure CLI
  sign-in and its existing result format (`id`, `service`, `status`,
  `detail`). Image references are public identifiers, not secrets.
- `revisions-healthy` keeps its current pass and fail behavior and its
  five-minute wait; the rollout window it starts is shared with
  `images-running`, which runs right after it and waits only for traffic to
  move to a revision that runs the expected reference, within the time that
  remains (FR-009).
- The deployment pipeline (`.github/workflows/terraform-deploy.yml`) keeps
  calling the check unchanged; no workflow change is needed.
- Out of scope: verifying the image digest that a tag resolves to, verifying
  image signatures, and changing how images are published or copied.
