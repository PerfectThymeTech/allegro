---
feature: 104-fix-images-running-check
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: B, Q2: yes, Q3: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: Health of the serving revision

**Question:** Should `images-running` also fail when a revision that serves traffic runs the expected image but is not active and healthy? (FR-003)

Why it matters: the issue says the check reads "the active, healthy revision";
this decides whether health is part of this check's pass condition or left
entirely to `revisions-healthy`, which today looks only at the newest
revision, not necessarily the one serving.

**Recommended:** Option A: a revision that serves traffic while unhealthy or
inactive means the configured image isn't really running; failing here, with
its reported reason, closes the gap that `revisions-healthy` leaves when the
newest and the serving revision differ.

| Option | Description |
| --- | --- |
| A | Yes: every serving revision must be active, healthy and run the expected reference; the detail names the reason |
| B | No: compare only the image of the serving revisions; health stays with `revisions-healthy` |
| Short | Provide a different short answer (<=5 words) |

## Q2: Waiting for the rollout

**Question:** When the configuration already names the expected reference but an older revision still serves, should `images-running` wait for traffic to move before failing? (FR-003)

Why it matters: the deployment pipeline runs the check right after `apply`;
checking only once may fail a good deployment that is a few seconds from
switching traffic, while waiting delays a real failure.

**Recommended:** Option B: wait within the existing 5-minute window that
`revisions-healthy` already uses (SC-012 of `specs/004-int-environment-setup`),
and only in this case; a wrong configured reference fails at once because
waiting can't fix it.

| Option | Description |
| --- | --- |
| A | No wait: read once and fail at once |
| B | Wait up to the existing 5-minute window, only while the configuration matches and the serving revision does not |
| Short | Provide a different short answer (<=5 words) |

## Q3: Manual revision check in the runbook

**Question:** Should this change remove the manual post-deployment revision check from the image-publishing runbook, and if so, where should operators take the serving references they record? (FR-006, FR-008)

Why it matters: PR #99 added a manual step to open each app's revisions and
record the serving reference; the issue says it "can" be dropped once the
check is automatic, and this decides the runbook's verification steps.

**Recommended:** Option A: the check proves the reference automatically, and
its pass detail names each app's served reference, so operators copy the
record from the check result instead of the portal.

| Option | Description |
| --- | --- |
| A | Remove the manual check; record the served references from the `images-running` pass detail |
| B | Remove the manual check and the recording step entirely |
| C | Keep the manual check as an extra safeguard; only correct the description of `images-running` |
| Short | Provide a different short answer (<=5 words) |
