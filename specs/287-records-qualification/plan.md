# Implementation Plan: Conversation-records qualification

**Branch**: `copilot/enforce-revision-specific-latency-qualification` | **Date**: 2026-12-20 | **Spec**: [#287](spec.md)

**Input**: [Clarified intent](spec.md#clarifications) at `fe2bb96`. Enhanced design for review, not approval.

## Summary

CI proves inactivity. Trusted delivery refuses unqualified activation.
Build and test both controls without changing the runtime or requiring a
passing T065 result to develop them. Keep the existing gate until integrated
proof and owner review (FR-001).

## Technical Context

- Existing Python 3.14 tools, Python 3.15 backend tests, locked uv environments,
  pytest, GitHub Actions and protected Terraform delivery. No new service,
  database, package, permission or environment setting.
- Windows and Linux: five modes × five pairs each, 24 composed turns and
  240 delivered frames per side. Compare median paired p95 increases to
  1 ms/turn and 0.1 ms/frame independently. No new runtime work per call.
- Cost is limited to existing CI runners and artifact storage. Bound manual
  qualification to one native job per platform with timeouts, no automatic
  retries and limited report retention. Timeout or expiry denies activation.
  Reject new live resource costs while off.
- Store only bounded, content-free qualification reports in Actions. Keep
  plan bytes and manifests in existing private storage. See [decisions](research.md),
  [model](data-model.md), [contract](contracts/qualification.md) and
  [validation](quickstart.md).

## Constitution Check

**Before design:** Constitution v7 II, VIII–XI and XIII require independent
review of the trust decision. This is the dedicated enforcement PR, not
permission to edit #118, change grants or deploy. No review deferral proposed.

**After design:** Use the existing Azure delivery boundary, least privilege,
protected plans and pinned actions (I, VIII, XV). Test refusals first; retain
security scans, publication holds, all required CI and separate code/spec
reviews (IX, XIV–XV). Preserve #118's caller, load and recovery targets (VI);
no changes to call handling, models, UI or audio. Document fixed denial codes
and recovery without sensitive data (II, III, VII). No exception requested.
Runtime, infrastructure/delivery and security/privacy owners must each review
the exact design and resolve blockers **before** human intent approval.

## Project Structure

### Inactive merge (US1, FR-002–004)

Keep `.github/workflows/ci.yml` and `code/tools/scripts/ci.py` running full
checks. Add required tests under `code/tools/tests/` that enumerate all
environments and compare effective inputs, planned effects and retained state.
Use #182's actual caller, privacy, loss and Terraform regression suites on
integration. Require revision-linked reconciliation of actual state by the
maintainer; mocks cannot establish it. No exemption if unavailable.

### Qualification and activation (US2, FR-005–009)

**#182 handoff:** T006 can develop the verifier against offline fixtures.
T007 and T009 both require the #118 owner’s reviewed test-only exporter
and passing matching contract tests at the same pinned #182 commit.
Neither PR must merge first. Never parse logs or replace the benchmark,
its correctness checks or either timing assertion with fixture results.

1. `.github/workflows/images.yml` retains the runtime digest receipt after
   existing publish checks. `.github/workflows/records-qualification.yml`
   runs on protected main by explicit request. Isolate native measurement
   jobs from each other, delivery credentials and the trusted verifier.
   Reuse #182's test via the [paired result contract](contracts/qualification.md);
   `.github/workflows/windows-validation.yml` remains unchanged and is not
   qualification. Require both native jobs and aggregate validation to succeed.
2. `code/tools/scripts/records_qualification.py` validates the candidate,
   trusted run metadata and both results. Use the same decision logic offline
   with doubles, never a fixture option in delivery.
3. `.github/workflows/terraform-app-environment.yml` accepts a separate,
   explicit activation decision from the owner **after** successful verification.
   `.github/workflows/terraform-deploy.yml` passes its binding to
   `code/tools/scripts/terraform_delivery.py`. Check before enabling plans,
   compare the planned effects and recheck the saved plan immediately
   before apply. At both checks independently verify the target runtime's
   full caller reach against the routing scope bound to the qualified
   candidate and owner decision. Unknown reach, narrower approval or
   routing drift blocks delivery. Keep environment reviews and post-apply checks.
   No new enable switch; all checked-in settings remain off.

### Cutover and recovery (FR-001, FR-010)

Run the [pinned rehearsal](quickstart.md) before changing any requirement.
Only after both controls work, independent reviews confirm route coverage
and the #118 owner records any outstanding handoff may that owner move just
the two median assertions to qualification for the inactive increment.
Keep #287 open if enforcement is incomplete. Do not tick T065, weaken SDD
gates or make a handoff here. If either control regresses, block enablement,
restore required timing and reverify before resuming.

Document the two paths in `docs/runbooks/terraform-delivery.md` and link
from `docs/testing.md`. Include the owner, evidence, refusal and recovery
for each. Unknown state or destructive change stops delivery; retain data,
grants and compatible readers. Only a proven non-destructive off plan may
proceed without performance evidence. Never force cleanup.
