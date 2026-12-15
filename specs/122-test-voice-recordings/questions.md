---
feature: 122-test-voice-recordings
gate: implement
round: 1
status: open
---

# Implementation inputs for T046

T041–T045 are complete. The enabled and disabled mock plans pass, but the real
`int` settings cannot be verified from this checkout. Answer on PR #194 with
`@copilot Q1: <account name and reviewed fingerprint>, Q2: <publication run URL>`.
Do not post secrets, settings files, state or plan output. No apply or live
recording is requested.

## Q1: Reviewed management fingerprint

**Question:** Which recording account name and reviewed management fingerprint should T046 use for `int`?

**Recommended:** Confirm availability of `callerintrecordings` (the mock-plan name) and supply the 64-hex fingerprint computed with the reviewed binding and actual runtime managed identity.

Use the [fingerprint tool](../../docs/runbooks/application-live-mode.md#compute-the-management-fingerprint)
from this branch with the planned non-secret settings, including
`CALLER_RECORDING_ACCOUNT` and `CALLER_RECORDING_ENVIRONMENT=int`.
`CALLER_RUNTIME_CLIENT_ID` comes from the existing `app_environment` output
`workload_identity_client_ids.runtime`, not `runtime_app_client_id`. Only the
identity name is in the variable file. The old unbound fingerprint cannot be
reused. A mismatch stops management startup.

## Q2: Compatible immutable images

**Question:** Which successful Publish Images run supplies the reviewed recording-capable runtime and management pins for `int`?

**Recommended:** Have a maintainer review the branch and, if authorized, run Publish Images for that revision and link the successful run for both images.

Both current pins point to `3d585e3`, before the recording implementation.
The [publication workflow](../../docs/runbooks/image-publishing.md) supports
manual dispatch and verifies scans and anonymous pulls. A source commit alone
does not prove the tags exist. Publishing is separate from deployment.

## Prior approval after analysis pass 2

The [pass 1 answers](spec.md#clarifications) are integrated. Pass 2 found no
outstanding findings. All 16 [checklist items](checklists/requirements.md)
are checked. Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md).

### Approval to implement (answered)

**Question:** Do you approve the spec, plan, and tasks for implementation?

Why it matters: implementation starts automatically once you approve.
Approval does not authorize deployment or live recording. The `int`
measurements remain pending until an authorized deployment.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them) |

**Answer:** @marvinbuss approved implementation of `2174d79` in
[PR comment 7743549890](https://github.com/PerfectThymeTech/allegro/pull/194#issuecomment-7743549890).
